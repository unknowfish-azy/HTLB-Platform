package com.htlb.knowledge.domain;

import java.io.Serializable;

/**
 * 来源登记（htlb_source）：把条目 sources 文本里的 URL 升级为实体。
 *
 * @author htlb
 */
public class HtlbSource implements Serializable
{
    private static final long serialVersionUID = 1L;

    private Long id;
    private String url;
    private String urlHash;
    private String domain;
    private String title;
    private String publisher;
    private String docType;
    private String jurisdiction;
    private Integer checkFreqDays;
    private Integer ttlDays;
    private String status;
    private Integer radarEnabled;
    private String lastCheckedAt;
    private Integer lastHttpStatus;
    private String lastHash;
    private Integer entryCount;
    private String createdAt;
    private String updatedAt;

    public Long getId()
    {
        return id;
    }

    public void setId(Long id)
    {
        this.id = id;
    }

    public String getUrl()
    {
        return url;
    }

    public void setUrl(String url)
    {
        this.url = url;
    }

    public String getUrlHash()
    {
        return urlHash;
    }

    public void setUrlHash(String urlHash)
    {
        this.urlHash = urlHash;
    }

    public String getDomain()
    {
        return domain;
    }

    public void setDomain(String domain)
    {
        this.domain = domain;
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

    public Integer getCheckFreqDays()
    {
        return checkFreqDays;
    }

    public void setCheckFreqDays(Integer checkFreqDays)
    {
        this.checkFreqDays = checkFreqDays;
    }

    public Integer getTtlDays()
    {
        return ttlDays;
    }

    public void setTtlDays(Integer ttlDays)
    {
        this.ttlDays = ttlDays;
    }

    public String getStatus()
    {
        return status;
    }

    public void setStatus(String status)
    {
        this.status = status;
    }

    public Integer getRadarEnabled()
    {
        return radarEnabled;
    }

    public void setRadarEnabled(Integer radarEnabled)
    {
        this.radarEnabled = radarEnabled;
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

    public String getLastHash()
    {
        return lastHash;
    }

    public void setLastHash(String lastHash)
    {
        this.lastHash = lastHash;
    }

    public Integer getEntryCount()
    {
        return entryCount;
    }

    public void setEntryCount(Integer entryCount)
    {
        this.entryCount = entryCount;
    }

    public String getCreatedAt()
    {
        return createdAt;
    }

    public void setCreatedAt(String createdAt)
    {
        this.createdAt = createdAt;
    }

    public String getUpdatedAt()
    {
        return updatedAt;
    }

    public void setUpdatedAt(String updatedAt)
    {
        this.updatedAt = updatedAt;
    }
}
