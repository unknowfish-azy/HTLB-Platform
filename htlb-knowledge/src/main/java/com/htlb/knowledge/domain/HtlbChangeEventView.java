package com.htlb.knowledge.domain;

import java.io.Serializable;

/**
 * 来源变更事件视图（过期雷达）。
 *
 * @author htlb
 */
public class HtlbChangeEventView implements Serializable
{
    private static final long serialVersionUID = 1L;

    private Long id;
    private Long sourceId;
    private Long oldSnapshotId;
    private Long newSnapshotId;
    private String severity;
    private String summary;
    private String affectedEntryKeys;
    private String status;
    private String note;
    private String reviewedBy;
    private String reviewedAt;
    private String createdAt;

    private String sourceUrl;
    private String sourceTitle;
    private String sourcePublisher;

    public Long getId()
    {
        return id;
    }

    public void setId(Long id)
    {
        this.id = id;
    }

    public Long getSourceId()
    {
        return sourceId;
    }

    public void setSourceId(Long sourceId)
    {
        this.sourceId = sourceId;
    }

    public Long getOldSnapshotId()
    {
        return oldSnapshotId;
    }

    public void setOldSnapshotId(Long oldSnapshotId)
    {
        this.oldSnapshotId = oldSnapshotId;
    }

    public Long getNewSnapshotId()
    {
        return newSnapshotId;
    }

    public void setNewSnapshotId(Long newSnapshotId)
    {
        this.newSnapshotId = newSnapshotId;
    }

    public String getSeverity()
    {
        return severity;
    }

    public void setSeverity(String severity)
    {
        this.severity = severity;
    }

    public String getSummary()
    {
        return summary;
    }

    public void setSummary(String summary)
    {
        this.summary = summary;
    }

    public String getAffectedEntryKeys()
    {
        return affectedEntryKeys;
    }

    public void setAffectedEntryKeys(String affectedEntryKeys)
    {
        this.affectedEntryKeys = affectedEntryKeys;
    }

    public String getStatus()
    {
        return status;
    }

    public void setStatus(String status)
    {
        this.status = status;
    }

    public String getNote()
    {
        return note;
    }

    public void setNote(String note)
    {
        this.note = note;
    }

    public String getReviewedBy()
    {
        return reviewedBy;
    }

    public void setReviewedBy(String reviewedBy)
    {
        this.reviewedBy = reviewedBy;
    }

    public String getReviewedAt()
    {
        return reviewedAt;
    }

    public void setReviewedAt(String reviewedAt)
    {
        this.reviewedAt = reviewedAt;
    }

    public String getCreatedAt()
    {
        return createdAt;
    }

    public void setCreatedAt(String createdAt)
    {
        this.createdAt = createdAt;
    }

    public String getSourceUrl()
    {
        return sourceUrl;
    }

    public void setSourceUrl(String sourceUrl)
    {
        this.sourceUrl = sourceUrl;
    }

    public String getSourceTitle()
    {
        return sourceTitle;
    }

    public void setSourceTitle(String sourceTitle)
    {
        this.sourceTitle = sourceTitle;
    }

    public String getSourcePublisher()
    {
        return sourcePublisher;
    }

    public void setSourcePublisher(String sourcePublisher)
    {
        this.sourcePublisher = sourcePublisher;
    }
}
