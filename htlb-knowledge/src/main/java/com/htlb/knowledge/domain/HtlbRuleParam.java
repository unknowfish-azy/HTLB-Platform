package com.htlb.knowledge.domain;

import java.io.Serializable;

/**
 * 算账参数（带生效区间）。
 *
 * @author htlb
 */
public class HtlbRuleParam implements Serializable
{
    private static final long serialVersionUID = 1L;

    private Long id;
    private String ruleKey;
    private String paramKey;
    private String paramValue;
    private String unit;
    private String effectiveFrom;
    private String effectiveTo;
    private String sourceUrl;
    private String note;

    public Long getId()
    {
        return id;
    }

    public void setId(Long id)
    {
        this.id = id;
    }

    public String getRuleKey()
    {
        return ruleKey;
    }

    public void setRuleKey(String ruleKey)
    {
        this.ruleKey = ruleKey;
    }

    public String getParamKey()
    {
        return paramKey;
    }

    public void setParamKey(String paramKey)
    {
        this.paramKey = paramKey;
    }

    public String getParamValue()
    {
        return paramValue;
    }

    public void setParamValue(String paramValue)
    {
        this.paramValue = paramValue;
    }

    public String getUnit()
    {
        return unit;
    }

    public void setUnit(String unit)
    {
        this.unit = unit;
    }

    public String getEffectiveFrom()
    {
        return effectiveFrom;
    }

    public void setEffectiveFrom(String effectiveFrom)
    {
        this.effectiveFrom = effectiveFrom;
    }

    public String getEffectiveTo()
    {
        return effectiveTo;
    }

    public void setEffectiveTo(String effectiveTo)
    {
        this.effectiveTo = effectiveTo;
    }

    public String getSourceUrl()
    {
        return sourceUrl;
    }

    public void setSourceUrl(String sourceUrl)
    {
        this.sourceUrl = sourceUrl;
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
