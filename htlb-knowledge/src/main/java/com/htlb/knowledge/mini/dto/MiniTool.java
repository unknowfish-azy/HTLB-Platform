package com.htlb.knowledge.mini.dto;

import java.io.Serializable;
import java.util.Map;

/**
 * Mini 工具声明（MCP 形状：name / description / inputSchema），用于前端展示可用能力。
 *
 * @author htlb
 */
public class MiniTool implements Serializable
{
    private static final long serialVersionUID = 1L;

    private String name;
    private String kind;
    private String title;
    private String description;
    private Map<String, Object> inputSchema;
    private Boolean enabled;

    public String getName()
    {
        return name;
    }

    public void setName(String name)
    {
        this.name = name;
    }

    public String getKind()
    {
        return kind;
    }

    public void setKind(String kind)
    {
        this.kind = kind;
    }

    public String getTitle()
    {
        return title;
    }

    public void setTitle(String title)
    {
        this.title = title;
    }

    public String getDescription()
    {
        return description;
    }

    public void setDescription(String description)
    {
        this.description = description;
    }

    public Map<String, Object> getInputSchema()
    {
        return inputSchema;
    }

    public void setInputSchema(Map<String, Object> inputSchema)
    {
        this.inputSchema = inputSchema;
    }

    public Boolean getEnabled()
    {
        return enabled;
    }

    public void setEnabled(Boolean enabled)
    {
        this.enabled = enabled;
    }
}
