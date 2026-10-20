package com.htlb.knowledge.domain;

import java.io.Serializable;

/**
 * 条目-来源视图：条目详情页的来源卡片。
 *
 * @author htlb
 */
public class HtlbEntrySourceView implements Serializable
{
    private static final long serialVersionUID = 1L;

    private Long id;
    private Long entryId;
    private String entryKey;
    private Long sourceId;
    private String citationText;
    private String quote;
    private String locator;
    private String effectiveDate;
    private String expiresAt;
    private String verifyStatus;
    private String verifiedAt;
    private Long snapshotId;

    private String url;
    private String title;
    private String publisher;
    private String domain;
    private String docType;
    private String jurisdiction;
    private String sourceStatus;
    private String lastCheckedAt;
    private Integer lastHttpStatus;
    private Integer ttlDays;
    private Integer checkFreqDays;

    public Long getId()
    {
        return id;
    }

    public void setId(Long id)
    {
        this.id = id;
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

    public Long getSourceId()
    {
        return sourceId;
    }

    public void setSourceId(Long sourceId)
    {
        this.sourceId = sourceId;
    }

    public String getCitationText()
    {
        return citationText;
    }

    public void setCitationText(String citationText)
    {
        this.citationText = citationText;
    }

    public String getQuote()
    {
        return quote;
    }

    public void setQuote(String quote)
    {
        this.quote = quote;
    }

    public String getLocator()
    {
        return locator;
    }

    public void setLocator(String locator)
    {
        this.locator = locator;
    }

    public String getEffectiveDate()
    {
        return effectiveDate;
    }

    public void setEffectiveDate(String effectiveDate)
    {
        this.effectiveDate = effectiveDate;
    }

    public String getExpiresAt()
    {
        return expiresAt;
    }

    public void setExpiresAt(String expiresAt)
    {
        this.expiresAt = expiresAt;
    }

    public String getVerifyStatus()
    {
        return verifyStatus;
    }

    public void setVerifyStatus(String verifyStatus)
    {
        this.verifyStatus = verifyStatus;
    }

    public String getVerifiedAt()
    {
        return verifiedAt;
    }

    public void setVerifiedAt(String verifiedAt)
    {
        this.verifiedAt = verifiedAt;
    }

    public Long getSnapshotId()
    {
        return snapshotId;
    }

    public void setSnapshotId(Long snapshotId)
    {
        this.snapshotId = snapshotId;
    }

    public String getUrl()
    {
        return url;
    }

    public void setUrl(String url)
    {
        this.url = url;
    }

    public String getTitle()
    {
        return title;
    }

    public void setTitle(String title)
    {
        this.title = title;
    }

    public String getPublisher()
    {
        return publisher;
    }

    public void setPublisher(String publisher)
    {
        this.publisher = publisher;
    }

    public String getDomain()
    {
        return domain;
    }

    public void setDomain(String domain)
    {
        this.domain = domain;
    }

    public String getDocType()
    {
        return docType;
    }

    public void setDocType(String docType)
    {
        this.docType = docType;
    }

    public String getJurisdiction()
    {
        return jurisdiction;
    }

    public void setJurisdiction(String jurisdiction)
    {
        this.jurisdiction = jurisdiction;
    }

    public String getSourceStatus()
    {
        return sourceStatus;
    }

    public void setSourceStatus(String sourceStatus)
    {
        this.sourceStatus = sourceStatus;
    }

    public String getLastCheckedAt()
    {
        return lastCheckedAt;
    }

    public void setLastCheckedAt(String lastCheckedAt)
    {
        this.lastCheckedAt = lastCheckedAt;
    }

    public Integer getLastHttpStatus()
    {
        return lastHttpStatus;
    }

    public void setLastHttpStatus(Integer lastHttpStatus)
    {
        this.lastHttpStatus = lastHttpStatus;
    }

    public Integer getTtlDays()
    {
        return ttlDays;
    }

    public void setTtlDays(Integer ttlDays)
    {
        this.ttlDays = ttlDays;
    }

    public Integer getCheckFreqDays()
    {
        return checkFreqDays;
    }

    public void setCheckFreqDays(Integer checkFreqDays)
    {
        this.checkFreqDays = checkFreqDays;
    }
}
