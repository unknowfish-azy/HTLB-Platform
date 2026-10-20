package com.htlb.knowledge.domain;

import java.io.Serializable;

/**
 * 条目：《高性价比人生指南》里的一条建议。
 * 字段与上游 book/*.md 的六栏一一对应，成本标签来自条目头部的 HTML 注释。
 *
 * @author htlb
 */
public class HtlbEntry implements Serializable
{
    private static final long serialVersionUID = 1L;

    /** 自增主键 */
    private Long id;

    /** 节号 */
    private Integer sectionNo;

    /** 节名 */
    private String sectionTitle;

    /** 条号（节内从 1 开始） */
    private Integer entryNo;

    /** 稳定键：s{sectionNo:02d}e{entryNo} */
    private String entryKey;

    /** 条目标题 */
    private String title;

    /** 成本标签原文，如 钱=少 时间=少 毅力=否 收益=大 口径=死亡率 */
    private String costLabel;

    /** 成本·钱 0/少/多 */
    private String costMoney;

    /** 成本·时间 少/多 */
    private String costTime;

    /** 成本·毅力 否/少/多 */
    private String costWill;

    /** 收益量级 大/中/小 */
    private String ratio;

    /** 口径：死亡率/时间/金钱/自由（四口径不可比） */
    private String scope;

    /** 适用人群（上游「人群=」标签，可能为空） */
    private String audience;

    /** 成本栏全文 */
    private String costText;

    /** 说人话栏全文 */
    private String plain;

    /** 收益栏全文 */
    private String gain;

    /** 证据等级 A/B/C */
    private String grade;

    /** 来源栏全文（文献+链接） */
    private String sources;

    /** 备注栏全文（适用人群/争议/例外） */
    private String note;

    /** 1=备注以「争议」开头（官方争议标注约定） */
    private Integer isDispute;

    /** 其他未映射字段，JSON */
    private String extraFields;

    /** 数据来自上游哪个 commit */
    private String commitHash;

    /** 同步时间 */
    private String syncedAt;

    public Long getId()
    {
        return id;
    }

    public void setId(Long id)
    {
        this.id = id;
    }

    public Integer getSectionNo()
    {
        return sectionNo;
    }

    public void setSectionNo(Integer sectionNo)
    {
        this.sectionNo = sectionNo;
    }

    public String getSectionTitle()
    {
        return sectionTitle;
    }

    public void setSectionTitle(String sectionTitle)
    {
        this.sectionTitle = sectionTitle;
    }

    public Integer getEntryNo()
    {
        return entryNo;
    }

    public void setEntryNo(Integer entryNo)
    {
        this.entryNo = entryNo;
    }

    public String getEntryKey()
    {
        return entryKey;
    }

    public void setEntryKey(String entryKey)
    {
        this.entryKey = entryKey;
    }

    public String getTitle()
    {
        return title;
    }

    public void setTitle(String title)
    {
        this.title = title;
    }

    public String getCostLabel()
    {
        return costLabel;
    }

    public void setCostLabel(String costLabel)
    {
        this.costLabel = costLabel;
    }

    public String getCostMoney()
    {
        return costMoney;
    }

    public void setCostMoney(String costMoney)
    {
        this.costMoney = costMoney;
    }

    public String getCostTime()
    {
        return costTime;
    }

    public void setCostTime(String costTime)
    {
        this.costTime = costTime;
    }

    public String getCostWill()
    {
        return costWill;
    }

    public void setCostWill(String costWill)
    {
        this.costWill = costWill;
    }

    public String getRatio()
    {
        return ratio;
    }

    public void setRatio(String ratio)
    {
        this.ratio = ratio;
    }

    public String getScope()
    {
        return scope;
    }

    public void setScope(String scope)
    {
        this.scope = scope;
    }

    public String getAudience()
    {
        return audience;
    }

    public void setAudience(String audience)
    {
        this.audience = audience;
    }

    public String getCostText()
    {
        return costText;
    }

    public void setCostText(String costText)
    {
        this.costText = costText;
    }

    public String getPlain()
    {
        return plain;
    }

    public void setPlain(String plain)
    {
        this.plain = plain;
    }

    public String getGain()
    {
        return gain;
    }

    public void setGain(String gain)
    {
        this.gain = gain;
    }

    public String getGrade()
    {
        return grade;
    }

    public void setGrade(String grade)
    {
        this.grade = grade;
    }

    public String getSources()
    {
        return sources;
    }

    public void setSources(String sources)
    {
        this.sources = sources;
    }

    public String getNote()
    {
        return note;
    }

    public void setNote(String note)
    {
        this.note = note;
    }

    public Integer getIsDispute()
    {
        return isDispute;
    }

    public void setIsDispute(Integer isDispute)
    {
        this.isDispute = isDispute;
    }

    public String getExtraFields()
    {
        return extraFields;
    }

    public void setExtraFields(String extraFields)
    {
        this.extraFields = extraFields;
    }

    public String getCommitHash()
    {
        return commitHash;
    }

    public void setCommitHash(String commitHash)
    {
        this.commitHash = commitHash;
    }

    public String getSyncedAt()
    {
        return syncedAt;
    }

    public void setSyncedAt(String syncedAt)
    {
        this.syncedAt = syncedAt;
    }
}
