package com.htlb.knowledge.service.impl;

import java.util.HashMap;
import java.util.List;
import java.util.Map;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.stereotype.Service;
import com.htlb.common.utils.StringUtils;
import com.htlb.knowledge.domain.HtlbEntry;
import com.htlb.knowledge.domain.HtlbSection;
import com.htlb.knowledge.mapper.HtlbKnowledgeMapper;
import com.htlb.knowledge.service.IHtlbKnowledgeService;
import com.htlb.knowledge.util.CjkTokenizer;

/**
 * 知识库 Service 实现
 *
 * 排序铁律来自上游 skill 协议：四口径（死亡率/时间/钱/自由）分列，不混排；
 * 检索结果按 相关度 → 证据等级(A/B/C) → 节号/条号 排。
 *
 * @author htlb
 */
@Service
public class HtlbKnowledgeServiceImpl implements IHtlbKnowledgeService
{
    @Autowired
    private HtlbKnowledgeMapper mapper;

    @Override
    public List<HtlbSection> listSections()
    {
        return mapper.selectSections();
    }

    @Override
    public HtlbSection getSection(Integer sectionNo)
    {
        return mapper.selectSectionByNo(sectionNo);
    }

    @Override
    public List<HtlbEntry> listEntries(HtlbEntry query)
    {
        return mapper.selectEntries(query);
    }

    @Override
    public List<HtlbEntry> search(String q, HtlbEntry filter)
    {
        if (StringUtils.isEmpty(q))
        {
            return mapper.selectEntries(filter);
        }
        // 查询端必须切成与索引端（MySQL ngram / SQLite FTS5 bigram）同构的词条：
        // 直接把用户整句丢给 MATCH ... AGAINST，MySQL 会把它当成一个词条，
        // 中文整句因此永远零命中（人工语义评测 raw 口径 Recall@5 仅 0.0833）。
        String match = CjkTokenizer.toMatchQuery(q);
        List<HtlbEntry> hits = mapper.searchEntries(match, filter);
        // 单字兜底：索引是 2-gram，库里根本没有单字 token，「钱」「癌」这类
        // 单字查询走 MATCH 必然空结果（实测 total=0）。回退到 LIKE 子串扫描，
        // 保证用户搜一个字也能看到东西，而不是一片空白。
        // 只在 MATCH 确实没命中时才触发，多字查询不受影响。
        if (hits.isEmpty() && match.length() == 1)
        {
            return mapper.searchLikeShort(match, filter);
        }
        return hits;
    }

    @Override
    public HtlbEntry getById(Long id)
    {
        return mapper.selectEntryById(id);
    }

    @Override
    public HtlbEntry getByKey(String entryKey)
    {
        return mapper.selectEntryByKey(entryKey);
    }

    @Override
    public Map<String, Object> stats()
    {
        List<Map<String, Object>> gradeCounts = mapper.selectStats();
        long total = 0;
        Map<String, Long> grades = new HashMap<>();
        for (Map<String, Object> row : gradeCounts)
        {
            Object grade = row.get("grade");
            Object cnt = row.get("cnt");
            long n = cnt == null ? 0L : ((Number) cnt).longValue();
            grades.put(grade == null ? "?" : String.valueOf(grade), n);
            total += n;
        }
        List<HtlbSection> sections = mapper.selectSections();
        long dispute = mapper.selectEntries(newDisputeQuery(true)).size();
        Map<String, Object> m = new HashMap<>();
        m.put("sections", sections.size());
        m.put("entries", total);
        m.put("grades", grades);
        m.put("dispute", dispute);
        HtlbSection first = sections.isEmpty() ? null : sections.get(0);
        m.put("commitHash", first == null ? null : first.getCommitHash());
        m.put("syncedAt", first == null ? null : first.getSyncedAt());
        return m;
    }

    private HtlbEntry newDisputeQuery(boolean dispute)
    {
        HtlbEntry q = new HtlbEntry();
        q.setIsDispute(dispute ? 1 : 0);
        return q;
    }
}
