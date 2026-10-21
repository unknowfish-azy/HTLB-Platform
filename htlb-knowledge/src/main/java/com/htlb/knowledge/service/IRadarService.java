package com.htlb.knowledge.service;

import java.util.Map;

/**
 * 时效雷达：抓取来源、生成快照、检测变更、回写引文核验状态。
 *
 * @author htlb
 */
public interface IRadarService
{
    Map<String, Object> checkDueSources(int limit);

    Map<String, Object> checkSource(Long sourceId);

    /** 变更事件的新旧快照逐字差异（只读，不触发抓取） */
    Map<String, Object> snapshotDiff(Long changeId);
}
