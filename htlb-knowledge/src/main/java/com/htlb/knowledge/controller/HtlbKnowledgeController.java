package com.htlb.knowledge.controller;

import java.util.ArrayList;
import java.util.List;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import com.htlb.common.annotation.Anonymous;
import com.htlb.common.core.controller.BaseController;
import com.htlb.common.core.domain.AjaxResult;
import com.htlb.common.core.page.TableDataInfo;
import com.htlb.knowledge.domain.HtlbEntry;
import com.htlb.knowledge.service.IHtlbKnowledgeService;

/**
 * 知识库只读 API（匿名可访问，供 htlb-ui 前端与后续 Agent 工具调用）
 *
 * 接口约定（对应《高性价比人生指南》上游协议）：
 * - 数据只来自 book/*.md 的快照，回答不可引用书外数字；
 * - 四口径（scope: 死亡率/时间/金钱/自由）分列展示，前端不得混排；
 * - 每条结果带 grade（A/B/C）与 entryKey（section.no + entry.no），可指回原文。
 *
 * @author htlb
 */
@Anonymous
@RestController
@RequestMapping("/api/htlb")
public class HtlbKnowledgeController extends BaseController
{
    @Autowired
    private IHtlbKnowledgeService service;

    /** 全部节（含导语和条目数） */
    @GetMapping("/sections")
    public AjaxResult sections()
    {
        return success(service.listSections());
    }

    /** 单节详情 */
    @GetMapping("/sections/{sectionNo}")
    public AjaxResult section(@PathVariable Integer sectionNo)
    {
        return success(service.getSection(sectionNo));
    }

    /** 条目列表：?sectionNo=&grade=A&costMoney=0&costTime=少&costWill=否&ratio=大&scope=死亡率&audience=老人&isDispute=1&pageNum=1&pageSize=20 */
    @GetMapping("/entries")
    public TableDataInfo entries(HtlbEntry query)
    {
        startPage();
        List<HtlbEntry> list = service.listEntries(query);
        return getDataTable(list);
    }

    /** 全文检索：?q=安全带&grade=&scope=&audience=&pageNum=&pageSize= */
    @GetMapping("/search")
    public TableDataInfo search(@RequestParam(required = false) String q, HtlbEntry filter)
    {
        startPage();
        List<HtlbEntry> list = service.search(q, filter);
        return getDataTable(list);
    }

    /** 条目详情（全字段：gain/sources/note 等） */
    @GetMapping("/entries/{id}")
    public AjaxResult entry(@PathVariable Long id)
    {
        return success(service.getById(id));
    }

    /** 按稳定键取详情：s07e01 */
    @GetMapping("/entries/key/{entryKey}")
    public AjaxResult entryByKey(@PathVariable String entryKey)
    {
        return success(service.getByKey(entryKey));
    }

    /** 全库统计 */
    @GetMapping("/stats")
    public AjaxResult stats()
    {
        return success(service.stats());
    }
}
