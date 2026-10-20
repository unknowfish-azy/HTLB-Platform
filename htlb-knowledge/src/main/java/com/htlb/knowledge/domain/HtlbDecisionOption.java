package com.htlb.knowledge.domain;

import java.io.Serializable;

/**
 * 决策选项。
 *
 * @author htlb
 */
public class HtlbDecisionOption implements Serializable
{
    private static final long serialVersionUID = 1L;

    private Long id;
    private Long decisionId;
    private String label;
    private String costText;
    private String benefitText;
    private Integer sortNo;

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

    public String getLabel()
    {
        return label;
    }

    public void setLabel(String label)
    {
        this.label = label;
    }

    public String getCostText()
    {
        return costText;
    }

    public void setCostText(String costText)
    {
        this.costText = costText;
    }

    public String getBenefitText()
    {
        return benefitText;
    }

    public void setBenefitText(String benefitText)
    {
        this.benefitText = benefitText;
    }

    public Integer getSortNo()
    {
        return sortNo;
    }

    public void setSortNo(Integer sortNo)
    {
        this.sortNo = sortNo;
    }
}
