package com.htlb.knowledge.mini.dto;

import java.io.Serializable;
import java.util.List;
import java.util.Map;

/**
 * Mini 对话出参，字段名与 mini_agent.MiniEngine.chat 的返回严格对齐。
 *
 * @author htlb
 */
public class MiniChatResponse implements Serializable
{
    private static final long serialVersionUID = 1L;

    /** 模型生成的回答正文 */
    private String content;

    /** 实际使用的本地模型名 */
    private String model;

    /** 提供方标记，固定为 mini */
    private String provider;

    /** 是否为只读（命盘/资料不可被模型改写） */
    private Boolean readOnly;

    /** 命盘摘要（前端渲染用），无出生信息时为空 */
    private Map<String, Object> chart;

    /** 引用来源列表，每条带出处、引用编号与许可证 */
    private List<MiniCitation> citations;

    /** 本次实际启用的工具名 */
    private List<String> tools;

    /** 用量统计（token 数、耗时等） */
    private Map<String, Object> usage;

    /** 端到端耗时（毫秒） */
    private Integer elapsedMs;

    public String getContent()
    {
        return content;
    }

    public void setContent(String content)
    {
        this.content = content;
    }

    public String getModel()
    {
        return model;
    }

    public void setModel(String model)
    {
        this.model = model;
    }

    public String getProvider()
    {
        return provider;
    }

    public void setProvider(String provider)
    {
        this.provider = provider;
    }

    public Boolean getReadOnly()
    {
        return readOnly;
    }

    public void setReadOnly(Boolean readOnly)
    {
        this.readOnly = readOnly;
    }

    public Map<String, Object> getChart()
    {
        return chart;
    }

    public void setChart(Map<String, Object> chart)
    {
        this.chart = chart;
    }

    public List<MiniCitation> getCitations()
    {
        return citations;
    }

    public void setCitations(List<MiniCitation> citations)
    {
        this.citations = citations;
    }

    public List<String> getTools()
    {
        return tools;
    }

    public void setTools(List<String> tools)
    {
        this.tools = tools;
    }

    public Map<String, Object> getUsage()
    {
        return usage;
    }

    public void setUsage(Map<String, Object> usage)
    {
        this.usage = usage;
    }

    public Integer getElapsedMs()
    {
        return elapsedMs;
    }

    public void setElapsedMs(Integer elapsedMs)
    {
        this.elapsedMs = elapsedMs;
    }

    /** 单条引用来源 */
    public static class MiniCitation implements Serializable
    {
        private static final long serialVersionUID = 1L;

        private String id;
        private Integer rank;
        private String module;
        private String kind;
        private String title;
        private String source;
        /** A 模块「出处」里的首条可点击 URL（其余模块可为空） */
        private String sourceUrl;
        private String license;
        private String cite;
        private String grade;
        private Object score;
        private String snippet;

        public String getId()
        {
            return id;
        }

        public void setId(String id)
        {
            this.id = id;
        }

        public Integer getRank()
        {
            return rank;
        }

        public void setRank(Integer rank)
        {
            this.rank = rank;
        }

        public String getModule()
        {
            return module;
        }

        public void setModule(String module)
        {
            this.module = module;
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

        public String getSource()
        {
            return source;
        }

        public void setSource(String source)
        {
            this.source = source;
        }

        public String getSourceUrl()
        {
            return sourceUrl;
        }

        public void setSourceUrl(String sourceUrl)
        {
            this.sourceUrl = sourceUrl;
        }

        public String getLicense()
        {
            return license;
        }

        public void setLicense(String license)
        {
            this.license = license;
        }

        public String getCite()
        {
            return cite;
        }

        public void setCite(String cite)
        {
            this.cite = cite;
        }

        public String getGrade()
        {
            return grade;
        }

        public void setGrade(String grade)
        {
            this.grade = grade;
        }

        public Object getScore()
        {
            return score;
        }

        public void setScore(Object score)
        {
            this.score = score;
        }

        public String getSnippet()
        {
            return snippet;
        }

        public void setSnippet(String snippet)
        {
            this.snippet = snippet;
        }
    }
}
