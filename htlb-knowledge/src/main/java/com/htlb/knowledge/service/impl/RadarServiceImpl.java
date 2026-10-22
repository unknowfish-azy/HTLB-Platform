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
import com.htlb.knowledge.radar.BrowserFetchService;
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
    /** PDF 的体积上限单独放宽：截断即不可解析，而提取后的文本量远小于二进制本身 */
    private static final int PDF_MAX_BYTES = 16 * 1024 * 1024;
    private static final int EXCERPT_CHARS = 4000;
    /** 逐字 diff 的正文基线上限，避免快照表被超长页面撑爆 */
    private static final int MAX_BODY_CHARS = 300_000;
    private static final Pattern CHARSET = Pattern.compile("charset=([A-Za-z0-9_-]+)", Pattern.CASE_INSENSITIVE);
    /** 从 https://host/path 里取 host，用于把同一站点的来源串到一条抓取队列上 */
    private static final Pattern HOST = Pattern.compile("^https?://([^/:?#]+)", Pattern.CASE_INSENSITIVE);

    /** 单次任务最多取多少个到期来源（原来硬编码 5，导致 20 个启用源要 4 天才轮完） */
    @Value("${htlb.radar.max-per-run:20}")
    private int maxPerRun;

    /** 跨域并发度；同一域名仍然串行，避免把政府站点打痛 */
    @Value("${htlb.radar.parallel:4}")
    private int parallel;

    /** 同一域名两次请求之间的最小间隔，0 表示不限 */
    @Value("${htlb.radar.per-domain-gap-ms:1200}")
    private long perDomainGapMs;

    /** 整轮任务的兜底超时，防止某个源卡死拖住定时任务 */
    @Value("${htlb.radar.run-timeout-minutes:15}")
    private long runTimeoutMinutes;

    private final HttpClient httpClient = buildHttpClient();
    private ExecutorService pool;

    @PostConstruct
    public void initPool()
    {
        pool = Executors.newFixedThreadPool(Math.max(1, parallel), new ThreadFactory()
        {
            private int seq = 0;

            @Override
            public Thread newThread(Runnable r)
            {
                Thread t = new Thread(r, "htlb-radar-" + (++seq));
                t.setDaemon(true);
                return t;
            }
        });
    }

    @PreDestroy
    public void shutdownPool()
    {
        if (pool != null)
        {
            pool.shutdownNow();
        }
    }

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

    @Autowired(required = false)
    private BrowserFetchService browserService;

    @Override
    public Map<String, Object> checkDueSources(int limit)
    {
        int safeLimit = Math.max(1, Math.min(limit, maxPerRun));
        List<HtlbSource> sources = mapper.selectDueSources(safeLimit);

        // 按域名分组：组内串行（同一站点之间留出间隔，不给政府站压力），组间并发。
        // 这样一轮就能把 20 个启用源跑完，轮转周期从 4 天压到 1 天，
        // 同时任何单一站点看到的仍然是「一次一个请求」的节奏。
        Map<String, List<HtlbSource>> byHost = new LinkedHashMap<>();
        for (HtlbSource source : sources)
        {
            byHost.computeIfAbsent(hostOf(source.getUrl()), k -> new ArrayList<>()).add(source);
        }

        List<Map<String, Object>> details = Collections.synchronizedList(new ArrayList<>());
        AtomicInteger changed = new AtomicInteger();
        AtomicInteger failed = new AtomicInteger();
        List<Callable<Void>> tasks = new ArrayList<>();
        for (Map.Entry<String, List<HtlbSource>> entry : byHost.entrySet())
        {
            tasks.add(() -> {
                List<HtlbSource> group = entry.getValue();
                for (int i = 0; i < group.size(); i++)
                {
                    if (i > 0 && perDomainGapMs > 0)
                    {
                        Thread.sleep(perDomainGapMs);
                    }
                    Map<String, Object> detail = checkOne(group.get(i));
                    details.add(detail);
                    if (Boolean.TRUE.equals(detail.get("changed")))
                    {
                        changed.incrementAndGet();
                    }
                    if (detail.get("error") != null)
                    {
                        failed.incrementAndGet();
                    }
                }
                return null;
            });
        }

        long start = System.currentTimeMillis();
        ExecutorService executor = pool != null ? pool : Executors.newSingleThreadExecutor();
        try
        {
            executor.invokeAll(tasks, Math.max(1, runTimeoutMinutes), TimeUnit.MINUTES);
        }
        catch (InterruptedException e)
        {
            Thread.currentThread().interrupt();
            log.warn("雷达任务被中断");
        }
        finally
        {
            if (executor != pool)
            {
                executor.shutdown();
            }
        }

        Map<String, Object> summary = new LinkedHashMap<>();
        summary.put("due", sources.size());
        summary.put("checked", details.size());
        summary.put("changed", changed.get());
        summary.put("failed", failed.get());
        summary.put("hosts", byHost.size());
        summary.put("parallel", Math.max(1, parallel));
        summary.put("elapsedMs", System.currentTimeMillis() - start);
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
                    .header("Accept", "text/html,application/xhtml+xml,application/json,application/pdf,text/plain;q=0.9,*/*;q=0.8")
                    .header("Accept-Language", "zh-CN,zh;q=0.9,en;q=0.8")
                    .GET()
                    .build();
            HttpResponse<byte[]> response = httpClient.send(request, HttpResponse.BodyHandlers.ofByteArray());
            int status = response.statusCode();
            byte[] raw = response.body() == null ? new byte[0] : response.body();
            String contentType = response.headers().firstValue("Content-Type").orElse("");
            // PDF 靠文件尾部的交叉引用表定位对象，截断就解析不出来，
            // 所以对 PDF 单独放宽体积上限（实测卫健委那份急救指南是 2.7 MB）。
            // 注：ifrc.org 的 403 是服务端防护，换任何 UA 都拿不到，与体积无关。
            boolean pdf = PdfText.isPdf(contentType, source.getUrl());
            int cap = pdf ? PDF_MAX_BYTES : MAX_BYTES;
            if (raw.length > cap)
            {
                raw = Arrays.copyOf(raw, cap);
            }
            String html = "";
            boolean spaShell = false;
            boolean browserUsed = false;
            String text;
            String body;
            String hashSource = "http-raw";
            String browserFallbackText = null;
            if (pdf)
            {
                text = PdfText.toText(raw);
                body = HtmlText.excerpt(text, MAX_BODY_CHARS);
            }
            else
            {
                html = decodeBody(raw, contentType);
                spaShell = HtmlText.looksLikeSpaShell(html);
                text = HtmlText.toText(html);
                body = HtmlText.excerpt(HtmlText.toParagraphText(html), MAX_BODY_CHARS);

                // SPA 空壳兜底：用 Playwright MCP 浏览器渲染再抓正文
                // 浏览器失败时保持原 HTTP 结果，不影响雷达主流程。
                if (spaShell && browserService != null && browserService.isEnabled())
                {
                    try
                    {
                        String fetched = browserService.fetchText(source.getUrl(), MAX_BODY_CHARS);
                        if (fetched != null && !fetched.isBlank() && fetched.length() > text.length())
                        {
                            browserFallbackText = fetched;
                            text = fetched;
                            body = fetched.length() > MAX_BODY_CHARS
                                    ? fetched.substring(0, MAX_BODY_CHARS) : fetched;
                            browserUsed = true;
                            log.info("雷达 #{} 用浏览器兜底 SPA shell：{} ({} -> {} chars)",
                                    source.getId(), source.getUrl(),
                                    HtmlText.toText(html).length(), text.length());
                        }
                    }
                    catch (Exception e)
                    {
                        log.debug("雷达 #{} 浏览器兜底异常，保留 HTTP 结果：{}", source.getId(), e.getMessage());
                    }
                }
            }
            // 正文哈希：浏览器兜底时用正文哈希而非原始 shell bytes，否则 SPA 站点永远「变化」
            String hash;
            if (browserUsed)
            {
                hash = sha256(text.getBytes(StandardCharsets.UTF_8));
                hashSource = "browser-text";
            }
            else
            {
                hash = sha256(raw);
            }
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

            updateEntrySources(source, text, status, snapshot.getId(), spaShell);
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
            detail.put("kind", pdf ? "pdf" : (spaShell ? "spa-shell" : "html"));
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
            return recordFailure(source, previous, detail, classify(e));
        }
    }

    /**
     * 把抓取异常归成可辨识的类别。
     *
     * 实测 ga.sz.gov.cn 握手报 BAD_ECPOINT，服务端椭圆曲线参数有问题，
     * default / TLS1.2 / 关闭校验三种方式全部失败，属客户端修不了的服务端故障。
     * 这类失败不该和「网页 404」混在一起，分类后才能看出该修配置还是该换来源。
     */
    private static String classify(Throwable e)
    {
        String name = e.getClass().getSimpleName();
        String message = e.getMessage() == null ? "" : e.getMessage();
        if (name.contains("SSL") || message.contains("BAD_ECPOINT") || message.contains("SSLHandshake"))
        {
            return "ssl-error: " + clean(message, 200);
        }
        if (name.contains("Timeout") || message.contains("timed out"))
        {
            return "timeout: " + clean(message, 200);
        }
        if (name.contains("Connect"))
        {
            return "connect-error: " + clean(message, 200);
        }
        return name + ": " + clean(message, 300);
    }

    /** 取 URL 的主机名，用于把同一站点的来源排进同一条串行队列；取不到就退化成整串 URL */
    private static String hostOf(String url)
    {
        if (url == null)
        {
            return "unknown";
        }
        Matcher matcher = HOST.matcher(url.trim());
        return matcher.find() ? matcher.group(1).toLowerCase() : url.trim();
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
        updateEntrySources(source, "", null, snapshot.getId(), false);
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

    /**
     * 回写条目-来源的引文核验状态。
     *
     * 四态：broken（抓不到）/ verified（引文逐字命中）/ js_rendered（页面是 JS 空壳，
     * 静态抓取拿不到正文，需要浏览器才能判）/ reachable（抓到了但引文没对上）。
     *
     * js_rendered 是新增的一态。之前这类来源会被标成 reachable，看起来像「核验过、
     * 只是没匹配上」，实际是根本没拿到正文——两者对用户的含义完全不同，必须分开。
     */
    private void updateEntrySources(HtlbSource source, String text, Integer httpStatus, Long snapshotId,
            boolean spaShell)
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
            else if (spaShell)
            {
                status = "js_rendered";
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
