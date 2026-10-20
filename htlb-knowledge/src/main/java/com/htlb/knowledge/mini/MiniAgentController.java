package com.htlb.knowledge.mini;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import com.htlb.common.annotation.Anonymous;
import com.htlb.common.core.domain.AjaxResult;
import com.htlb.knowledge.mini.dto.MiniChatRequest;
import com.htlb.knowledge.mini.dto.MiniChatResponse;
import com.htlb.knowledge.mini.dto.MiniStatus;
import com.htlb.knowledge.mini.dto.MiniTool;

/**
 * Mini 微型算卦智能体 API（薄代理到本地 Python 服务）。
 *
 * <p>路由与 HtlbCalcController 对齐：{@code /api/htlb/mini/*}。
 * 端点匿名开放（@Anonymous），便于体验页直接调用。</p>
 *
 * @author htlb
 */
@Anonymous
@RestController
@RequestMapping("/api/htlb/mini")
public class MiniAgentController
{
    @Autowired
    private MiniAgentService service;

    @GetMapping("/status")
    public AjaxResult status()
    {
        MiniStatus s = service.status();
        return AjaxResult.success(s);
    }

    @GetMapping("/tools")
    public AjaxResult tools()
    {
        return AjaxResult.success(service.tools());
    }

    @PostMapping("/chat")
    public AjaxResult chat(@RequestBody(required = false) MiniChatRequest req)
    {
        if (req == null || req.getMessage() == null || req.getMessage().trim().isEmpty())
        {
            return withCode(400, "问题不能为空");
        }
        if (req.getMessage().length() > 2000)
        {
            return withCode(400, "问题不能超过 2000 字");
        }
        MiniChatResponse resp = service.chat(req);
        return AjaxResult.success(resp);
    }

    @ExceptionHandler(MiniAgentException.class)
    public AjaxResult handleMini(MiniAgentException e)
    {
        AjaxResult r = AjaxResult.error(e.getMessage());
        r.put(AjaxResult.CODE_TAG, e.getCode());
        return r;
    }

    /** AjaxResult 默认 error 固定 500，这里把语义状态码回写到 code 字段。 */
    private static AjaxResult withCode(int code, String msg)
    {
        AjaxResult r = AjaxResult.error(msg);
        r.put(AjaxResult.CODE_TAG, code);
        return r;
    }
}
