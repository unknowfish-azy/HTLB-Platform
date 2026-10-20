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
        return mapper.searchEntries(q, filter);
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
