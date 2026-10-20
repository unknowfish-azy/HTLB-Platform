package com.htlb.knowledge.service.impl;

import java.util.List;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.stereotype.Service;
import com.htlb.knowledge.domain.HtlbChangeEventView;
import com.htlb.knowledge.domain.HtlbEntrySourceView;
import com.htlb.knowledge.domain.HtlbSource;
import com.htlb.knowledge.mapper.HtlbEvidenceMapper;
import com.htlb.knowledge.service.IEvidenceService;

/**
 * 证据来源服务实现。
 *
 * @author htlb
 */
@Service
public class EvidenceServiceImpl implements IEvidenceService
{
    @Autowired
    private HtlbEvidenceMapper mapper;

    @Override
    public List<HtlbEntrySourceView> listEntrySources(String entryKey)
    {
        return mapper.selectEntrySources(entryKey);
    }

    @Override
    public List<HtlbSource> listSources(String status, Integer radarEnabled, int limit)
    {
        return mapper.selectSources(status, radarEnabled, Math.max(1, Math.min(limit, 2000)));
    }

    @Override
    public List<HtlbChangeEventView> listChanges(String status, int limit)
    {
        return mapper.selectChangeEvents(status, Math.max(1, Math.min(limit, 200)));
    }

    @Override
    public void reviewChange(Long id, String status, String note, String reviewedBy)
    {
        if (!"confirmed".equals(status) && !"dismissed".equals(status))
        {
            throw new IllegalArgumentException("复核状态只能是 confirmed 或 dismissed");
        }
        mapper.updateChangeStatus(id, status, note == null ? "" : note,
                reviewedBy == null ? "local" : reviewedBy);
    }
}
