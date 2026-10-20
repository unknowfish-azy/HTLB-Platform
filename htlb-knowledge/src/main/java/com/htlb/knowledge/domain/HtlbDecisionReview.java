package com.htlb.knowledge.domain;

import java.io.Serializable;
import java.math.BigDecimal;

/**
 * 决策复盘。
 *
 * @author htlb
 */
public class HtlbDecisionReview implements Serializable
{
    private static final long serialVersionUID = 1L;

    private Long id;
    private Long decisionId;
    private BigDecimal actualCost;
    private BigDecimal actualBenefit;
    private String outcome;
    private Integer satisfaction;
    private String note;
    private String reviewedAt;

    public Long getId()
    {
        return id;
    }

    public void setId(Long id)
    {
        this.id = id;
    }

    public Long getDecisionId()
    {
        return decisionId;
    }

    public void setDecisionId(Long decisionId)
    {
        this.decisionId = decisionId;
    }

    public BigDecimal getActualCost()
    {
        return actualCost;
    }

    public void setActualCost(BigDecimal actualCost)
    {
        this.actualCost = actualCost;
    }

    public BigDecimal getActualBenefit()
    {
        return actualBenefit;
    }

    public void setActualBenefit(BigDecimal actualBenefit)
    {
        this.actualBenefit = actualBenefit;
    }

    public String getOutcome()
    {
        return outcome;
    }

    public void setOutcome(String outcome)
    {
        this.outcome = outcome;
    }

    public Integer getSatisfaction()
    {
        return satisfaction;
    }

    public void setSatisfaction(Integer satisfaction)
    {
        this.satisfaction = satisfaction;
    }

    public String getNote()
    {
        return note;
    }

    public void setNote(String note)
    {
        this.note = note;
    }

    public String getReviewedAt()
    {
        return reviewedAt;
    }

    public void setReviewedAt(String reviewedAt)
    {
        this.reviewedAt = reviewedAt;
    }
}
