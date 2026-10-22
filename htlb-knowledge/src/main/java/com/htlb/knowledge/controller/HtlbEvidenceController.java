package com.htlb.knowledge.controller;

import java.util.List;
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.util.StringUtils;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import com.htlb.common.core.controller.BaseController;
import com.htlb.common.core.domain.AjaxResult;
import com.htlb.knowledge.domain.HtlbChangeEventView;
import com.htlb.knowledge.domain.HtlbEntrySourceView;
import com.htlb.knowledge.domain.HtlbSource;
import com.htlb.knowledge.service.IEvidenceService;
import com.htlb.knowledge.service.IRadarService;

/**
 * 证据来源与时效雷达 API。
 *
 * 读接口匿名；会触发网络抓取或改状态的接口只允许本机，或带 X-Radar-Token。
 *
 * @author htlb
 */
@RestController
@RequestMapping("/api/htlb")
public class HtlbEvidenceController extends BaseController
{
    @Autowired
    private IEvidenceService evidenceService;

    @Autowired
    private IRadarService radarService;

    @Autowired
    private com.htlb.knowledge.radar.BrowserFetchService browserService;

    @Value("${htlb.radar.token:}")
    private String radarToken;

    /** 条目详情页的结构化来源卡片 */
    @GetMapping("/entries/{entryKey}/sources")
    public AjaxResult entrySources(@PathVariable String entryKey)
    {
        List<HtlbEntrySourceView> list = evidenceService.listEntrySources(entryKey);
        return success(list);
    }

    /** 按 URL 查询来源/引文核验状态（精确命中或同域汇总），供阵盘外环点亮 */
    @GetMapping("/sources/verify")
    public AjaxResult sourceVerify(@RequestParam String url)
    {
        return success(evidenceService.describeSourceVerify(url));
    }

    /** 来源登记列表（管理/调试用） */
    @GetMapping("/sources")
    public AjaxResult sources(@RequestParam(required = false) String status,
            @RequestParam(required = false) Integer radarEnabled,
            @RequestParam(defaultValue = "200") int limit)
    {
        return success(evidenceService.listSources(status, radarEnabled, limit));
    }

    /** 雷达来源列表：默认只取启用的 20 个 */
    @GetMapping("/radar/sources")
    public AjaxResult radarSources(@RequestParam(defaultValue = "50") int limit)
    {
        return success(evidenceService.listSources(null, 1, limit));
    }

    /** 变更事件列表：默认待复核 */
    @GetMapping("/radar/changes")
    public AjaxResult changes(@RequestParam(required = false) String status,
            @RequestParam(defaultValue = "50") int limit)
    {
        return success(evidenceService.listChanges(status, limit));
    }

    /** 变更事件的逐字差异：在新旧快照正文之间实时计算，只读不抓取 */
    @GetMapping("/radar/changes/{id}/diff")
    public AjaxResult changeDiff(@PathVariable Long id)
    {
        return success(radarService.snapshotDiff(id));
    }

    /** 手动检查到期来源（默认 3 个，最多 5 个） */
    @PostMapping("/radar/check")
    public AjaxResult check(HttpServletRequest request,
            @RequestParam(defaultValue = "3") int limit)
    {
        if (!canOperate(request))
        {
            return error("仅允许本机访问，或提供有效的 X-Radar-Token");
        }
        return success(radarService.checkDueSources(limit));
    }

    /** 手动检查指定来源 */
    @PostMapping("/radar/sources/{id}/check")
    public AjaxResult checkSource(HttpServletRequest request, @PathVariable Long id)
    {
        if (!canOperate(request))
        {
            return error("仅允许本机访问，或提供有效的 X-Radar-Token");
        }
        return success(radarService.checkSource(id));
    }

    /** 复核变更事件：status=confirmed/dismissed */
    @PostMapping("/radar/changes/{id}/review")
    public AjaxResult reviewChange(HttpServletRequest request, @PathVariable Long id,
            @RequestParam String status,
            @RequestParam(required = false) String note)
    {
        if (!canOperate(request))
        {
            return error("仅允许本机访问，或提供有效的 X-Radar-Token");
        }
        evidenceService.reviewChange(id, status, note, "local");
        return success();
    }

    /** 浏览器 MCP 状态（enabled/running/ready/last_error），只读 */
    @GetMapping("/radar/browser/status")
    public AjaxResult browserStatus()
    {
        return success(browserService.status());
    }

    /** 浏览器 MCP 连通性自检（拉起浏览器打开 example.com），只读 */
    @GetMapping("/radar/browser/probe")
    public AjaxResult browserProbe()
    {
        return success(browserService.probe());
    }

    /** 浏览器抓取指定 URL 正文（SPA 兜底调试用），触发真实渲染需本机或令牌 */
    @GetMapping("/radar/browser/fetch")
    public AjaxResult browserFetch(HttpServletRequest request, @RequestParam String url,
            @RequestParam(name = "max_chars", defaultValue = "12000") int maxChars)
    {
        if (!canOperate(request))
        {
            return error("仅允许本机访问，或提供有效的 X-Radar-Token");
        }
        String text = browserService.fetchText(url, maxChars);
        java.util.Map<String, Object> out = new java.util.HashMap<>();
        out.put("ok", text != null);
        out.put("chars", text == null ? 0 : text.length());
        out.put("text", text == null ? "" : (text.length() > 2000 ? text.substring(0, 2000) : text));
        return success(out);
    }

    @ExceptionHandler(IllegalArgumentException.class)
    public AjaxResult handleIllegalArgument(IllegalArgumentException e)
    {
        return error(e.getMessage());
    }

    private boolean canOperate(HttpServletRequest request)
    {
        String remote = request.getRemoteAddr();
        if ("127.0.0.1".equals(remote) || "0:0:0:0:0:0:0:1".equals(remote) || "::1".equals(remote))
        {
            return true;
        }
        String token = request.getHeader("X-Radar-Token");
        return StringUtils.hasText(radarToken) && radarToken.equals(token);
    }
}
