package com.htlb.knowledge.stock;

/**
 * 股票分析语义异常：code 直接映射 HTTP 状态码（与 QimenException 一致）。
 *
 * @author htlb
 */
public class StockException extends RuntimeException
{
    private static final long serialVersionUID = 1L;

    private final int code;

    public StockException(int code, String message)
    {
        super(message);
        this.code = code;
    }

    public int getCode()
    {
        return code;
    }
}
