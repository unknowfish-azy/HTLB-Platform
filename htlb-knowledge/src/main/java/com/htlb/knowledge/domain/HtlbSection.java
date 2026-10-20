package com.htlb.knowledge.domain;

import java.io.Serializable;

/**
 * 节(34 个主题节)
 *
 * @author htlb
 */
public class HtlbSection implements Serializable
{
    private static final long serialVersionUID = 1L;

    /** 节号 01..34 */
    private Integer sectionNo;

    /** 节名 */
    private String title;

    /** 节导语 */
    private String intro;

    /** 源文件名 book/01-不要早死.md */
    private String fileName;

    /** 条目数 */
    private Integer entryCount;

    /** 数据来自上游哪个 commit */
    private String commitHash;

    /** 同步时间 */
    private String syncedAt;

    public Integer getSectionNo()
    {
        return sectionNo;
    }

    public void setSectionNo(Integer sectionNo)
    {
        this.sectionNo = sectionNo;
    }

    public String getTitle()
    {
        return title;
    }

    public void setTitle(String title)
    {
        this.title = title;
    }

    public String getIntro()
    {
        return intro;
    }

    public void setIntro(String intro)
    {
        this.intro = intro;
    }

    public String getFileName()
    {
        return fileName;
    }

    public void setFileName(String fileName)
    {
        this.fileName = fileName;
    }

    public Integer getEntryCount()
    {
        return entryCount;
    }

    public void setEntryCount(Integer entryCount)
    {
        this.entryCount = entryCount;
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
