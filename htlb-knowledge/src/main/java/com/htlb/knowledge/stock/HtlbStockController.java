package com.htlb.knowledge.stock;

import java.util.Map;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.web.bind.annotation.DeleteMapping;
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
 * 股票分析 API（行情爬取 / 确定性指标 / 新闻舆情 / LLM 诊股 / 本地爬库）。
 *
 * <p>本控制器只是薄代理：所有爬取与计算在本地 Python 服务 {@code stock_server}
 * 完成（仅标准库，数据源为腾讯/东财免费公开接口）。
 *
 * <p>典型用法：
 * <pre>
 * GET    /api/htlb/stock/quote?codes=sh600519,sz000001
 * GET    /api/htlb/stock/indicators?code=sh600519&amp;days=120
 * POST   /api/htlb/stock/analyze  {"code":"sh600519","days":120}
 * GET    /api/htlb/stock/store
 * DELETE /api/htlb/stock/store?code=sh600519
 * </pre>
 *
 * <p>声明：所有输出仅作研究与参考，不构成投资建议。
 *
 * @author htlb
 */
@RestController
@RequestMapping("/api/htlb/stock")
public class HtlbStockController extends BaseController
{
    @Autowired
    private StockService service;

    /** 实时行情（多只，逗号分隔）。 */
    @GetMapping("/quote")
    public AjaxResult quote(@RequestParam String codes)
    {
        return success(service.quote(codes));
    }

    /** 日 K 线（前复权）。 */
    @GetMapping("/kline")
    public AjaxResult kline(@RequestParam String code,
            @RequestParam(required = false) Integer days)
    {
        return success(service.kline(code, days));
    }

    /** 确定性技术指标（MA/MACD/RSI/KDJ/BOLL + 信号），不调大模型。 */
    @GetMapping("/indicators")
    public AjaxResult indicators(@RequestParam String code,
            @RequestParam(required = false) Integer days)
    {
        return success(service.indicators(code, days));
    }

    /** 个股新闻 + 确定性情绪粗筛。 */
    @GetMapping("/news")
    public AjaxResult news(@RequestParam String code,
            @RequestParam(required = false) Integer size)
    {
        return success(service.news(code, size));
    }

    /** LLM 多角色诊股（技术面→资金情绪→多头→空头→风控）。 */
    @PostMapping("/analyze")
    public AjaxResult analyze(@RequestBody(required = false) Map<String, Object> body)
    {
        return success(service.analyze(body));
    }

    /** 爬取日 K 并增量落库。 */
    @PostMapping("/crawl")
    public AjaxResult crawl(@RequestBody(required = false) Map<String, Object> body)
    {
        return success(service.crawl(body));
    }

    /** 爬库清单。 */
    @GetMapping("/store")
    public AjaxResult store()
    {
        return success(service.store());
    }

    /** 删除某只股票的本地爬库数据。 */
    @DeleteMapping("/store")
    public AjaxResult deleteStore(@RequestParam String code)
    {
        service.deleteStore(code);
        return success();
    }

    /** 本地股票服务状态（Ollama / 爬库目录 / 浏览器 MCP）。 */
    @GetMapping("/status")
    public AjaxResult status()
    {
        return success(service.status());
    }

    /** 浏览器 MCP 连通性自检（临时拉起无头浏览器，耗时数秒）。 */
    @GetMapping("/browser/probe")
    public AjaxResult browserProbe()
    {
        return success(service.browserProbe());
    }

    // ---------------------------------------------------------------- AI 选股 Agent

    /** 选股 Agent 状态：是否运行中、当前进度、上次结果、下次调度时间。 */
    @GetMapping("/agent/status")
    public AjaxResult agentStatus()
    {
        return success(service.agentStatus());
    }

    /** 选股 Agent 最新一轮推荐（量化初筛 + LLM 精选，只读不抓取）。 */
    @GetMapping("/agent/latest")
    public AjaxResult agentLatest()
    {
        return success(service.agentLatest());
    }

    /** 选股 Agent 历史运行清单。 */
    @GetMapping("/agent/history")
    public AjaxResult agentHistory(@RequestParam(required = false) Integer limit)
    {
        return success(service.agentHistory(limit));
    }

    /** 选股 Agent 自学习看板：决策数/回填覆盖/滚动胜率/反思权重/最近反思。 */
    @GetMapping("/agent/learning")
    public AjaxResult agentLearning()
    {
        return success(service.agentLearning());
    }

    /** 手动触发一轮选股 Agent（后台线程运行，接口立即返回）。 */
    @PostMapping("/agent/run")
    public AjaxResult agentRun()
    {
        return success(service.agentRun());
    }

    /** 本地服务是否在线。 */
    @GetMapping("/ping")
    public AjaxResult ping()
    {
        return success(service.available() ? "online" : "offline");
    }

    @ExceptionHandler(StockException.class)
    public AjaxResult handleStockException(StockException e)
    {
        AjaxResult r = AjaxResult.error(e.getMessage());
        r.put(AjaxResult.CODE_TAG, e.getCode());
        return r;
    }
}
