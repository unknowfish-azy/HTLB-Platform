package com.htlb.knowledge.mapper;

import java.util.List;
import org.apache.ibatis.annotations.Param;
import com.htlb.knowledge.domain.HtlbDecision;
import com.htlb.knowledge.domain.HtlbDecisionEvidenceView;
import com.htlb.knowledge.domain.HtlbDecisionOption;
import com.htlb.knowledge.domain.HtlbDecisionReview;

/**
 * 决策记录 Mapper。
 *
 * @author htlb
 */
public interface HtlbDecisionMapper
{
    int insertDecision(HtlbDecision decision);

    int insertOption(HtlbDecisionOption option);

    int insertEvidence(HtlbDecisionEvidenceView evidence);

    int insertReview(HtlbDecisionReview review);

    HtlbDecision selectDecision(@Param("id") Long id);

    List<HtlbDecision> selectDecisions(@Param("anonId") String anonId, @Param("limit") int limit);

    List<HtlbDecisionOption> selectOptions(@Param("decisionId") Long decisionId);

    List<HtlbDecisionEvidenceView> selectEvidence(@Param("decisionId") Long decisionId);

    HtlbDecisionReview selectReview(@Param("decisionId") Long decisionId);

    Long selectEntryIdByKey(@Param("entryKey") String entryKey);

    int updateDecisionReviewed(@Param("id") Long id);

    int deleteOptions(@Param("decisionId") Long decisionId);

    int deleteEvidence(@Param("decisionId") Long decisionId);

    int deleteReview(@Param("decisionId") Long decisionId);

    int deleteDecision(@Param("id") Long id);
}
