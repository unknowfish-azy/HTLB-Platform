package com.htlb.knowledge.qimen;

import java.util.Map;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.stereotype.Service;
import org.springframework.web.client.HttpClientErrorException;
import org.springframework.web.client.HttpServerErrorException;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClientException;
import org.springframework.web.client.RestTemplate;

/**
 * 奇门遁甲排盘薄代理：把 Java 侧请求转发到本地回环的 Python {@code qimen_server}。
 *
 * <p>本服务不持有任何排盘算法，也不做计算；奇门排盘是<b>确定性算法</b>
 * （时柱 + 节气 → 遁局 → 九宫盘面），由 Python 侧 {@code qimen_api} 完成，
 * 算法来源为 {@code qfdk/qimen}（MIT），已与上游实跑逐盘比对一致
 * （690 项 / 10 盘零差异，见 tools/_qimen_verify.log）。
 *
 * <p>调用失败时一律降级，绝不让上游异常泄漏成无意义 500：
 * <ul>
 *   <li>本地服务未启动 → 503；</li>
 *   <li>Python 返回语义错误（400/422）→ 透传其 message 与状态码；</li>
 *   <li>网络异常 → 503。</li>
 * </ul>
 *
 * @author htlb
 */
@Service
public class QimenService
{
    private final String baseUrl;
    private final String token;
    private final boolean enabled;
    private final RestTemplate rest;

    public QimenService(@Value("${htlb.qimen.url:http://127.0.0.1:5100}") String baseUrl,
            @Value("${htlb.qimen.token:}") String token,
            @Value("${htlb.qimen.enabled:true}") boolean enabled,
            @Value("${htlb.qimen.connect-timeout-ms:2000}") int connectTimeoutMs,
            @Value("${htlb.qimen.read-timeout-ms:15000}") int readTimeoutMs)
    {
        this.baseUrl = baseUrl;
        this.token = (token == null) ? "" : token;
        this.enabled = enabled;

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
                request.getHeaders().set("X-Qimen-Token", t);
                return execution.execute(request, body);
            });
        }
        this.rest = rt;
    }

    /**
     * 排一盘奇门。
     *
     * @param when   公��时间，格式 2026-10-20T16:00
     * @param method 排盘方法：时家 / 日家 / 月家 / 年家
     * @return 盘面结构
     */
    @SuppressWarnings("unchecked")
    public Map<String, Object> pan(String when, String method)
    {
        if (!enabled)
        {
            throw new QimenException(503, "奇门排盘未启用");
        }
        if (when == null || when.trim().isEmpty())
        {
            throw new QimenException(400, "缺少参数 when（如 2026-10-20T16:00）");
        }
        String m = (method == null || method.trim().isEmpty()) ? "时家" : method.trim();

        java.util.Map<String, Object> payload = new java.util.HashMap<>();
        payload.put("when", when.trim());
        payload.put("method", m);

        HttpHeaders headers = new HttpHeaders();
        headers.setContentType(MediaType.APPLICATION_JSON);
        try
        {
            Map<String, Object> res = rest.postForObject(baseUrl + "/v1/pan",
                    new HttpEntity<>(payload, headers), Map.class);
            if (res == null)
            {
                throw new QimenException(503, "奇门本地服务无响应");
            }
            return res;
        }
        catch (HttpClientErrorException | HttpServerErrorException e)
        {
            // Python 返回语义错误（400 参数错 / 422 盘面自校验失败），透传其 message
            String msg = extractMessage(e.getResponseBodyAsString());
            throw new QimenException(e.getStatusCode().value(),
                    (msg != null) ? msg : ("奇门本地服务返回 " + e.getStatusCode().value()));
        }
        catch (ResourceAccessException e)
        {
            throw new QimenException(503,
                    "无法连接奇门本地服务（请先启动 tools/qimen_server.py）：" + e.getMessage());
        }
        catch (RestClientException e)
        {
            throw new QimenException(502, "奇门本地服务调用异常：" + e.getMessage());
        }
    }

    /**
     * 健康检查：本地服务是否在线。
     */
    public boolean available()
    {
        if (!enabled)
        {
            return false;
        }
        try
        {
            Map<?, ?> res = rest.getForObject(baseUrl + "/v1/health", Map.class);
            return (res != null) && Boolean.TRUE.equals(res.get("ok"));
        }
        catch (RestClientException e)
        {
            return false;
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
            Map<String, Object> m = new com.fasterxml.jackson.databind.ObjectMapper()
                    .readValue(body, Map.class);
            Object v = m.get("message");
            return (v instanceof String) ? v.toString() : null;
        }
        catch (Exception ignored)
        {
            return null;
        }
    }
}
