package com.htlb.knowledge.domain;

import java.io.Serializable;

/**
 * 决策引用的证据（带条目标题/等级，方便前端直接展示）。
 *
 * @author htlb
 */
public class HtlbDecisionEvidenceView implements Serializable
{
    private static final long serialVersionUID = 1L;

    private Long id;
    private Long decisionId;
    private Long entryId;
    private String entryKey;
    private String stance;
    private Integer weight;
    private String note;

    private String title;
    private String grade;
    private Integer sectionNo;
    private Integer entryNo;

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

    public Long getEntryId()
    {
        return entryId;
    }

    public void setEntryId(Long entryId)
    {
        this.entryId = entryId;
    }

    public String getEntryKey()
    {
        return entryKey;
    }

    public void setEntryKey(String entryKey)
    {
        this.entryKey = entryKey;
    }

    public String getStance()
    {
        return stance;
    }

    public void setStance(String stance)
    {
        this.stance = stance;
    }

    public Integer getWeight()
    {
        return weight;
    }

    public void setWeight(Integer weight)
    {
        this.weight = weight;
    }

    public String getNote()
    {
        return note;
    }

    public void setNote(String note)
    {
        this.note = note;
    }

    public String getTitle()
    {
        return title;
    }

    public void setTitle(String title)
    {
        this.title = title;
    }

    public String getGrade()
    {
        return grade;
    }

    public void setGrade(String grade)
    {
        this.grade = grade;
    }

    public Integer getSectionNo()
    {
        return sectionNo;
    }

    public void setSectionNo(Integer sectionNo)
    {
        this.sectionNo = sectionNo;
    }

    public Integer getEntryNo()
    {
        return entryNo;
    }

    public void setEntryNo(Integer entryNo)
    {
        this.entryNo = entryNo;
    }
}
