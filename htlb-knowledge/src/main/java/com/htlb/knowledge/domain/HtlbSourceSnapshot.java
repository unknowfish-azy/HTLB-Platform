package com.htlb.knowledge.domain;

import java.io.Serializable;

/**
 * 来源抓取快照。
 *
 * @author htlb
 */
public class HtlbSourceSnapshot implements Serializable
{
    private static final long serialVersionUID = 1L;

    private Long id;
    private Long sourceId;
    private String fetchedAt;
    private Integer httpStatus;
    private String contentHash;
    private Integer textLength;
    private String textExcerpt;
    private String textBody;
    private String diffSummary;
    private String errorMsg;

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

    public String getFetchedAt()
    {
        return fetchedAt;
    }

    public void setFetchedAt(String fetchedAt)
    {
        this.fetchedAt = fetchedAt;
    }

    public Integer getHttpStatus()
    {
        return httpStatus;
    }

    public void setHttpStatus(Integer httpStatus)
    {
        this.httpStatus = httpStatus;
    }

    public String getContentHash()
    {
        return contentHash;
    }

    public void setContentHash(String contentHash)
    {
        this.contentHash = contentHash;
    }

    public Integer getTextLength()
    {
        return textLength;
    }

    public void setTextLength(Integer textLength)
    {
        this.textLength = textLength;
    }

    public String getTextExcerpt()
    {
        return textExcerpt;
    }

    public void setTextExcerpt(String textExcerpt)
    {
        this.textExcerpt = textExcerpt;
    }

    public String getTextBody()
    {
        return textBody;
    }

    public void setTextBody(String textBody)
    {
        this.textBody = textBody;
    }

    public String getDiffSummary()
    {
        return diffSummary;
    }

    public void setDiffSummary(String diffSummary)
    {
        this.diffSummary = diffSummary;
    }

    public String getErrorMsg()
    {
        return errorMsg;
    }

    public void setErrorMsg(String errorMsg)
    {
        this.errorMsg = errorMsg;
    }
}
