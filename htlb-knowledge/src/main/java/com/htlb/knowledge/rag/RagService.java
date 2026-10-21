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
 * （{@code datasets/rag/htlb_rag.sqlite}，A–G 多模块 + BGE 向量索引）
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
        // Framework 6.1+ 默认流式发送请求体（无 Content-Length），Python 侧 HTTP 服务只按
        // Content-Length 读 body，会拿到空对象；用 BufferingClientHttpRequestFactory 强制缓冲。
        RestTemplate rt = new RestTemplate(new org.springframework.http.client.BufferingClientHttpRequestFactory(factory));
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
     * @param module 模块过滤 A/B/C/D/E/F/G/H/I/J/K，逗号分隔；空表示默认 A+C
     * @param kind   类型过滤
     * @param grade  证据等级 A/B/C（仅模块 A）
     * @param scope  口径（仅模块 A）
     * @param topK   返回条数
     * @param context 是否附带可喂 LLM 的上下文块
     * @param mode   检索通道：keyword（默认，FTS5 词面）/ vector（BGE 向量）/
     *               hybrid（两者 RRF 融合）；非法值回落 keyword
     */
    @SuppressWarnings("unchecked")
    public Map<String, Object> search(String query, String module, String kind,
            String grade, String scope, Integer topK, boolean context, String mode)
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
        payload.put("mode", normalizeMode(mode));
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
     * 按日期区间查日历日课（G 模块），供日历页整月渲染。
     *
     * <p>日期是确定值，不该交给 BM25 排序——检索通道查日历会出现
     * 「问 2026-10-28 返回 2026-11-03」的漂移，所以这里单独走区间查询。
     *
     * @param from 起始日期 YYYY-MM-DD（含），可空
     * @param to   结束日期 YYYY-MM-DD（含），可空
     * @param full 是否附带正文与出处（单日详情用，整月不要开）
     * @return 日课列表；服务离线时抛 503
     */
    @SuppressWarnings("unchecked")
    public Map<String, Object> days(String from, String to, boolean full)
    {
        if (!enabled)
        {
            throw new RagException(503, "RAG 检索未启用");
        }
        StringBuilder url = new StringBuilder(baseUrl).append("/v1/days?");
        if (from != null && !from.trim().isEmpty())
        {
            url.append("from=").append(from.trim()).append("&");
        }
        if (to != null && !to.trim().isEmpty())
        {
            url.append("to=").append(to.trim()).append("&");
        }
        if (full)
        {
            url.append("full=1&");
        }
        try
        {
            Map<String, Object> res = rest.getForObject(url.toString(), Map.class);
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

    /**
     * 健康检查的完整载荷：除在线状态外，还含 Python 侧的向量通道状态
     * （模型文件是否在位、向量条数是否与 chunk 数对齐）。
     *
     * <p>向量通道退化时检索不会报错，只会静默退回纯关键词——所以状态
     * 必须单独暴露出来，前端才好提示「当前结果不含语义检索」。
     *
     * @return 健康载荷；服务离线时返回 {@code null}
     */
    @SuppressWarnings("unchecked")
    public Map<String, Object> health()
    {
        if (!enabled)
        {
            return null;
        }
        try
        {
            return rest.getForObject(baseUrl + "/v1/health", Map.class);
        }
        catch (RestClientException e)
        {
            return null;
        }
    }

    // ---------------------------------------------------------- 私有

    /**
     * 归一化检索通道：只接受 keyword / vector / hybrid，其余一律回落 keyword，
     * 使前端拼错参数时退化为传统检索而不是报错。
     */
    private static String normalizeMode(String mode)
    {
        String m = (mode == null) ? "" : mode.trim().toLowerCase();
        return ("vector".equals(m) || "hybrid".equals(m)) ? m : "keyword";
    }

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
