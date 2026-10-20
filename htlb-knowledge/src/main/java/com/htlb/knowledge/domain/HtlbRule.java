package com.htlb.knowledge.domain;

import java.io.Serializable;
import java.util.List;

/**
 * 算账规则（rules-as-code 的规则头）。
 *
 * @author htlb
 */
public class HtlbRule implements Serializable
{
    private static final long serialVersionUID = 1L;

    private Long id;
    private String ruleKey;
    private String name;
    private String jurisdiction;
    private String effectiveFrom;
    private String effectiveTo;
    private String formula;
    private String sourceTitle;
    private String sourceUrl;
    private String disclaimer;
    private String version;
    private String status;

    /** 非表字段：规则参数 */
    private List<HtlbRuleParam> params;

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

    public String getName()
    {
        return name;
    }

    public void setName(String name)
    {
        this.name = name;
    }

    public String getJurisdiction()
    {
        return jurisdiction;
    }

    public void setJurisdiction(String jurisdiction)
    {
        this.jurisdiction = jurisdiction;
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

    public String getFormula()
    {
        return formula;
    }

    public void setFormula(String formula)
    {
        this.formula = formula;
    }

    public String getSourceTitle()
    {
        return sourceTitle;
    }

    public void setSourceTitle(String sourceTitle)
    {
        this.sourceTitle = sourceTitle;
    }

    public String getSourceUrl()
    {
        return sourceUrl;
    }

    public void setSourceUrl(String sourceUrl)
    {
        this.sourceUrl = sourceUrl;
    }

    public String getDisclaimer()
    {
        return disclaimer;
    }

    public void setDisclaimer(String disclaimer)
    {
        this.disclaimer = disclaimer;
    }

    public String getVersion()
    {
        return version;
    }

    public void setVersion(String version)
    {
        this.version = version;
    }

    public String getStatus()
    {
        return status;
    }

    public void setStatus(String status)
    {
        this.status = status;
    }

    public List<HtlbRuleParam> getParams()
    {
        return params;
    }

    public void setParams(List<HtlbRuleParam> params)
    {
        this.params = params;
    }
}
