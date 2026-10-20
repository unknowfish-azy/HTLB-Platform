package com.htlb.knowledge.domain;

import java.io.Serializable;
import java.math.BigDecimal;
import java.util.List;

/**
 * 决策记录（Decision Trace MVP）。
 *
 * @author htlb
 */
public class HtlbDecision implements Serializable
{
    private static final long serialVersionUID = 1L;

    private Long id;
    private String anonId;
    private String question;
    private String contextText;
    private String chosenOption;
    private BigDecimal expectedCost;
    private BigDecimal expectedBenefit;
    private Integer confidence;
    private String reviewAt;
    private String status;
    private String createdAt;
    private String updatedAt;

    /** 非表字段：详情聚合 */
    private List<HtlbDecisionOption> options;
    private List<HtlbDecisionEvidenceView> evidence;
    private HtlbDecisionReview review;

    public Long getId()
    {
        return id;
    }

    public void setId(Long id)
    {
        this.id = id;
    }

    public String getAnonId()
    {
        return anonId;
    }

    public void setAnonId(String anonId)
    {
        this.anonId = anonId;
    }

    public String getQuestion()
    {
        return question;
    }

    public void setQuestion(String question)
    {
        this.question = question;
    }

    public String getContextText()
    {
        return contextText;
    }

    public void setContextText(String contextText)
    {
        this.contextText = contextText;
    }

    public String getChosenOption()
    {
        return chosenOption;
    }

    public void setChosenOption(String chosenOption)
    {
        this.chosenOption = chosenOption;
    }

    public BigDecimal getExpectedCost()
    {
        return expectedCost;
    }

    public void setExpectedCost(BigDecimal expectedCost)
    {
        this.expectedCost = expectedCost;
    }

    public BigDecimal getExpectedBenefit()
    {
        return expectedBenefit;
    }

    public void setExpectedBenefit(BigDecimal expectedBenefit)
    {
        this.expectedBenefit = expectedBenefit;
    }

    public Integer getConfidence()
    {
        return confidence;
    }

    public void setConfidence(Integer confidence)
    {
        this.confidence = confidence;
    }

    public String getReviewAt()
    {
        return reviewAt;
    }

    public void setReviewAt(String reviewAt)
    {
        this.reviewAt = reviewAt;
    }

    public String getStatus()
    {
        return status;
    }

    public void setStatus(String status)
    {
        this.status = status;
    }

    public String getCreatedAt()
    {
        return createdAt;
    }

    public void setCreatedAt(String createdAt)
    {
        this.createdAt = createdAt;
    }

    public String getUpdatedAt()
    {
        return updatedAt;
    }

    public void setUpdatedAt(String updatedAt)
    {
        this.updatedAt = updatedAt;
    }

    public List<HtlbDecisionOption> getOptions()
    {
        return options;
    }

    public void setOptions(List<HtlbDecisionOption> options)
    {
        this.options = options;
    }

    public List<HtlbDecisionEvidenceView> getEvidence()
    {
        return evidence;
    }

    public void setEvidence(List<HtlbDecisionEvidenceView> evidence)
    {
        this.evidence = evidence;
    }

    public HtlbDecisionReview getReview()
    {
        return review;
    }

    public void setReview(HtlbDecisionReview review)
    {
        this.review = review;
    }
}
