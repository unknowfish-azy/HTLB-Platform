package com.htlb.knowledge.stock;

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
 * 股票分析薄代理：把 Java 侧请求转发到本地回环的 Python {@code stock_server}。
 *
 * <p>本服务不持有任何行情算法；行情爬取、确定性技术指标、新闻粗筛与
 * LLM 多角色诊股全部在 Python 侧完成（tools/stock_server.py，仅标准库）。
 *
 * <p>调用失败时一律降级，绝不让上游异常泄漏成无意义 500：
 * <ul>
 *   <li>本地服务未启动 → 503；</li>
 *   <li>Python 返回语义错误（400/404/422/502）→ 透传其 message 与状态码；</li>
 *   <li>网络异常 → 503。</li>
 * </ul>
 *
 * <p>read-timeout 默认 130s：诊股（analyze）要等本地 Ollama 生成完整报告，
 * 比普通行情查询慢一个数量级。
 *
 * @author htlb
 */
@Service
public class StockService
{
    private final String baseUrl;
    private final String token;
    private final boolean enabled;
    private final RestTemplate rest;

    public StockService(@Value("${htlb.stock.url:http://127.0.0.1:5103}") String baseUrl,
            @Value("${htlb.stock.token:}") String token,
            @Value("${htlb.stock.enabled:true}") boolean enabled,
            @Value("${htlb.stock.connect-timeout-ms:2000}") int connectTimeoutMs,
            @Value("${htlb.stock.read-timeout-ms:130000}") int readTimeoutMs)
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
                request.getHeaders().set("X-Stock-Token", t);
                return execution.execute(request, body);
            });
        }
        this.rest = rt;
    }

    /** 实时行情（多只）。 */
    public Map<String, Object> quote(String codes)
    {
        return get("/v1/quote", Map.of("codes", nullSafe(codes, "")), "行情查询");
    }

    /** 日 K 线（前复权）。 */
    public Map<String, Object> kline(String code, Integer days)
    {
        return get("/v1/kline", Map.of("code", nullSafe(code, ""), "days", days == null ? "" : String.valueOf(days)), "K线查询");
    }

    /** 确定性技术指标 + 信号。 */
    public Map<String, Object> indicators(String code, Integer days)
    {
        return get("/v1/indicators", Map.of("code", nullSafe(code, ""), "days", days == null ? "" : String.valueOf(days)), "指标计算");
    }

    /** 个股新闻 + 情绪粗筛。 */
    public Map<String, Object> news(String code, Integer size)
    {
        return get("/v1/news", Map.of("code", nullSafe(code, ""), "size", size == null ? "" : String.valueOf(size)), "新闻查询");
    }

    /** 本地服务状态（Ollama 在线情况 + 爬库目录 + 浏览器 MCP）。 */
    public Map<String, Object> status()
    {
        return get("/v1/status", Map.of(), "状态查询");
    }

    /** 浏览器 MCP 连通性自检（拉起无头浏览器并打开一个页面）。 */
    public Map<String, Object> browserProbe()
    {
        return get("/v1/browser/probe", Map.of(), "浏览器 MCP 自检");
    }

    /** 选股 Agent 状态（运行中/进度/上次结果/下次调度）。 */
    public Map<String, Object> agentStatus()
    {
        return get("/v1/agent/status", Map.of(), "选股 Agent 状态查询");
    }

    /** 选股 Agent 最新一轮推荐结果（只读文件，不触发抓取）。 */
    public Map<String, Object> agentLatest()
    {
        return get("/v1/agent/latest", Map.of(), "选股 Agent 结果查询");
    }

    /** 选股 Agent 历史运行清单。 */
    public Map<String, Object> agentHistory(Integer limit)
    {
        return get("/v1/agent/history",
                Map.of("limit", limit == null ? "" : String.valueOf(limit)), "选股 Agent 历史查询");
    }

    /** 选股 Agent 自学习状态（决策留痕/收益回填/滚动胜率/反思权重）。 */
    public Map<String, Object> agentLearning()
    {
        return get("/v1/agent/learning", Map.of(), "选股 Agent 学习状态查询");
    }

    /** 手动触发一轮选股 Agent（后台运行，立即返回）。 */
    public Map<String, Object> agentRun()
    {
        return post("/v1/agent/run", Map.of());
    }

    /** 爬库清单。 */
    public Map<String, Object> store()
    {
        return get("/v1/store", Map.of(), "爬库清单");
    }

    /** 删除某只股票的本地爬库数据。 */
    public void deleteStore(String code)
    {
        if (!enabled)
        {
            throw new StockException(503, "股票分析未启用");
        }
        String url = UriComponentsBuilder.fromUriString(baseUrl + "/v1/store")
                .queryParam("code", nullSafe(code, "")).build().toUriString();
        try
        {
            rest.exchange(url, HttpMethod.DELETE, HttpEntity.EMPTY, Map.class);
        }
        catch (HttpClientErrorException | HttpServerErrorException e)
        {
            String msg = extractMessage(e.getResponseBodyAsString());
            throw new StockException(e.getStatusCode().value(),
                    (msg != null) ? msg : ("股票本地服务返回 " + e.getStatusCode().value()));
        }
        catch (ResourceAccessException e)
        {
            throw new StockException(503, "无法连接股票本地服务（请先启动 tools/stock_server.py）：" + e.getMessage());
        }
        catch (RestClientException e)
        {
            throw new StockException(502, "股票本地服务调用异常：" + e.getMessage());
        }
    }

    /** LLM 多角色诊股（长耗时，走 Python 端 Ollama）。 */
    public Map<String, Object> analyze(Map<String, Object> body)
    {
        return post("/v1/analyze", body == null ? Map.of() : body);
    }

    /** 爬取日 K 并增量落库。 */
    public Map<String, Object> crawl(Map<String, Object> body)
    {
        return post("/v1/crawl", body == null ? Map.of() : body);
    }

    /** 本地服务是否在线。 */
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
    private Map<String, Object> get(String path, Map<String, String> params, String label)
    {
        if (!enabled)
        {
            throw new StockException(503, "股票分析未启用");
        }
        UriComponentsBuilder b = UriComponentsBuilder.fromUriString(baseUrl + path);
        params.forEach((k, v) -> {
            if (v != null && !v.isEmpty())
            {
                b.queryParam(k, v);
            }
        });
        try
        {
            Map<String, Object> res = rest.getForObject(b.build().toUri(), Map.class);
            if (res == null)
            {
                throw new StockException(503, "股票本地服务无响应");
            }
            return res;
        }
        catch (HttpClientErrorException | HttpServerErrorException e)
        {
            String msg = extractMessage(e.getResponseBodyAsString());
            throw new StockException(e.getStatusCode().value(),
                    (msg != null) ? msg : (label + "失败：股票本地服务返回 " + e.getStatusCode().value()));
        }
        catch (ResourceAccessException e)
        {
            throw new StockException(503, "无法连接股票本地服务（请先启动 tools/stock_server.py）：" + e.getMessage());
        }
        catch (RestClientException e)
        {
            throw new StockException(502, label + "失败：" + e.getMessage());
        }
    }

    private Map<String, Object> post(String path, Map<String, Object> payload)
    {
        if (!enabled)
        {
            throw new StockException(503, "股票分析未启用");
        }
        HttpHeaders headers = new HttpHeaders();
        headers.setContentType(MediaType.APPLICATION_JSON);
        try
        {
            Map<String, Object> res = rest.postForObject(baseUrl + path,
                    new HttpEntity<>(payload, headers), Map.class);
            if (res == null)
            {
                throw new StockException(503, "股票本地服务无响应");
            }
            return res;
        }
        catch (HttpClientErrorException | HttpServerErrorException e)
        {
            String msg = extractMessage(e.getResponseBodyAsString());
            throw new StockException(e.getStatusCode().value(),
                    (msg != null) ? msg : ("股票本地服务返回 " + e.getStatusCode().value()));
        }
        catch (ResourceAccessException e)
        {
            throw new StockException(503, "无法连接股票本地服务（请先启动 tools/stock_server.py）：" + e.getMessage());
        }
        catch (RestClientException e)
        {
            throw new StockException(502, "股票本地服务调用异常：" + e.getMessage());
        }
    }

    private String nullSafe(String v, String def)
    {
        return (v == null) ? def : v;
    }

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
