package com.htlb.knowledge.bazi;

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
 * 八字排盘薄代理：把 Java 侧请求转发到本地回环的 Python {@code bazi_server}。
 *
 * <p>本服务不持有任何推导逻辑；「出生 -> 四柱 -> 十神/强弱 -> 格局 -> 喜用神
 * -> 大运流年」由 Python 侧 {@code fortune_api.paipan} 完成（底层 tianzhi-core，MIT）。
 *
 * <p>排盘是**确定性算法**，与 RAG 检索是两条互不干扰的通道：盘面必须算出来，
 * 不能让模型「回忆」干支，也不能靠向量模糊匹配——那必然产生幻觉。
 *
 * <p>调用失败时一律降级，绝不让上游异常泄漏成无意义 500。
 *
 * @author htlb
 */
@Service
public class BaziService
{
    private final String baseUrl;
    private final String token;
    private final boolean enabled;
    private final RestTemplate rest;

    public BaziService(@Value("${htlb.bazi.url:http://127.0.0.1:5104}") String baseUrl,
            @Value("${htlb.bazi.token:}") String token,
            @Value("${htlb.bazi.enabled:true}") boolean enabled,
            @Value("${htlb.bazi.connect-timeout-ms:2000}") int connectTimeoutMs,
            @Value("${htlb.bazi.read-timeout-ms:30000}") int readTimeoutMs)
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
                request.getHeaders().set("X-Bazi-Token", t);
                return execution.execute(request, body);
            });
        }
        this.rest = rt;
    }

    /**
     * 八字排盘。
     *
     * @param birth        出生时间，如 1990-05-15T14:30
     * @param gender       male/female（也接受 男/女）
     * @param city         城市名（可空，用于真太阳时修正）
     * @param lng          经度（可空；与 city 二选一，都给则以 lng 为准）
     * @param useTrueSolar 是否做真太阳时修正
     * @param lateZi       晚子时处理：next_day / same_day
     * @param luckCount    大运条数
     */
    @SuppressWarnings("unchecked")
    public Map<String, Object> paipan(String birth, String gender, String city, Double lng,
            Boolean useTrueSolar, String lateZi, Integer luckCount)
    {
        if (!enabled)
        {
            throw new BaziException(503, "八字排盘未启用");
        }
        if (birth == null || birth.trim().isEmpty())
        {
            throw new BaziException(400, "缺少参数 birth（如 1990-05-15T14:30）");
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
        if (useTrueSolar != null)
        {
            payload.put("useTrueSolar", useTrueSolar.booleanValue());
        }
        if (lateZi != null && !lateZi.trim().isEmpty())
        {
            payload.put("lateZi", lateZi.trim());
        }
        if (luckCount != null)
        {
            payload.put("luckCount", luckCount.intValue());
        }

        HttpHeaders headers = new HttpHeaders();
        headers.setContentType(MediaType.APPLICATION_JSON);
        try
        {
            Map<String, Object> res = rest.postForObject(baseUrl + "/v1/paipan",
                    new HttpEntity<>(payload, headers), Map.class);
            if (res == null)
            {
                throw new BaziException(503, "八字排盘本地服务无响应");
            }
            return res;
        }
        catch (HttpClientErrorException | HttpServerErrorException e)
        {
            String msg = extractMessage(e.getResponseBodyAsString());
            throw new BaziException(e.getStatusCode().value(),
                    (msg != null) ? msg : ("八字排盘本地服务返回 " + e.getStatusCode().value()));
        }
        catch (ResourceAccessException e)
        {
            throw new BaziException(503,
                    "无法连接八字排盘本地服务（请先启动 tools/bazi_server.py）：" + e.getMessage());
        }
        catch (RestClientException e)
        {
            throw new BaziException(502, "八字排盘本地服务调用异常：" + e.getMessage());
        }
    }

    /**
     * 排盘结果的人话摘要，可直接塞进 LLM prompt。
     */
    @SuppressWarnings("unchecked")
    public String summary(String birth, String gender, String city, Double lng)
    {
        if (!enabled)
        {
            throw new BaziException(503, "八字排盘未启用");
        }
        if (birth == null || birth.trim().isEmpty())
        {
            throw new BaziException(400, "缺少参数 birth（如 1990-05-15T14:30）");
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
        payload.put("format", "text");

        HttpHeaders headers = new HttpHeaders();
        headers.setContentType(MediaType.APPLICATION_JSON);
        try
        {
            Map<String, Object> res = rest.postForObject(baseUrl + "/v1/paipan",
                    new HttpEntity<>(payload, headers), Map.class);
            if (res == null)
            {
                throw new BaziException(503, "八字排盘本地服务无响应");
            }
            Object t = res.get("text");
            return (t == null) ? "" : t.toString();
        }
        catch (HttpClientErrorException | HttpServerErrorException e)
        {
            String msg = extractMessage(e.getResponseBodyAsString());
            throw new BaziException(e.getStatusCode().value(),
                    (msg != null) ? msg : ("八字排盘本地服务返回 " + e.getStatusCode().value()));
        }
        catch (ResourceAccessException e)
        {
            throw new BaziException(503,
                    "无法连接八字排盘本地服务（请先启动 tools/bazi_server.py）：" + e.getMessage());
        }
        catch (RestClientException e)
        {
            throw new BaziException(502, "八字排盘本地服务调用异常：" + e.getMessage());
        }
    }

    /** 健康检查：本地服务是否在线。 */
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

    /** 本地服务完整健康载荷（含引擎与协议信息），离线时返回 null。 */
    public Map<String, Object> health()
    {
        if (!enabled)
        {
            return null;
        }
        try
        {
            @SuppressWarnings("unchecked")
            Map<String, Object> res = rest.getForObject(baseUrl + "/v1/health", Map.class);
            return res;
        }
        catch (RestClientException e)
        {
            return null;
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
