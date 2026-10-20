package com.htlb.knowledge.qimen;

import java.util.Map;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import com.htlb.common.annotation.Anonymous;
import com.htlb.common.core.controller.BaseController;
import com.htlb.common.core.domain.AjaxResult;

/**
 * 奇门遁甲排盘 API。
 *
 * <p>本控制器只是薄代理：所有排盘计算在本地 Python 服务 {@code qimen_server} 完成
 * （算法来源 qfdk/qimen，MIT，已与上游实跑逐盘比对一致）。
 *
 * <p>典型用法：
 * <pre>
 * GET  /api/htlb/qimen/pan?when=2026-10-20T16:00&amp;method=时家
 * POST /api/htlb/qimen/pan   {"when":"2026-10-20T16:00","method":"时家"}
 * </pre>
 *
 * @author htlb
 */
@Anonymous
@RestController
@RequestMapping("/api/htlb/qimen")
public class HtlbQimenController extends BaseController
{
    @Autowired
    private QimenService service;

    /** 排一盘奇门（GET，参数在 query string） */
    @GetMapping("/pan")
    public AjaxResult pan(@RequestParam(required = false) String when,
            @RequestParam(required = false) String method)
    {
        return success(service.pan(when, method));
    }

    /** 排一盘奇门（POST，参数在 body） */
    @PostMapping("/pan-post")
    public AjaxResult panPost(@RequestBody(required = false) Map<String, Object> body)
    {
        String when = null;
        String method = null;
        if (body != null)
        {
            Object w = body.get("when");
            if (w == null)
            {
                w = body.get("date");
            }
            if (w == null)
            {
                w = body.get("birth");
            }
            when = (w == null) ? null : w.toString();
            Object m = body.get("method");
            method = (m == null) ? null : m.toString();
        }
        return success(service.pan(when, method));
    }

    /** 本地奇门服务是否在线 */
    @GetMapping("/status")
    public AjaxResult status()
    {
        return success(service.available() ? "online" : "offline");
    }

    @ExceptionHandler(QimenException.class)
    public AjaxResult handleQimenException(QimenException e)
    {
        AjaxResult r = AjaxResult.error(e.getMessage());
        r.put(AjaxResult.CODE_TAG, e.getCode());
        return r;
    }
}
