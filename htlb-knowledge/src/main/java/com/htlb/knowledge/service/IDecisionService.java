package com.htlb.knowledge.service;

import java.util.List;
import com.htlb.knowledge.domain.HtlbDecision;
import com.htlb.knowledge.domain.HtlbDecisionRequest;
import com.htlb.knowledge.domain.HtlbDecisionReviewRequest;

/**
 * 决策记录服务。
 *
 * @author htlb
 */
public interface IDecisionService
{
    HtlbDecision create(String anonId, HtlbDecisionRequest request);

    List<HtlbDecision> list(String anonId, int limit);

    HtlbDecision detail(Long id, String anonId);

    HtlbDecision review(Long id, String anonId, HtlbDecisionReviewRequest request);

    void delete(Long id, String anonId);
}
