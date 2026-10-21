package com.htlb.knowledge.service.impl;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.Charset;
import java.nio.charset.StandardCharsets;
import java.security.KeyStore;
import java.security.MessageDigest;
import java.time.Duration;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;
import jakarta.annotation.PostConstruct;
import jakarta.annotation.PreDestroy;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;
import com.htlb.knowledge.domain.HtlbChangeEventView;
import com.htlb.knowledge.domain.HtlbEntrySourceView;
import com.htlb.knowledge.domain.HtlbSource;
import com.htlb.knowledge.domain.HtlbSourceSnapshot;
import com.htlb.knowledge.mapper.HtlbEvidenceMapper;
import com.htlb.knowledge.service.IRadarService;
import com.htlb.knowledge.util.HtmlText;
import com.htlb.knowledge.util.PdfText;
import com.htlb.knowledge.util.TextDiff;
import com.htlb.knowledge.util.UrlSafety;

/**
 * 时效雷达实现。
 *
 * 采用“抓取正文 → SHA-256 → 与上一快照比对 → 生成变更事件”的最小闭环；
 * 快照保留分段规范化正文（text_body），变更事件的逐字差异由
 * {@link TextDiff} 在新旧快照之间实时计算，读接口不触发任何抓取。
 *
 * @author htlb
 */
@Service
public class RadarServiceImpl implements IRadarService
{
    private static final Logger log = LoggerFactory.getLogger(RadarServiceImpl.class);
    private static final int MAX_BYTES = 2 * 1024 * 1024;
    private static final int EXCERPT_CHARS = 4000;
    /** 逐字 diff 的正文基线上限，避免快照表被超长页面撑爆 */
    private static final int MAX_BODY_CHARS = 300_000;
    private static final Pattern CHARSET = Pattern.compile("charset=([A-Za-z0-9_-]+)", Pattern.CASE_INSENSITIVE);

    private final HttpClient httpClient = buildHttpClient();

