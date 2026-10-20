package com.htlb.knowledge.mini;

/**
 * Mini 智能体调用异常，携带一个可被前端直接识别的语义状态码。
 *
 * <p>约定：400 入参错误 / 429 本地模型忙碌 / 502 上游异常 / 503 本地服务不可用。</p>
 *
 * @author htlb
 */
public class MiniAgentException extends RuntimeException
{
    private static final long serialVersionUID = 1L;

    private final int code;

    public MiniAgentException(int code, String message)
    {
        super(message);
        this.code = code;
    }

    public int getCode()
    {
        return code;
    }
}
