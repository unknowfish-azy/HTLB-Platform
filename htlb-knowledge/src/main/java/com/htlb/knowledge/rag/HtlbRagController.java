package com.htlb.knowledge.rag;

import java.util.Map;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import com.htlb.common.core.controller.BaseController;
import com.htlb.common.core.domain.AjaxResult;

/**
 * RAG 检索 API。
 *
 * <p>本控制器只是薄代理：所有检索在本地 Python 服务 {@code rag_server} 完成
 * （SQLite FTS5 + 中文 bigram + BM25，A–G 多模块；{@code mode=vector/hybrid}
 * 时另走 BGE-small-zh-v1.5 向量通道，两者以 RRF 融合）。
 *
 * <p>典型用法：
 * <pre>
 * GET  /api/htlb/rag/search?q=乾卦&amp;module=D&amp;topK=5
 * GET  /api/htlb/rag/search?q=感情总是重复踩坑&amp;mode=hybrid
 * POST /api/htlb/rag/search   {"query":"乾卦","module":"D","topK":5,"context":true}
 * </pre>
 *
 * @author htlb
 */
@RestController
@RequestMapping("/api/htlb/rag")
public class HtlbRagController extends BaseController
{
    @Autowired
    private RagService service;

    /** RAG 检索（GET，参数在 query string） */
    @GetMapping("/search")
    public AjaxResult search(@RequestParam(required = false) String q,
            @RequestParam(required = false) String query,
            @RequestParam(required = false) String module,
            @RequestParam(required = false) String kind,
            @RequestParam(required = false) String grade,
            @RequestParam(required = false) String scope,
            @RequestParam(required = false) Integer topK,
            @RequestParam(required = false, defaultValue = "false") boolean context,
            @RequestParam(required = false) String mode)
    {
        String qq = (q != null && !q.isEmpty()) ? q : query;
        return success(service.search(qq, module, kind, grade, scope, topK,
                context, mode));
    }

    /** RAG 检索（POST，参数在 body） */
    @PostMapping("/search-post")
    public AjaxResult searchPost(@RequestBody(required = false) Map<String, Object> body)
    {
        if (body == null)
        {
            throw new RagException(400, "请求体为空");
        }
        String query = str(body.get("query") != null ? body.get("query") : body.get("q"));
        Integer topK = intVal(body.get("topK") != null ? body.get("topK") : body.get("top_k"));
        Boolean context = boolVal(body.get("context"));
        return success(service.search(query,
                str(body.get("module")), str(body.get("kind")),
                str(body.get("grade")), str(body.get("scope")),
                topK, Boolean.TRUE.equals(context),
                str(body.get("mode"))));
    }

    /**
     * 日历日课区间查询（G 模块）。
     *
     * <pre>
     * GET /api/htlb/rag/days?from=2026-10-01&amp;to=2026-10-31
     * GET /api/htlb/rag/days?from=2026-10-21&amp;to=2026-10-21&amp;full=1
     * </pre>
     */
    @GetMapping("/days")
    public AjaxResult days(@RequestParam(required = false) String from,
            @RequestParam(required = false) String to,
            @RequestParam(required = false, defaultValue = "false") boolean full)
    {
        return success(service.days(from, to, full));
    }

    /** 本地 RAG 服务是否在线 */
    @GetMapping("/status")
    public AjaxResult status()
    {
        return success(service.available() ? "online" : "offline");
    }

    /**
     * 本地 RAG 服务完整健康载荷（含向量通道状态）。离线时 data 为 null。
     *
     * <p>前端用它判断当前检索结果**是否真的经过语义通道**——向量索引缺失时
     * 服务会自动降级成纯关键词，不报错但召回变差，这个差别要让用户看得见。
     */
    @GetMapping("/health")
    public AjaxResult health()
    {
        return success(service.health());
    }

    // ---------------------------------------------------------- 小工具
    private static String str(Object o)
    {
        return (o == null) ? null : o.toString();
    }

    private static Integer intVal(Object o)
    {
        if (o == null)
        {
            return null;
        }
        if (o instanceof Number)
        {
            return ((Number) o).intValue();
        }
        try
        {
            return Integer.valueOf(o.toString());
        }
        catch (NumberFormatException e)
        {
            return null;
        }
    }

    private static Boolean boolVal(Object o)
    {
        if (o == null)
        {
            return Boolean.FALSE;
        }
        if (o instanceof Boolean)
        {
            return (Boolean) o;
        }
        return Boolean.valueOf(o.toString());
    }

    @ExceptionHandler(RagException.class)
    public AjaxResult handleRagException(RagException e)
    {
        AjaxResult r = AjaxResult.error(e.getMessage());
        r.put(AjaxResult.CODE_TAG, e.getCode());
        return r;
    }
}
