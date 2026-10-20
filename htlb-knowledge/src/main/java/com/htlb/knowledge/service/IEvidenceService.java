package com.htlb.knowledge.service;

import java.util.List;
import com.htlb.knowledge.domain.HtlbChangeEventView;
import com.htlb.knowledge.domain.HtlbEntrySourceView;
import com.htlb.knowledge.domain.HtlbSource;

/**
 * 证据来源服务。
 *
 * @author htlb
 */
public interface IEvidenceService
{
    List<HtlbEntrySourceView> listEntrySources(String entryKey);

    List<HtlbSource> listSources(String status, Integer radarEnabled, int limit);

    List<HtlbChangeEventView> listChanges(String status, int limit);

    void reviewChange(Long id, String status, String note, String reviewedBy);
}
