package com.htlb.knowledge.controller;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import com.htlb.common.annotation.Anonymous;
import com.htlb.common.core.controller.BaseController;
import com.htlb.common.core.domain.AjaxResult;
import com.htlb.knowledge.domain.HtlbDecisionRequest;
import com.htlb.knowledge.domain.HtlbDecisionReviewRequest;
import com.htlb.knowledge.service.IDecisionService;

/**
 * 决策记录 API（匿名、按 X-Anon-Id 隔离）。
 *
 * @author htlb
 */
@Anonymous
@RestController
@RequestMapping("/api/htlb/decisions")
public class HtlbDecisionController extends BaseController
{
    @Autowired
    private IDecisionService service;

    @PostMapping
    public AjaxResult create(@RequestHeader(value = "X-Anon-Id", required = false) String anonId,
            @RequestBody HtlbDecisionRequest request)
    {
        return success(service.create(anonId, request));
    }

    @GetMapping
    public AjaxResult list(@RequestHeader(value = "X-Anon-Id", required = false) String anonId,
            @RequestParam(defaultValue = "50") int limit)
    {
        return success(service.list(anonId, limit));
    }

    @GetMapping("/{id}")
    public AjaxResult detail(@RequestHeader(value = "X-Anon-Id", required = false) String anonId,
            @PathVariable Long id)
    {
        return success(service.detail(id, anonId));
    }

    @PostMapping("/{id}/review")
    public AjaxResult review(@RequestHeader(value = "X-Anon-Id", required = false) String anonId,
            @PathVariable Long id,
            @RequestBody HtlbDecisionReviewRequest request)
    {
        return success(service.review(id, anonId, request));
    }

    @DeleteMapping("/{id}")
    public AjaxResult delete(@RequestHeader(value = "X-Anon-Id", required = false) String anonId,
            @PathVariable Long id)
    {
        service.delete(id, anonId);
        return success();
    }

    @ExceptionHandler(IllegalArgumentException.class)
    public AjaxResult handleIllegalArgument(IllegalArgumentException e)
    {
        return error(e.getMessage());
    }
}
