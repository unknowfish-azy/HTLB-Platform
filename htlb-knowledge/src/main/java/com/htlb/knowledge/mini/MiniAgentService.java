package com.htlb.knowledge.mini;

import java.util.Collections;
import java.util.List;
import java.util.Map;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.client.ClientHttpRequestInterceptor;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.stereotype.Service;
import org.springframework.web.client.HttpClientErrorException;
import org.springframework.web.client.HttpServerErrorException;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClientException;
import org.springframework.web.client.RestTemplate;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.htlb.knowledge.mini.dto.MiniChatRequest;
import com.htlb.knowledge.mini.dto.MiniStatus;
import com.htlb.knowledge.mini.dto.MiniTool;
import com.htlb.knowledge.mini.dto.MiniToolsResponse;

/**
 * Mini 智能体薄代理：把 Java 侧请求转发到本地回环的 Python {@code mini_server}。
 *
 * <p>本服务不持有任何模型，也不做算卦计算；所有命理/检索都在 Python 侧完成。
 * 调用失败时一律降级，绝不让上游异常泄漏成无意义 500：
 * <ul>
 *   <li>本地服务未启动 → status 返回 offline；chat 抛出 503；</li>
 *   <li>Python 返回语义错误（400/429/502/503）→ 透传其 message 与状态码；</li>
 *   <li>网络异常 → 502/503。</li>
 * </ul>
 *
 * @author htlb
 */
@Service
public class MiniAgentService
{
    private final String baseUrl;
    private final String token;
    private final boolean enabled;
    private final String model;
    private final RestTemplate rest;
    private final ObjectMapper objectMapper = new ObjectMapper();

    public MiniAgentService(@Value("${htlb.mini.url:http://127.0.0.1:5099}") String baseUrl,
            @Value("${htlb.mini.token:}") String token,
            @Value("${htlb.mini.enabled:true}") boolean enabled,
            @Value("${htlb.mini.model:qwen3:1.7b}") String model,
            @Value("${htlb.mini.connect-timeout-ms:2000}") int connectTimeoutMs,
            @Value("${htlb.mini.read-timeout-ms:120000}") int readTimeoutMs)
    {
        this.baseUrl = baseUrl;
        this.token = (token == null) ? "" : token;
        this.enabled = enabled;
        this.model = model;

        SimpleClientHttpRequestFactory factory = new SimpleClientHttpRequestFactory();
        factory.setConnectTimeout(connectTimeoutMs);
        factory.setReadTimeout(readTimeoutMs);
        // Framework 6.1+ 默认流式发送请求体（无 Content-Length），Python 侧 HTTP 服务只按
        // Content-Length 读 body，会拿到空对象；用 BufferingClientHttpRequestFactory 强制缓冲。
        RestTemplate rt = new RestTemplate(new org.springframework.http.client.BufferingClientHttpRequestFactory(factory));
        final String t = this.token.trim();
        if (!t.isEmpty())
        {
            rt.getInterceptors().add((request, body, execution) -> {
                request.getHeaders().set("X-Mini-Token", t);
                return execution.execute(request, body);
            });
        }
        this.rest = rt;
    }

    // ---------------------------------------------------------- 状态
    public MiniStatus status()
    {
        if (!enabled)
        {
            return offline("disabled", "Mini 智能体未启用");
        }
        try
        {
            MiniStatus s = rest.getForObject(baseUrl + "/v1/status", MiniStatus.class);
            return (s != null) ? s : offline("offline", "Mini 本地服务无响应");
        }
        catch (ResourceAccessException e)
        {
            return offline("offline", "Mini 本地服务未运行（请先启动 tools/mini_server.py）");
        }
        catch (RestClientException e)
        {
            return offline("offline", "Mini 本地服务异常：" + e.getMessage());
        }
    }

    // ---------------------------------------------------------- 工具清单
    public List<MiniTool> tools()
    {
        if (!enabled)
        {
            return Collections.emptyList();
        }
        try
        {
            MiniToolsResponse r = rest.getForObject(baseUrl + "/v1/tools", MiniToolsResponse.class);
            return (r != null && r.getTools() != null) ? r.getTools() : Collections.emptyList();
        }
        catch (RestClientException e)
        {
            return Collections.emptyList();
        }
    }

    // ---------------------------------------------------------- 对话
    /**
     * 直接透传 Python 的原始 JSON，不再映射到固定 DTO。
     *
     * <p>Python 侧新增字段（chart / wuxing / usage 等）无需再改 Java，避免 DTO
     * 字段白名单静默丢字段。请求方向仍用 MiniChatRequest，因为要对 message 做校验。</p>
     */
    @SuppressWarnings("unchecked")
    public Map<String, Object> chat(MiniChatRequest req)
    {
        if (!enabled)
        {
            throw new MiniAgentException(503, "Mini 智能体未启用");
        }
        HttpHeaders headers = new HttpHeaders();
        headers.setContentType(MediaType.APPLICATION_JSON);
        try
        {
            String raw = rest.postForObject(baseUrl + "/v1/chat",
                    new org.springframework.http.HttpEntity<>(req, headers), String.class);
            if (raw == null || raw.trim().isEmpty())
            {
                return Collections.emptyMap();
            }
            try
            {
                return objectMapper.readValue(raw, Map.class);
            }
            catch (Exception e)
            {
                throw new MiniAgentException(502, "Mini 本地服务返回格式异常：" + e.getMessage());
            }
        }
        catch (HttpClientErrorException | HttpServerErrorException e)
        {
            // Python 返回了语义错误（400/429/502/503），把它的 message 透传出来
            String msg = extractMessage(e.getResponseBodyAsString());
            throw new MiniAgentException(e.getStatusCode().value(),
                    (msg != null) ? msg : ("Mini 本地服务返回 " + e.getStatusCode().value()));
        }
        catch (ResourceAccessException e)
        {
            throw new MiniAgentException(503,
                    "无法连接 Mini 本地服务（请先启动 tools/mini_server.py）：" + e.getMessage());
        }
        catch (RestClientException e)
        {
            throw new MiniAgentException(502, "Mini 本地服务调用异常：" + e.getMessage());
        }
    }

    // ---------------------------------------------------------- 私有
    @SuppressWarnings("unchecked")
    private String extractMessage(String body)
    {
        if (body == null || body.isEmpty())
        {
            return null;
        }
        try
        {
            Map<String, Object> m = objectMapper.readValue(body, Map.class);
            Object v = m.get("message");
            return (v instanceof String) ? (String) v : null;
        }
        catch (Exception ignored)
        {
            return null;
        }
    }

    private MiniStatus offline(String status, String detail)
    {
        MiniStatus s = new MiniStatus();
        s.setAvailable(false);
        s.setStatus(status);
        s.setDetail(detail);
        s.setModel(model);
        return s;
    }
}
