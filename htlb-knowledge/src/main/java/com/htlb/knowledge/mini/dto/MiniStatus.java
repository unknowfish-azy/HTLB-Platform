package com.htlb.knowledge.mini.dto;

import java.io.Serializable;

/**
 * Mini 本地运行时状态。
 *
 * @author htlb
 */
public class MiniStatus implements Serializable
{
    private static final long serialVersionUID = 1L;

    /** 本地模型运行时是否可用 */
    private Boolean available;

    /** ready / offline / model_missing / cloud_model / disabled */
    private String status;

    /** 人类可读说明 */
    private String detail;

    /** 当前模型名 */
    private String model;

    public Boolean getAvailable()
    {
        return available;
    }

    public void setAvailable(Boolean available)
    {
        this.available = available;
    }

    public String getStatus()
    {
        return status;
    }

    public void setStatus(String status)
    {
        this.status = status;
    }

    public String getDetail()
    {
        return detail;
    }

    public void setDetail(String detail)
    {
        this.detail = detail;
    }

    public String getModel()
    {
        return model;
    }

    public void setModel(String model)
    {
        this.model = model;
    }
}
