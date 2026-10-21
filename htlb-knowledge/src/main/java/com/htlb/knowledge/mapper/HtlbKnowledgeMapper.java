package com.htlb.knowledge.mapper;

import java.util.List;
import org.apache.ibatis.annotations.Param;
import com.htlb.knowledge.domain.HtlbEntry;
import com.htlb.knowledge.domain.HtlbSection;

/**
 * 知识库 Mapper
 *
 * @author htlb
 */
public interface HtlbKnowledgeMapper
{
    /** 全部节（含条目数） */
    public List<HtlbSection> selectSections();

    /** 按节号查节 */
    public HtlbSection selectSectionByNo(@Param("sectionNo") Integer sectionNo);

    /** 条目列表查询（过滤+排序，分页交给 PageHelper） */
    public List<HtlbEntry> selectEntries(HtlbEntry query);

    /** 按全文检索条目（title/plain/gain/note ngram 索引） */
    public List<HtlbEntry> searchEntries(@Param("q") String q, HtlbEntry query);

    /** 全文检索命中的总条数 */
    public long countSearchEntries(@Param("q") String q, HtlbEntry query);

    /**
     * 单字兜底检索：ngram 索引是 2-gram，单字查询走 MATCH 必然空结果，
     * 改用 LIKE 子串扫描。限 50 条——兜底路径只求「有得看」，不承担精确分页。
     */
    public List<HtlbEntry> searchLikeShort(@Param("kw") String kw, HtlbEntry query);

    /** 按主键取单条 */
    public HtlbEntry selectEntryById(@Param("id") Long id);

    /** 按稳定键取单条 */
    public HtlbEntry selectEntryByKey(@Param("entryKey") String entryKey);

    /** 全库元信息：条目数/节数/各级条数/争议数 */
    public List<java.util.Map<String, Object>> selectStats();
}
