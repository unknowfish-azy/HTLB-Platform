package com.htlb.knowledge.bazi;

/**
 * 八字排盘业务异常：携带 HTTP 状态码与可直接展示给用户的中文说明。
 *
 * @author htlb
 */
public class BaziException extends RuntimeException
{
    private static final long serialVersionUID = 1L;

    private final int code;

    public BaziException(int code, String message)
    {
        super(message);
        this.code = code;
    }

    public int getCode()
    {
        return code;
    }
}
