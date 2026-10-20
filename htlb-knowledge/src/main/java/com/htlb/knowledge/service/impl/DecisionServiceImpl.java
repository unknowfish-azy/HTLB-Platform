package com.htlb.knowledge.service.impl;

import java.util.LinkedHashSet;
import java.util.List;
import java.util.Set;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.util.StringUtils;
import com.htlb.knowledge.domain.HtlbDecision;
import com.htlb.knowledge.domain.HtlbDecisionEvidenceView;
import com.htlb.knowledge.domain.HtlbDecisionOption;
import com.htlb.knowledge.domain.HtlbDecisionRequest;
import com.htlb.knowledge.domain.HtlbDecisionReview;
import com.htlb.knowledge.domain.HtlbDecisionReviewRequest;
import com.htlb.knowledge.mapper.HtlbDecisionMapper;
import com.htlb.knowledge.service.IDecisionService;

/**
 * 决策记录服务实现。
 *
 * 安全边界：前端生成匿名 ID，通过 X-Anon-Id 请求头传递；所有读写都按匿名 ID 隔离。
 * 这不是账号体系，P0 只保证“同浏览器内的记录不可被其他匿名 ID 直接读到”。
 *
 * @author htlb
 */
@Service
public class DecisionServiceImpl implements IDecisionService
{
    @Autowired
    private HtlbDecisionMapper mapper;

    @Override
    @Transactional
    public HtlbDecision create(String anonId, HtlbDecisionRequest request)
    {
        validateAnonId(anonId);
        if (request == null || !StringUtils.hasText(request.getQuestion()))
        {
            throw new IllegalArgumentException("请填写要决定的问题");
        }

        HtlbDecision decision = new HtlbDecision();
        decision.setAnonId(anonId);
        decision.setQuestion(request.getQuestion().trim());
        decision.setContextText(trimToEmpty(request.getContextText()));
        decision.setChosenOption(trimToEmpty(request.getChosenOption()));
        decision.setExpectedCost(request.getExpectedCost());
        decision.setExpectedBenefit(request.getExpectedBenefit());
        decision.setConfidence(clamp(request.getConfidence(), 50));
        decision.setReviewAt(normalizeDate(request.getReviewAt()));
        mapper.insertDecision(decision);

        if (StringUtils.hasText(decision.getChosenOption()))
        {
            HtlbDecisionOption option = new HtlbDecisionOption();
            option.setDecisionId(decision.getId());
            option.setLabel(decision.getChosenOption());
            option.setCostText(decision.getExpectedCost() == null ? "" : decision.getExpectedCost().toPlainString());
            option.setBenefitText(decision.getExpectedBenefit() == null ? "" : decision.getExpectedBenefit().toPlainString());
            option.setSortNo(0);
            mapper.insertOption(option);
        }

        if (request.getEntryKeys() != null && !request.getEntryKeys().isEmpty())
        {
            Set<String> keys = new LinkedHashSet<>();
            for (String key : request.getEntryKeys())
            {
                if (StringUtils.hasText(key))
                {
                    keys.add(key.trim());
                }
            }
            for (String key : keys)
            {
                Long entryId = mapper.selectEntryIdByKey(key);
                if (entryId == null)
                {
                    continue;
                }
                HtlbDecisionEvidenceView evidence = new HtlbDecisionEvidenceView();
                evidence.setDecisionId(decision.getId());
                evidence.setEntryId(entryId);
                evidence.setEntryKey(key);
                evidence.setStance("support");
                evidence.setWeight(0);
                evidence.setNote("");
                mapper.insertEvidence(evidence);
            }
        }

        return detail(decision.getId(), anonId);
    }

    @Override
    public List<HtlbDecision> list(String anonId, int limit)
    {
        validateAnonId(anonId);
        return mapper.selectDecisions(anonId, Math.max(1, Math.min(limit, 100)));
    }

    @Override
    public HtlbDecision detail(Long id, String anonId)
    {
        validateAnonId(anonId);
        HtlbDecision decision = mapper.selectDecision(id);
        if (decision == null || !anonId.equals(decision.getAnonId()))
        {
            throw new IllegalArgumentException("决策不存在，或不属于当前匿名标识");
        }
        decision.setOptions(mapper.selectOptions(id));
        decision.setEvidence(mapper.selectEvidence(id));
        decision.setReview(mapper.selectReview(id));
        return decision;
    }

    @Override
    @Transactional
    public HtlbDecision review(Long id, String anonId, HtlbDecisionReviewRequest request)
    {
        HtlbDecision decision = detail(id, anonId);
        if (decision.getReview() != null)
        {
            mapper.deleteReview(id);
        }
        HtlbDecisionReview review = new HtlbDecisionReview();
        review.setDecisionId(id);
        review.setActualCost(request == null ? null : request.getActualCost());
        review.setActualBenefit(request == null ? null : request.getActualBenefit());
        review.setOutcome(request == null ? "" : trimToEmpty(request.getOutcome()));
        review.setSatisfaction(clamp(request == null ? null : request.getSatisfaction(), 50));
        review.setNote(request == null ? "" : trimToEmpty(request.getNote()));
        mapper.insertReview(review);
        mapper.updateDecisionReviewed(id);
        return detail(id, anonId);
    }

    @Override
    @Transactional
    public void delete(Long id, String anonId)
    {
        detail(id, anonId);
        mapper.deleteOptions(id);
        mapper.deleteEvidence(id);
        mapper.deleteReview(id);
        mapper.deleteDecision(id);
    }

    private void validateAnonId(String anonId)
    {
        if (!StringUtils.hasText(anonId) || anonId.length() < 8 || anonId.length() > 64
                || !anonId.matches("[A-Za-z0-9_-]+"))
        {
            throw new IllegalArgumentException("缺少有效的匿名标识 X-Anon-Id（8-64 位字母/数字/-/_）");
        }
    }

    private static String trimToEmpty(String value)
    {
        return value == null ? "" : value.trim();
    }

    private static String normalizeDate(String value)
    {
        if (!StringUtils.hasText(value))
        {
            return null;
        }
        String v = value.trim();
        return v.matches("\\d{4}-\\d{2}-\\d{2}") ? v : null;
    }

    private static int clamp(Integer value, int fallback)
    {
        if (value == null)
        {
            return fallback;
        }
        return Math.max(0, Math.min(value, 100));
    }
}
