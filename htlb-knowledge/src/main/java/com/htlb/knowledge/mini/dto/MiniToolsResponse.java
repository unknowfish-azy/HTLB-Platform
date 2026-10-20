package com.htlb.knowledge.mini.dto;

import java.io.Serializable;
import java.util.List;

/**
 * /v1/tools 的响应包装。Python 端返回 {"tools": [...]}。
 *
 * @author htlb
 */
public class MiniToolsResponse implements Serializable
{
    private static final long serialVersionUID = 1L;

    private List<MiniTool> tools;

    public List<MiniTool> getTools()
    {
        return tools;
    }

    public void setTools(List<MiniTool> tools)
    {
        this.tools = tools;
    }
}
