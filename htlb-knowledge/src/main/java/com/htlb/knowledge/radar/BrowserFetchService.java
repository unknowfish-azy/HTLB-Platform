package com.htlb.knowledge.radar;

import java.util.Map;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.stereotype.Service;
import org.springframework.web.client.HttpClientErrorException;
import org.springframework.web.client.HttpServerErrorException;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestClientException;
import org.springframework.web.client.RestTemplate;
import org.springframework.web.util.UriComponentsBuilder;

/**
 * 时效雷达 · 浏览器 MCP 薄代理。
 *
 * <p>复用 {@code tools/radar_server.py}（5105 端口，仅监听 127.0.0.1）的 Playwright MCP
 * 浏览器，用于兜底 **SPA 空壳来源**——即 HTTP 能返回 200 但正文只有 HTML shell、
 * 真正内容靠 JS 渲染的那些政府/数据站点。
 *
 * <p>关键模式：Framework 6.1+ 默认流式发送请求体，必须给 RestTemplate 包一层
 * BufferingClientHttpRequestFactory，否则 Python 端只拿到空 body（同样的坑在
 * StockService / MiniAgentService / RagService 都踩过）。
 *
 * @author htlb
 */
@Service
public class BrowserFetchService
{
    private final String baseUrl;
    private final boolean enabled;
    private final RestTemplate rest;

    public BrowserFetchService(
            @Value("${htlb.radar.browser.url:http://127.0.0.1:5105}") String baseUrl,
            @Value("${htlb.radar.browser.enabled:true}") boolean enabled,
            @Value("${htlb.radar.browser.connect-timeout-ms:2000}") int connectTimeoutMs,
            @Value("${htlb.radar.browser.read-timeout-ms:60000}") int readTimeoutMs)
    {
        this.baseUrl = baseUrl;
        this.enabled = enabled;

        SimpleClientHttpRequestFactory factory = new SimpleClientHttpRequestFactory();
        factory.setConnectTimeout(connectTimeoutMs);
        factory.setReadTimeout(readTimeoutMs);
        this.rest = new RestTemplate(new org.springframework.http.client.BufferingClientHttpRequestFactory(factory));
    }

    public boolean isEnabled()
    {
        return enabled;
    }

    /** 浏览器 MCP 状态（enabled / running / ready / last_error）。 */
    public Map<String, Object> status()
    {
        if (!enabled)
        {
            return Map.of("enabled", false, "ready", false, "last_error", "未启用");
        }
        try
        {
            Map<String, Object> resp = rest.getForObject(baseUrl + "/v1/status", Map.class);
            if (resp == null)
            {
                return Map.of("enabled", false, "ready", false, "last_error", "无响应");
            }
            @SuppressWarnings("unchecked")
            Map<String, Object> browser = (Map<String, Object>) resp.getOrDefault("browser", Map.of());
            return browser;
        }
        catch (Exception e)
        {
            return Map.of("enabled", enabled, "ready", false, "last_error", safeMsg(e));
        }
    }

    /** 连通性自检。 */
    public Map<String, Object> probe()
    {
        if (!enabled)
        {
            return Map.of("ok", false, "reason", "浏览器 MCP 未启用");
        }
        try
        {
            Map<String, Object> resp = rest.getForObject(baseUrl + "/v1/browser/probe", Map.class);
            return resp != null ? resp : Map.of("ok", false, "reason", "无响应");
        }
        catch (Exception e)
        {
            return Map.of("ok", false, "reason", safeMsg(e), "browser", status());
        }
    }

    /**
     * 浏览器抓取页面正文。
     *
     * @return 返回正文文本（可能为空）；异常时返回 null，由调用方决定降级。
     */
    public String fetchText(String url, int maxChars)
    {
        if (!enabled)
        {
            return null;
        }
        String uri = UriComponentsBuilder.fromUriString(baseUrl + "/v1/fetch-text")
                .queryParam("url", url)
                .queryParam("max_chars", String.valueOf(Math.max(200, Math.min(maxChars, 30000))))
                .build()
                .toUriString();
        try
        {
            @SuppressWarnings("unchecked")
            Map<String, Object> resp = rest.getForObject(uri, Map.class);
            if (resp == null || !Boolean.TRUE.equals(resp.get("ok")))
            {
                return null;
            }
            Object text = resp.get("text");
            return text == null ? "" : text.toString();
        }
        catch (ResourceAccessException e)
        {
            // 服务没起 / 超时 —— 降级而不是抛，雷达主流程不能被浏览器挡住
            return null;
        }
        catch (HttpClientErrorException | HttpServerErrorException e)
        {
            return null;
        }
        catch (RestClientException e)
        {
            return null;
        }
    }

    public Map<String, Object> health()
    {
        try
        {
            Map<String, Object> resp = rest.getForObject(baseUrl + "/v1/health", Map.class);
            return resp != null ? resp : Map.of("ok", false);
        }
        catch (Exception e)
        {
            return Map.of("ok", false, "reason", safeMsg(e));
        }
    }

    private static String safeMsg(Throwable e)
    {
        String msg = e.getMessage();
        if (msg == null)
        {
            msg = e.getClass().getSimpleName();
        }
        return msg.length() > 300 ? msg.substring(0, 300) : msg;
    }
}
