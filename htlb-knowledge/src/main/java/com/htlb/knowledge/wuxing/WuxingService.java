package com.htlb.knowledge.wuxing;

import java.util.HashMap;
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
 * 五行人格薄代理：把 Java 侧请求转发到本地回环的 Python {@code wuxing_server}。
 *
 * <p>本服务不持有任何推导逻辑；「出生 -> 四柱 -> 日主 -> 五行 -> 十四主星」
 * 由 Python 侧 {@code wuxing_persona} 完成（排盘底层 tianzhi-core，MIT；
 * 主星五行来自 D 模块 nihaixia）。
 *
 * <p>调用失败时一律降级，绝不让上游异常泄漏成无意义 500。
 *
 * @author htlb
 */
@Service
public class WuxingService
{
    private final String baseUrl;
    private final String token;
    private final boolean enabled;
    private final RestTemplate rest;

    public WuxingService(@Value("${htlb.wuxing.url:http://127.0.0.1:5102}") String baseUrl,
            @Value("${htlb.wuxing.token:}") String token,
            @Value("${htlb.wuxing.enabled:true}") boolean enabled,
            @Value("${htlb.wuxing.connect-timeout-ms:2000}") int connectTimeoutMs,
            @Value("${htlb.wuxing.read-timeout-ms:30000}") int readTimeoutMs)
    {
        this.baseUrl = baseUrl;
        this.token = (token == null) ? "" : token;
        this.enabled = enabled;

        SimpleClientHttpRequestFactory factory = new SimpleClientHttpRequestFactory();
        factory.setConnectTimeout(connectTimeoutMs);
        factory.setReadTimeout(readTimeoutMs);
        RestTemplate rt = new RestTemplate(factory);
        final String t = this.token.trim();
        if (!t.isEmpty())
        {
            rt.getInterceptors().add((request, body, execution) -> {
                request.getHeaders().set("X-Wuxing-Token", t);
                return execution.execute(request, body);
            });
        }
        this.rest = rt;
    }

    /**
     * 五行人格分析。
     *
     * @param birth  出生时间，如 1990-05-15T14:30
     * @param gender male/female
     * @param city   城市名（可空）
     * @param lng    经度（可空）
     */
    @SuppressWarnings("unchecked")
    public Map<String, Object> persona(String birth, String gender, String city, Double lng)
    {
        if (!enabled)
        {
            throw new WuxingException(503, "五行人格未启用");
        }
        if (birth == null || birth.trim().isEmpty())
        {
            throw new WuxingException(400, "缺少参数 birth（如 1990-05-15T14:30）");
        }

        Map<String, Object> payload = new HashMap<>();
        payload.put("birth", birth.trim());
        payload.put("gender", (gender == null || gender.trim().isEmpty()) ? "male" : gender.trim());
        if (city != null && !city.trim().isEmpty())
        {
            payload.put("city", city.trim());
        }
        if (lng != null)
        {
            payload.put("lng", lng);
        }

        HttpHeaders headers = new HttpHeaders();
        headers.setContentType(MediaType.APPLICATION_JSON);
        try
        {
            Map<String, Object> res = rest.postForObject(baseUrl + "/v1/persona",
                    new HttpEntity<>(payload, headers), Map.class);
            if (res == null)
            {
                throw new WuxingException(503, "五行人格本地服务无响应");
            }
            return res;
        }
        catch (HttpClientErrorException | HttpServerErrorException e)
        {
            String msg = extractMessage(e.getResponseBodyAsString());
            throw new WuxingException(e.getStatusCode().value(),
                    (msg != null) ? msg : ("五行人格本地服务返回 " + e.getStatusCode().value()));
        }
        catch (ResourceAccessException e)
        {
            throw new WuxingException(503,
                    "无法连接五行人格本地服务（请先启动 tools/wuxing_server.py）：" + e.getMessage());
        }
        catch (RestClientException e)
        {
            throw new WuxingException(502, "五行人格本地服务调用异常：" + e.getMessage());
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