    private static HttpClient buildHttpClient()
    {
        HttpClient.Builder builder = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(10))
                .followRedirects(HttpClient.Redirect.NORMAL);
        if (System.getProperty("os.name", "").toLowerCase().contains("win"))
        {
            try
            {
                KeyStore keyStore = KeyStore.getInstance("Windows-ROOT");
                keyStore.load(null, null);
                TrustManagerFactory tmf = TrustManagerFactory.getInstance("SunX509");
                tmf.init(keyStore);
                SSLContext sslContext = SSLContext.getInstance("TLS");
                sslContext.init(null, tmf.getTrustManagers(), null);
                builder.sslContext(sslContext);
                log.info("雷达 HttpClient 使用 Windows-ROOT 系统根证书");
            }
            catch (Exception e)
            {
                log.warn("加载 Windows 根证书失败，回退 JDK 默认信任库：{}", e.getMessage());
            }
        }
        return builder.build();
    }

    @Autowired
    private HtlbEvidenceMapper mapper;

    @Override
    public Map<String, Object> checkDueSources(int limit)
    {
        int safeLimit = Math.max(1, Math.min(limit, 5));
        List<HtlbSource> sources = mapper.selectDueSources(safeLimit);
        List<Map<String, Object>> details = new ArrayList<>();
        int changed = 0;
        int failed = 0;
        for (HtlbSource source : sources)
        {
            Map<String, Object> detail = checkOne(source);
            details.add(detail);
            if (Boolean.TRUE.equals(detail.get("changed")))
            {
                changed++;
            }
            if (detail.get("error") != null)
            {
                failed++;
            }
        }
        Map<String, Object> summary = new LinkedHashMap<>();
        summary.put("due", sources.size());
        summary.put("checked", sources.size());
        summary.put("changed", changed);
        summary.put("failed", failed);
        summary.put("details", details);
        return summary;
    }

    @Override
    public Map<String, Object> checkSource(Long sourceId)
    {
        HtlbSource source = mapper.selectSourceById(sourceId);
        if (source == null)
        {
            throw new IllegalArgumentException("来源不存在：" + sourceId);
        }
        return checkOne(source);
    }

    @Override
    public Map<String, Object> snapshotDiff(Long changeId)
    {
        HtlbChangeEventView event = mapper.selectChangeEventById(changeId);
        if (event == null)
        {
            throw new IllegalArgumentException("变更事件不存在：" + changeId);
        }

        Map<String, Object> result = new LinkedHashMap<>();
        result.put("changeId", event.getId());
        result.put("sourceId", event.getSourceId());
        result.put("sourceTitle", event.getSourceTitle());
        result.put("sourceUrl", event.getSourceUrl());
        result.put("severity", event.getSeverity());
        result.put("createdAt", event.getCreatedAt());

        if (event.getNewSnapshotId() == null)
        {
            return unavailable(result, "该变更事件没有关联的新快照");
        }
        HtlbSourceSnapshot current = mapper.selectSnapshotById(event.getNewSnapshotId());
        if (current == null)
        {
            return unavailable(result, "新快照已不存在（可能被清理）");
        }
        result.put("newSnapshotId", current.getId());
        result.put("newFetchedAt", current.getFetchedAt());
        result.put("newLength", current.getTextLength());

        if (event.getOldSnapshotId() == null)
        {
            return unavailable(result, "首次抓取，没有可对比的历史快照");
        }
        HtlbSourceSnapshot previous = mapper.selectSnapshotById(event.getOldSnapshotId());
        if (previous == null)
        {
            return unavailable(result, "历史快照已不存在（可能被清理）");
        }
        result.put("oldSnapshotId", previous.getId());
        result.put("oldFetchedAt", previous.getFetchedAt());
        result.put("oldLength", previous.getTextLength());

        boolean oldFull = hasText(previous.getTextBody());
        boolean newFull = hasText(current.getTextBody());
        String oldText = oldFull ? previous.getTextBody() : previous.getTextExcerpt();
        String newText = newFull ? current.getTextBody() : current.getTextExcerpt();
        if (!hasText(newText))
        {
            return unavailable(result, "新快照没有可对比的正文（抓取失败或非文本内容）");
        }

        result.put("oldSource", oldFull ? "full" : "excerpt");
        result.put("newSource", newFull ? "full" : "excerpt");
        result.put("available", true);
        result.putAll(TextDiff.diff(oldText, newText));
        if (!oldFull || !newFull)
        {
            result.put("note", "该快照早于逐字 diff 版本，只保存了 4000 字摘要，差异范围以摘要为限");
        }
        return result;
    }

    private static Map<String, Object> unavailable(Map<String, Object> result, String reason)
    {
        result.put("available", false);
        result.put("reason", reason);
        return result;
    }

    private static boolean hasText(String value)
    {
        return value != null && !value.isEmpty();
    }

    private Map<String, Object> checkOne(HtlbSource source)
    {
        HtlbSourceSnapshot previous = mapper.selectLatestSnapshot(source.getId());
        Map<String, Object> detail = new LinkedHashMap<>();
        detail.put("sourceId", source.getId());
        detail.put("publisher", source.getPublisher());
        detail.put("url", source.getUrl());
        detail.put("changed", false);
        detail.put("error", null);

        if (!UrlSafety.isAllowed(source.getUrl()))
        {
            return recordFailure(source, previous, detail, "URL 不在允许抓取的范围内");
        }

        try
        {
            HttpRequest request = HttpRequest.newBuilder(URI.create(source.getUrl()))
                    .timeout(Duration.ofSeconds(25))
                    .header("User-Agent", "Mozilla/5.0 (compatible; HTLB-Radar/1.0; +https://github.com/eternity4719/HowToLiveBetter)")
                    .header("Accept", "text/html,application/xhtml+xml,application/json,text/plain;q=0.9,*/*;q=0.8")
                    .GET()
                    .build();
            HttpResponse<byte[]> response = httpClient.send(request, HttpResponse.BodyHandlers.ofByteArray());
            int status = response.statusCode();
            byte[] raw = response.body() == null ? new byte[0] : response.body();
            if (raw.length > MAX_BYTES)
            {
                raw = Arrays.copyOf(raw, MAX_BYTES);
            }
            String contentType = response.headers().firstValue("Content-Type").orElse("");
            String html = decodeBody(raw, contentType);
            String text = HtmlText.toText(html);
            String body = HtmlText.excerpt(HtmlText.toParagraphText(html), MAX_BODY_CHARS);
            String hash = sha256(raw);
            boolean ok = status >= 200 && status < 300;
            boolean previousValid = previous != null && previous.getContentHash() != null
                    && !previous.getContentHash().isEmpty();
            boolean changed = previousValid && !hash.equals(previous.getContentHash());
            String diff;
            if (previous == null)
            {
                diff = "首次抓取";
            }
            else if (!previousValid)
            {
                diff = "恢复抓取（上一次无有效正文）";
            }
            else if (changed)
            {
                diff = buildDiffSummary(previous.getTextExcerpt(), text);
            }
            else
            {
                diff = "无变化";
            }

            HtlbSourceSnapshot snapshot = new HtlbSourceSnapshot();
            snapshot.setSourceId(source.getId());
            snapshot.setHttpStatus(status);
            snapshot.setContentHash(hash);
            snapshot.setTextLength(text.length());
            snapshot.setTextExcerpt(HtmlText.excerpt(text, EXCERPT_CHARS));
            snapshot.setTextBody(body);
            snapshot.setDiffSummary(diff);
            snapshot.setErrorMsg(ok ? "" : "HTTP " + status);
            mapper.insertSnapshot(snapshot);

            if (changed)
            {
                insertChange(source, previous, snapshot, severity(previous.getTextLength(), text.length()),
                        "内容变化：" + diff);
            }
            else if (!ok && previous != null)
            {
                insertChange(source, previous, snapshot, "high", "抓取失败：HTTP " + status);
            }

            updateEntrySources(source, text, status, snapshot.getId());
            String newStatus = source.getStatus();
            if (ok && !"paused".equals(newStatus))
            {
                newStatus = Integer.valueOf(1).equals(source.getRadarEnabled()) ? "active" : "registered";
            }
            mapper.updateSourceAfterCheck(source.getId(), status, hash, newStatus);

            detail.put("httpStatus", status);
            detail.put("snapshotId", snapshot.getId());
            detail.put("textLength", text.length());
            detail.put("changed", changed);
            detail.put("diff", diff);
            detail.put("status", newStatus);
            return detail;
        }
        catch (InterruptedException e)
        {
            Thread.currentThread().interrupt();
            return recordFailure(source, previous, detail, "抓取被中断");
        }
        catch (Exception e)
        {
            log.warn("来源抓取失败 #{} {}: {}", source.getId(), source.getUrl(), e.getMessage());
            return recordFailure(source, previous, detail, e.getClass().getSimpleName() + ": " + e.getMessage());
        }
    }

    private Map<String, Object> recordFailure(HtlbSource source, HtlbSourceSnapshot previous,
            Map<String, Object> detail, String message)
    {
        String error = clean(message, 500);
        HtlbSourceSnapshot snapshot = new HtlbSourceSnapshot();
        snapshot.setSourceId(source.getId());
        snapshot.setHttpStatus(null);
        snapshot.setContentHash("");
        snapshot.setTextLength(0);
        snapshot.setTextExcerpt("");
        snapshot.setTextBody("");
        snapshot.setDiffSummary("");
        snapshot.setErrorMsg(error);
        mapper.insertSnapshot(snapshot);

        boolean report = previous == null || previous.getHttpStatus() != null
                || !error.equals(previous.getErrorMsg());
        if (report)
        {
            insertChange(source, previous, snapshot, "high", "抓取失败：" + error);
        }
        updateEntrySources(source, "", null, snapshot.getId());
        mapper.updateSourceAfterCheck(source.getId(), null, "", source.getStatus());

        detail.put("httpStatus", null);
        detail.put("snapshotId", snapshot.getId());
        detail.put("textLength", 0);
        detail.put("changed", false);
        detail.put("diff", "");
        detail.put("status", source.getStatus());
        detail.put("error", error);
        return detail;
    }

    private void insertChange(HtlbSource source, HtlbSourceSnapshot previous, HtlbSourceSnapshot current,
            String severity, String summary)
    {
        HtlbChangeEventView event = new HtlbChangeEventView();
        event.setSourceId(source.getId());
        event.setOldSnapshotId(previous == null ? null : previous.getId());
        event.setNewSnapshotId(current.getId());
        event.setSeverity(severity);
        event.setSummary(clean(summary, 1400));
        List<String> keys = mapper.selectEntryKeysBySource(source.getId());
        event.setAffectedEntryKeys(String.join(",", keys));
        mapper.insertChangeEvent(event);
    }

    private void updateEntrySources(HtlbSource source, String text, Integer httpStatus, Long snapshotId)
    {
        List<HtlbEntrySourceView> links = mapper.selectEntrySourcesBySource(source.getId());
        boolean ok = httpStatus != null && httpStatus >= 200 && httpStatus < 300;
        for (HtlbEntrySourceView link : links)
        {
            String status;
            if (!ok)
            {
                status = "broken";
            }
            else if (HtmlText.quoteMatches(link.getQuote(), text))
            {
                status = "verified";
            }
            else
            {
                status = "reachable";
            }
            mapper.updateEntrySourceVerify(link.getId(), status, snapshotId);
        }
    }

    private String decodeBody(byte[] raw, String contentType)
    {
        String type = contentType == null ? "" : contentType.toLowerCase();
        if (type.contains("application/pdf") || type.startsWith("image/") || type.contains("octet-stream"))
        {
            return "[非文本内容 " + raw.length + " bytes, " + contentType + "]";
        }
        Charset charset = StandardCharsets.UTF_8;
        Matcher matcher = CHARSET.matcher(contentType == null ? "" : contentType);
        if (matcher.find())
        {
            try
            {
                charset = Charset.forName(matcher.group(1));
            }
            catch (Exception ignored)
            {
                charset = StandardCharsets.UTF_8;
            }
        }
        return new String(raw, charset);
    }

    private static String severity(Integer oldLength, int newLength)
    {
        if (oldLength == null || oldLength == 0)
        {
            return "medium";
        }
        double ratio = Math.abs(newLength - oldLength) / (double) oldLength;
        return ratio >= 0.2 ? "high" : "medium";
    }

    private static String buildDiffSummary(String oldText, String newText)
    {
        String oldValue = oldText == null ? "" : oldText;
        String newValue = newText == null ? "" : newText;
        int max = Math.min(oldValue.length(), newValue.length());
        int first = 0;
        while (first < max && oldValue.charAt(first) == newValue.charAt(first))
        {
            first++;
        }
        int start = Math.max(0, first - 30);
        int end = Math.min(newValue.length(), first + 90);
        String snippet = newValue.substring(start, end).replaceAll("\\s+", " ").trim();
        String summary = "长度 " + oldValue.length() + " → " + newValue.length()
                + "；首处差异（位置 " + first + "）：…" + snippet + "…";
        return clean(summary, 900);
    }

    private static String sha256(byte[] bytes)
    {
        try
        {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            byte[] hash = digest.digest(bytes);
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

    private static String clean(String value, int max)
    {
        if (value == null)
        {
            return "";
        }
        String s = value.replaceAll("\\s+", " ").trim();
        return s.length() <= max ? s : s.substring(0, max);
    }
}
