package com.htlb.knowledge.domain;

import java.io.Serializable;
import java.math.BigDecimal;

/**
 * 决策复盘请求体。
 *
 * @author htlb
 */
public class HtlbDecisionReviewRequest implements Serializable
{
    private static final long serialVersionUID = 1L;

    private BigDecimal actualCost;
    private BigDecimal actualBenefit;
    private String outcome;
    private Integer satisfaction;
    private String note;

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
}
