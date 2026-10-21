package com.htlb.knowledge.service;

import java.util.List;
import java.util.Map;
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

    /**
     * 按 URL 查询来源/引文核验状态：精确命中返回来源卡 + 各核验状态数量；
     * 未注册则退化为同域（host）汇总，供前端阵盘外环点亮。
     */
    Map<String, Object> describeSourceVerify(String url);
}
