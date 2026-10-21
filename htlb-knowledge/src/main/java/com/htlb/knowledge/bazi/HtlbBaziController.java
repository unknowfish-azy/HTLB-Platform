package com.htlb.knowledge.bazi;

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
 * 八字排盘 API。
 *
 * <p>本控制器只是薄代理：排盘在本地 Python 服务 {@code bazi_server} 完成
 * （出生 -> 四柱 -> 十神/强弱 -> 格局 -> 喜用神 -> 大运流年，底层 tianzhi-core，MIT）。
 *
 * <p>典型用法：
 * <pre>
 * GET  /api/htlb/bazi/paipan?birth=1990-05-15T14:30&amp;gender=male&amp;city=北京
 * POST /api/htlb/bazi/paipan   {"birth":"1990-05-15T14:30","gender":"male","luckCount":8}
 * GET  /api/htlb/bazi/summary?birth=1990-05-15T14:30   （人话摘要，可直接喂 LLM）
 * </pre>
 *
 * <p>⚠ 排盘属传统术数文化参照，非客观事实判断，前端须标注免责声明。
 *
 * @author htlb
 */
@RestController
@RequestMapping("/api/htlb/bazi")
public class HtlbBaziController extends BaseController
{
    @Autowired
    private BaziService service;

    /** 八字排盘（GET，参数在 query string） */
    @GetMapping("/paipan")
    public AjaxResult paipan(@RequestParam(required = false) String birth,
            @RequestParam(required = false) String when,
            @RequestParam(required = false) String gender,
            @RequestParam(required = false) String city,
            @RequestParam(required = false) Double lng,
            @RequestParam(required = false) Boolean useTrueSolar,
            @RequestParam(required = false) String lateZi,
            @RequestParam(required = false) Integer luckCount)
    {
        String b = (birth != null && !birth.isEmpty()) ? birth : when;
        return success(service.paipan(b, gender, city, lng, useTrueSolar, lateZi, luckCount));
    }

    /** 八字排盘（POST，参数在 body） */
    @PostMapping("/paipan")
    public AjaxResult paipanPost(@RequestBody(required = false) Map<String, Object> body)
    {
        if (body == null)
        {
            throw new BaziException(400, "请求体为空");
        }
        Object b = body.get("birth");
        if (b == null)
        {
            b = body.get("when");
        }
        return success(service.paipan(
                b == null ? null : b.toString(),
                str(body.get("gender")),
                str(body.get("city")),
                dbl(body.get("lng")),
                bool(body.get("useTrueSolar")),
                str(body.get("lateZi")),
                intVal(body.get("luckCount"))));
    }

    /** 排盘人话摘要（GET）：给 LLM 用的压缩文本 */
    @GetMapping("/summary")
    public AjaxResult summary(@RequestParam(required = false) String birth,
            @RequestParam(required = false) String when,
            @RequestParam(required = false) String gender,
            @RequestParam(required = false) String city,
            @RequestParam(required = false) Double lng)
    {
        String b = (birth != null && !birth.isEmpty()) ? birth : when;
        return success(service.summary(b, gender, city, lng));
    }

    /** 本地排盘服务是否在线 */
    @GetMapping("/status")
    public AjaxResult status()
    {
        return success(service.available() ? "online" : "offline");
    }

    /** 本地排盘服务完整健康载荷（含引擎与协议信息），离线时 data 为 null */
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

    private static Double dbl(Object o)
    {
        if (o == null)
        {
            return null;
        }
        if (o instanceof Number)
        {
            return ((Number) o).doubleValue();
        }
        try
        {
            return Double.valueOf(o.toString());
        }
        catch (NumberFormatException e)
        {
            return null;
        }
    }

    private static Boolean bool(Object o)
    {
        if (o == null)
        {
            return null;
        }
        if (o instanceof Boolean)
        {
            return (Boolean) o;
        }
        return Boolean.valueOf(o.toString());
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

    @ExceptionHandler(BaziException.class)
    public AjaxResult handleBaziException(BaziException e)
    {
        AjaxResult r = AjaxResult.error(e.getMessage());
        r.put(AjaxResult.CODE_TAG, e.getCode());
        return r;
    }
}
