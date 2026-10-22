package com.htlb.knowledge.mini.dto;

import java.io.Serializable;
import java.util.List;

/**
 * Mini 对话入参（前端 → Java → Python 本地服务）。
 * 字段名需与 mini_agent.MiniEngine.chat 的入参一致。
 *
 * @author htlb
 */
public class MiniChatRequest implements Serializable
{
    private static final long serialVersionUID = 1L;

    /** 用户本轮的问题 */
    private String message;

    /** 可选：历史对话（最多 12 轮，role 仅允许 user/assistant） */
    private List<HistoryEntry> history;

    /** 可选：出生信息，提供后才会触发确定性排盘 */
    private Profile profile;

    /** 可选：聊天角色 id（如 bazi / stock），作为检索路由与职责表的协议键 */
    private String roleId;

    /** 可选：聊天角色中文名（如「奇门师傅」），仅用于智能体自称 */
    private String roleName;

    public String getMessage()
    {
        return message;
    }

    public void setMessage(String message)
    {
        this.message = message;
    }

    public List<HistoryEntry> getHistory()
    {
        return history;
    }

    public void setHistory(List<HistoryEntry> history)
    {
        this.history = history;
    }

    public Profile getProfile()
    {
        return profile;
    }

    public void setProfile(Profile profile)
    {
        this.profile = profile;
    }

    public String getRoleId()
    {
        return roleId;
    }

    public void setRoleId(String roleId)
    {
        this.roleId = roleId;
    }

    public String getRoleName()
    {
        return roleName;
    }

    public void setRoleName(String roleName)
    {
        this.roleName = roleName;
    }

    /** 历史中的单条消息 */
    public static class HistoryEntry implements Serializable
    {
        private static final long serialVersionUID = 1L;

        private String role;
        private String content;

        public String getRole()
        {
            return role;
        }

        public void setRole(String role)
        {
            this.role = role;
        }

        public String getContent()
        {
            return content;
        }

        public void setContent(String content)
        {
            this.content = content;
        }
    }

    /** 出生信息（用于八字排盘） */
    public static class Profile implements Serializable
    {
        private static final long serialVersionUID = 1L;

        /** 出生时间，如 1990-05-15 14:30 */
        private String birth;

        /** male / female */
        private String gender;

        /** 出生地经度，用于真太阳时修正 */
        private Double longitude;

        /** 出生城市，未提供经度时按城市估算 */
        private String city;

        /** 奇门起局时间，如 2026-10-21 14:30；留空则用当前时间或问句里的时间 */
        private String qimenTime;

        /** 奇门起局法：时家 / 日家 / 月家 / 年家，默认时家 */
        private String qimenMethod;

        public String getBirth()
        {
            return birth;
        }

        public void setBirth(String birth)
        {
            this.birth = birth;
        }

        public String getGender()
        {
            return gender;
        }

        public void setGender(String gender)
        {
            this.gender = gender;
        }

        public Double getLongitude()
        {
            return longitude;
        }

        public void setLongitude(Double longitude)
        {
            this.longitude = longitude;
        }

        public String getCity()
        {
            return city;
        }

        public void setCity(String city)
        {
            this.city = city;
        }

        public String getQimenTime()
        {
            return qimenTime;
        }

        public void setQimenTime(String qimenTime)
        {
            this.qimenTime = qimenTime;
        }

        public String getQimenMethod()
        {
            return qimenMethod;
        }

        public void setQimenMethod(String qimenMethod)
        {
            this.qimenMethod = qimenMethod;
        }
    }
}
