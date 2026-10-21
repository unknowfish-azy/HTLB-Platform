package com.htlb.knowledge.util;

import java.io.IOException;
import org.apache.pdfbox.Loader;
import org.apache.pdfbox.pdmodel.PDDocument;
import org.apache.pdfbox.text.PDFTextStripper;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

/**
 * PDF 正文提取。
 *
 * 雷达来源里有一部分是政府 PDF（如卫健委的急救指南）。这类来源用 HttpClient
 * 只能拿到二进制，正文一直是空的，带来两个后果：引文永远无法逐字核验（只能停在
 * reachable），变更比对也永远比不出差异。这里用 PDFBox 把正文抽出来，
 * 让 PDF 来源和 HTML 来源走同一条「正文 → 哈希 → 比对」的链路。
 *
 * 注意：内容哈希仍然基于原始字节，所以 PDF 改动照样能被雷达发现。
 *
 * @author htlb
 */
public final class PdfText
{
    private static final Logger log = LoggerFactory.getLogger(PdfText.class);

    /** 超过这个体积就不抽正文了，避免超大 PDF 把抓取线程拖死 */
    private static final int MAX_PDF_BYTES = 16 * 1024 * 1024;
    /** 最多抽这些页，够覆盖政策/指南类文件，也避免上百页的扫描件卡住 */
    private static final int MAX_PAGES = 120;

    private PdfText()
    {
    }

    /**
     * 判断一个响应是否应该按 PDF 处理。
     *
     * 实测里 flk.npc.gov.cn 这类站点会返回 text/html 的 SPA 空壳，所以只认
     * Content-Type 或 URL 后缀，不靠内容嗅探。
     */
    public static boolean isPdf(String contentType, String url)
    {
        String type = contentType == null ? "" : contentType.toLowerCase();
        if (type.contains("application/pdf") || type.contains("application/x-pdf"))
        {
            return true;
        }
        String lower = url == null ? "" : url.toLowerCase();
        int cut = lower.indexOf('?');
        if (cut > 0)
        {
            lower = lower.substring(0, cut);
        }
        return lower.endsWith(".pdf");
    }

    /** 提取 PDF 正文；失败返回空串，调用方按「无正文」处理，不抛异常打断抓取 */
    public static String toText(byte[] raw)
    {
        if (raw == null || raw.length == 0)
        {
            return "";
        }
        if (raw.length > MAX_PDF_BYTES)
        {
            return "[PDF 过大 " + raw.length + " bytes，跳过正文提取]";
        }
        try (PDDocument document = Loader.loadPDF(raw))
        {
            PDFTextStripper stripper = new PDFTextStripper();
            stripper.setSortByPosition(true);
            int pages = document.getNumberOfPages();
            boolean truncated = pages > MAX_PAGES;
            if (truncated)
            {
                stripper.setEndPage(MAX_PAGES);
            }
            String text = stripper.getText(document);
            String normalized = compress(text);
            if (truncated)
            {
                normalized = normalized + "\n[正文仅提取前 " + MAX_PAGES + " 页，共 " + pages + " 页]";
            }
            log.info("PDF 正文提取完成：{} 页，{} 字", pages, normalized.length());
            return normalized;
        }
        catch (IOException e)
        {
            log.warn("PDF 正文提取失败：{}", e.getMessage());
            return "";
        }
        catch (RuntimeException e)
        {
            // PDFBox 对损坏文件会抛运行时异常，不能让它掀掉整个雷达任务
            log.warn("PDF 解析异常，按无正文处理：{}", e.getMessage());
            return "";
        }
    }

    /** 逐行压缩空白，保留换行作为 diff 基线 */
    private static String compress(String text)
    {
        if (text == null || text.isEmpty())
        {
            return "";
        }
        StringBuilder sb = new StringBuilder(text.length());
        for (String line : text.split("\r?\n"))
        {
            String value = line.replace('\u00a0', ' ').replaceAll("\\s+", " ").trim();
            if (value.isEmpty())
            {
                continue;
            }
            if (sb.length() > 0)
            {
                sb.append('\n');
            }
            sb.append(value);
        }
        return sb.toString();
    }
}
