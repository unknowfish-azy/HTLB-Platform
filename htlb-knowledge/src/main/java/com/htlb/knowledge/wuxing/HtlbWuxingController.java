package com.htlb.knowledge.wuxing;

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
 * 五行人格 API。
 *
 * <p>本控制器只是薄代理：推导在本地 Python 服务 {@code wuxing_server} 完成
 * （出生 -> 四柱 -> 日主 -> 五行 -> 十四主星）。
 *
 * <p>典型用法：
 * <pre>
 * GET  /api/htlb/wuxing/persona?birth=1990-05-15T14:30&amp;gender=male
 * POST /api/htlb/wuxing/persona   {"birth":"1990-05-15T14:30","gender":"male"}
 * </pre>
 *
 * <p>⚠ 结果属传统术数文化参照，非客观心理测评，前端须标注免责声明。
 *
 * @author htlb
 */
@Anonymous
@RestController
@RequestMapping("/api/htlb/wuxing")
public class HtlbWuxingController extends BaseController
{
    @Autowired
    private WuxingService service;

    /** 五行人格（GET，参数在 query string） */
    @GetMapping("/persona")
    public AjaxResult persona(@RequestParam(required = false) String birth,
            @RequestParam(required = false) String when,
            @RequestParam(required = false) String gender,
            @RequestParam(required = false) String city,
            @RequestParam(required = false) Double lng)
    {
        String b = (birth != null && !birth.isEmpty()) ? birth : when;
        return success(service.persona(b, gender, city, lng));
    }

    /** 五行人格（POST，参数在 body） */
    @PostMapping("/persona-post")
    public AjaxResult personaPost(@RequestBody(required = false) Map<String, Object> body)
    {
        if (body == null)
        {
            throw new WuxingException(400, "请求体为空");
        }
        Object b = body.get("birth");
        if (b == null)
        {
            b = body.get("when");
        }
        Object g = body.get("gender");
        Object c = body.get("city");
        Object l = body.get("lng");
        Double lng = null;
        if (l instanceof Number)
        {
            lng = ((Number) l).doubleValue();
        }
        else if (l != null)
        {
            try
            {
                lng = Double.valueOf(l.toString());
            }
            catch (NumberFormatException ignored)
            {
                lng = null;
            }
        }
        return success(service.persona(
                b == null ? null : b.toString(),
                g == null ? null : g.toString(),
                c == null ? null : c.toString(),
                lng));
    }

    /** 本地五行人格服务是否在线 */
    @GetMapping("/status")
    public AjaxResult status()
    {
        return success(service.available() ? "online" : "offline");
    }

    @ExceptionHandler(WuxingException.class)
    public AjaxResult handleWuxingException(WuxingException e)
    {
        AjaxResult r = AjaxResult.error(e.getMessage());
        r.put(AjaxResult.CODE_TAG, e.getCode());
        return r;
    }
}
