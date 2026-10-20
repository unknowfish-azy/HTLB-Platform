package com.htlb.knowledge.domain;

import java.io.Serializable;
import java.math.BigDecimal;
import java.util.List;

/**
 * 创建决策记录的请求体。
 *
 * @author htlb
 */
public class HtlbDecisionRequest implements Serializable
{
    private static final long serialVersionUID = 1L;

    private String question;
    private String contextText;
    private String chosenOption;
    private BigDecimal expectedCost;
    private BigDecimal expectedBenefit;
    private Integer confidence;
    private String reviewAt;
    private List<String> entryKeys;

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

    public List<String> getEntryKeys()
    {
        return entryKeys;
    }

    public void setEntryKeys(List<String> entryKeys)
    {
        this.entryKeys = entryKeys;
    }
}
