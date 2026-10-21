package com.htlb.knowledge.mapper;

import java.util.List;
import org.apache.ibatis.annotations.Param;
import com.htlb.knowledge.domain.HtlbChangeEventView;
import com.htlb.knowledge.domain.HtlbEntrySourceView;
import com.htlb.knowledge.domain.HtlbSource;
import com.htlb.knowledge.domain.HtlbSourceSnapshot;

/**
 * 证据来源 / 快照 / 变更事件 Mapper。
 *
 * @author htlb
 */
public interface HtlbEvidenceMapper
{
    List<HtlbEntrySourceView> selectEntrySources(@Param("entryKey") String entryKey);

    List<HtlbSource> selectSources(@Param("status") String status,
            @Param("radarEnabled") Integer radarEnabled,
            @Param("limit") int limit);

    HtlbSource selectSourceById(@Param("id") Long id);

    List<HtlbSource> selectDueSources(@Param("limit") int limit);

    HtlbSourceSnapshot selectLatestSnapshot(@Param("sourceId") Long sourceId);

    HtlbSourceSnapshot selectSnapshotById(@Param("id") Long id);

    int insertSnapshot(HtlbSourceSnapshot snapshot);

    int updateSourceAfterCheck(@Param("id") Long id,
            @Param("httpStatus") Integer httpStatus,
            @Param("hash") String hash,
            @Param("status") String status);

    List<HtlbEntrySourceView> selectEntrySourcesBySource(@Param("sourceId") Long sourceId);

    int updateEntrySourceVerify(@Param("id") Long id,
            @Param("status") String status,
            @Param("snapshotId") Long snapshotId);

    List<String> selectEntryKeysBySource(@Param("sourceId") Long sourceId);

    int insertChangeEvent(HtlbChangeEventView event);

    List<HtlbChangeEventView> selectChangeEvents(@Param("status") String status,
            @Param("limit") int limit);

    HtlbChangeEventView selectChangeEventById(@Param("id") Long id);

    int updateChangeStatus(@Param("id") Long id,
            @Param("status") String status,
            @Param("note") String note,
            @Param("reviewedBy") String reviewedBy);

    HtlbSource selectSourceByUrlHash(@Param("urlHash") String urlHash);

    List<java.util.Map<String, Object>> countVerifyBySource(@Param("sourceId") Long sourceId);

    List<java.util.Map<String, Object>> countStatusByDomain(@Param("domain") String domain);

    List<java.util.Map<String, Object>> countVerifyByDomain(@Param("domain") String domain);
}
