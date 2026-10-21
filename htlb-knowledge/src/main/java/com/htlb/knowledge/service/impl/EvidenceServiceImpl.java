package com.htlb.knowledge.service.impl;

import java.net.URI;
import java.security.MessageDigest;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.stereotype.Service;
import org.springframework.util.StringUtils;
import com.htlb.knowledge.domain.HtlbChangeEventView;
import com.htlb.knowledge.domain.HtlbEntrySourceView;
import com.htlb.knowledge.domain.HtlbSource;
import com.htlb.knowledge.mapper.HtlbEvidenceMapper;
import com.htlb.knowledge.service.IEvidenceService;

/**
 * 证据来源服务实现。
 *
 * @author htlb
 */
@Service
public class EvidenceServiceImpl implements IEvidenceService
{
    @Autowired
    private HtlbEvidenceMapper mapper;

    @Override
    public List<HtlbEntrySourceView> listEntrySources(String entryKey)
    {
        return mapper.selectEntrySources(entryKey);
    }

    @Override
    public List<HtlbSource> listSources(String status, Integer radarEnabled, int limit)
    {
        return mapper.selectSources(status, radarEnabled, Math.max(1, Math.min(limit, 2000)));
    }

    @Override
    public List<HtlbChangeEventView> listChanges(String status, int limit)
    {
        return mapper.selectChangeEvents(status, Math.max(1, Math.min(limit, 200)));
    }

    @Override
    public void reviewChange(Long id, String status, String note, String reviewedBy)
    {
        if (!"confirmed".equals(status) && !"dismissed".equals(status))
        {
            throw new IllegalArgumentException("复核状态只能是 confirmed 或 dismissed");
        }
        mapper.updateChangeStatus(id, status, note == null ? "" : note,
                reviewedBy == null ? "local" : reviewedBy);
    }

    @Override
    public Map<String, Object> describeSourceVerify(String url)
    {
        if (!StringUtils.hasText(url))
        {
            throw new IllegalArgumentException("缺少 url 参数");
        }
        String clean = url.trim();
        if (!clean.startsWith("http://") && !clean.startsWith("https://"))
        {
            throw new IllegalArgumentException("url 必须以 http(s):// 开头");
        }

        Map<String, Object> out = new LinkedHashMap<>();
        out.put("url", clean);

        HtlbSource source = mapper.selectSourceByUrlHash(sha256(clean));
        if (source != null)
        {
            out.put("match", "source");
            out.put("registered", true);
            out.put("source", source);
            out.put("verify", verifyMap(mapper.countVerifyBySource(source.getId())));
            return out;
        }

        // 未精确登记：退化为同域汇总（如算账规则来源登记为 flk.npc.gov.cn 首页）
        String domain = hostOf(clean);
        if (!StringUtils.hasText(domain))
        {
            throw new IllegalArgumentException("无法解析 url 的域名");
        }
        out.put("match", "domain");
        out.put("registered", false);
        out.put("domain", domain);

        Map<String, Object> domainOut = new LinkedHashMap<>();
        int total = 0;
        int active = 0;
        int reachableSources = 0;
        for (Map<String, Object> row : mapper.countStatusByDomain(domain))
        {
            String st = String.valueOf(row.get("status"));
            long cnt = ((Number) row.get("cnt")).longValue();
            total += cnt;
            if ("active".equals(st))
            {
                active += cnt;
                reachableSources += cnt;
            }
            domainOut.put(st, cnt);
        }
        domainOut.put("total", total);
        domainOut.put("active", active);
        out.put("domainSummary", domainOut);
        out.put("sourceCount", total);
        out.put("verify", verifyMap(mapper.countVerifyByDomain(domain)));
        return out;
    }

    private static Map<String, Object> verifyMap(List<Map<String, Object>> rows)
    {
        Map<String, Object> m = new LinkedHashMap<>();
        long total = 0;
        for (Map<String, Object> row : rows)
        {
            String st = String.valueOf(row.get("status"));
            long cnt = ((Number) row.get("cnt")).longValue();
            m.put(st, cnt);
            total += cnt;
        }
        m.putIfAbsent("verified", 0L);
        m.putIfAbsent("reachable", 0L);
        m.putIfAbsent("unverified", 0L);
        m.putIfAbsent("disputed", 0L);
        m.put("total", total);
        return m;
    }

    private static String hostOf(String url)
    {
        try
        {
            URI uri = new URI(url);
            String host = uri.getHost();
            return host == null ? null : host.toLowerCase();
        }
        catch (Exception e)
        {
            return null;
        }
    }

    private static String sha256(String text)
    {
        try
        {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            byte[] hash = digest.digest(text.getBytes(java.nio.charset.StandardCharsets.UTF_8));
            StringBuilder sb = new StringBuilder(hash.length * 2);
            for (byte b : hash)
            {
                sb.append(String.format("%02x", b));
            }
            return sb.toString();
        }
        catch (Exception e)
        {
            return "";
        }
    }
}
