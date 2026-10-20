package com.htlb.knowledge.controller;

import java.util.HashMap;
import java.util.Map;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import com.htlb.common.annotation.Anonymous;
import com.htlb.common.core.controller.BaseController;
import com.htlb.common.core.domain.AjaxResult;
import com.htlb.knowledge.service.ICalcService;

/**
 * 算账器 API（规则、参数、计算）。
 *
 * @author htlb
 */
@Anonymous
@RestController
@RequestMapping("/api/htlb/calc")
public class HtlbCalcController extends BaseController
{
    @Autowired
    private ICalcService service;

    @GetMapping("/rules")
    public AjaxResult rules()
    {
        return success(service.listRules());
    }

    @GetMapping("/rules/{ruleKey}")
    public AjaxResult rule(@PathVariable String ruleKey)
    {
        return success(service.getRule(ruleKey));
    }

    @PostMapping("/{ruleKey}")
    public AjaxResult calculate(@PathVariable String ruleKey,
            @RequestBody(required = false) Map<String, Object> inputs)
    {
        return success(service.calculate(ruleKey, inputs == null ? new HashMap<>() : inputs));
    }

    @ExceptionHandler(IllegalArgumentException.class)
    public AjaxResult handleIllegalArgument(IllegalArgumentException e)
    {
        return error(e.getMessage());
    }
}
