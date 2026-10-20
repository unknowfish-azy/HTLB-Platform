package com.htlb.knowledge.service;

import java.util.List;
import java.util.Map;
import com.htlb.knowledge.domain.HtlbEntry;
import com.htlb.knowledge.domain.HtlbSection;

/**
 * 知识库 Service 接口
 *
 * @author htlb
 */
public interface IHtlbKnowledgeService
{
    /** 全部节 */
    public List<HtlbSection> listSections();

    /** 按节号取节 */
    public HtlbSection getSection(Integer sectionNo);

    /** 条目列表（结构化过滤） */
    public List<HtlbEntry> listEntries(HtlbEntry query);

    /** 全文检索（ngram 全文索引 + 标签硬过滤） */
    public List<HtlbEntry> search(String q, HtlbEntry filter);

    /** 单条详情 */
    public HtlbEntry getById(Long id);

    /** 单条详情 */
    public HtlbEntry getByKey(String entryKey);

    /** 全库统计：节/条/证据等级/争议 */
    public Map<String, Object> stats();
}
