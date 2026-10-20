package com.htlb.knowledge.rag;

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
 * RAG 检索薄代理：把 Java 侧请求转发到本地回环的 Python {@code rag_server}。
 *
 * <p>本服务不持有任何检索逻辑，也不直接读 SQLite；RAG 库
 * （{@code datasets/rag/htlb_rag.sqlite}，1203 chunk / A·B·C·D 四模块）
 * 由 Python 侧独占，索引由 {@code tools/rag_build.py} 构建。
 *
 * <p>调用失败时一律降级，绝不让上游异常泄漏成无意义 500：
 * <ul>
 *   <li>本地服务未启动 → 503；</li>
 *   <li>Python 返回语义错误（400）→ 透传其 message 与状态码；</li>
 *   <li>网络异常 → 503。</li>
 * </ul>
 *
 * @author htlb
 */
@Service
public class RagService
{
    private final String baseUrl;
    private final String token;
    private final boolean enabled;
    private final RestTemplate rest;

    public RagService(@Value("${htlb.rag.url:http://127.0.0.1:5101}") String baseUrl,
            @Value("${htlb.rag.token:}") String token,
            @Value("${htlb.rag.enabled:true}") boolean enabled,
            @Value("${htlb.rag.connect-timeout-ms:2000}") int connectTimeoutMs,
            @Value("${htlb.rag.read-timeout-ms:30000}") int readTimeoutMs)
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
                request.getHeaders().set("X-Rag-Token", t);
                return execution.execute(request, body);
            });
        }
        this.rest = rt;
    }

    /**
     * RAG 检索。
     *
     * @param query  查询词（必填）
     * @param module 模块过滤 A/B/C/D，逗号分隔；空表示全部
     * @param kind   类型过滤
     * @param grade  证据等级 A/B/C（仅模块 A）
     * @param scope  口径（仅模块 A）
     * @param topK   返回条数
     * @param context 是否附带可喂 LLM 的上下文块
     */
    @SuppressWarnings("unchecked")
    public Map<String, Object> search(String query, String module, String kind,
            String grade, String scope, Integer topK, boolean context)
    {
        if (!enabled)
        {
            throw new RagException(503, "RAG 检索未启用");
        }
        if (query == null || query.trim().isEmpty())
        {
            throw new RagException(400, "缺少参数 query");
        }

        Map<String, Object> payload = new HashMap<>();
        payload.put("query", query.trim());
        if (module != null && !module.trim().isEmpty())
        {
            payload.put("module", module.trim());
        }
        if (kind != null && !kind.trim().isEmpty())
        {
            payload.put("kind", kind.trim());
        }
        if (grade != null && !grade.trim().isEmpty())
        {
            payload.put("grade", grade.trim());
        }
        if (scope != null && !scope.trim().isEmpty())
        {
            payload.put("scope", scope.trim());
        }
        payload.put("top_k", (topK == null || topK <= 0) ? 5 : topK);
        if (context)
        {
            payload.put("context", true);
        }

        HttpHeaders headers = new HttpHeaders();
        headers.setContentType(MediaType.APPLICATION_JSON);
        try
        {
            Map<String, Object> res = rest.postForObject(baseUrl + "/v1/search",
                    new HttpEntity<>(payload, headers), Map.class);
            if (res == null)
            {
                throw new RagException(503, "RAG 本地服务无响应");
            }
            return res;
        }
        catch (HttpClientErrorException | HttpServerErrorException e)
        {
            String msg = extractMessage(e.getResponseBodyAsString());
            throw new RagException(e.getStatusCode().value(),
                    (msg != null) ? msg : ("RAG 本地服务返回 " + e.getStatusCode().value()));
        }
        catch (ResourceAccessException e)
        {
            throw new RagException(503,
                    "无法连接 RAG 本地服务（请先启动 tools/rag_server.py）：" + e.getMessage());
        }
        catch (RestClientException e)
        {
            throw new RagException(502, "RAG 本地服务调用异常：" + e.getMessage());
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
