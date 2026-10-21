package com.htlb.knowledge.util;

import java.util.Locale;
import org.springframework.web.util.HtmlUtils;

/**
 * HTML 正文提取与引文比对的小工具。
 *
 * @author htlb
 */
public final class HtmlText
{
    private HtmlText()
    {
    }

    public static String toText(String html)
    {
        if (html == null)
        {
            return "";
        }
        String text = html.replaceAll("(?is)<script.*?</script>", " ");
        text = text.replaceAll("(?is)<style.*?</style>", " ");
        text = text.replaceAll("(?s)<[^>]+>", " ");
        text = HtmlUtils.htmlUnescape(text);
        text = text.replace('\u00a0', ' ');
        return text.replaceAll("\\s+", " ").trim();
    }

    /**
     * 保留段落结构地提取正文：块级标签转成换行，再逐行压缩空白。
     *
     * 与 {@link #toText(String)} 的区别是保留换行，作为「逐字 diff」的对比基线
     * （引文核验走 normalizeForMatch，对空白不敏感，两者的匹配结果一致）。
     */
    public static String toParagraphText(String html)
    {
        if (html == null)
        {
            return "";
        }
        String text = html.replaceAll("(?is)<script.*?</script>", "\n");
        text = text.replaceAll("(?is)<style.*?</style>", "\n");
        text = text.replaceAll("(?i)<br\\s*/?>", "\n");
        text = text.replaceAll(
                "(?i)</(p|div|li|tr|h[1-6]|section|article|blockquote|td|th|dd|dt|ul|ol|table|header|footer|main|nav|pre|figcaption)>",
                "\n");
        text = text.replaceAll("(?s)<[^>]+>", " ");
        text = HtmlUtils.htmlUnescape(text);
        text = text.replace('\u00a0', ' ');
        StringBuilder sb = new StringBuilder(text.length());
        for (String line : text.split("\n"))
        {
            String value = line.replaceAll("\\s+", " ").trim();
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

    public static String normalizeForMatch(String value)
    {
        if (value == null)
        {
            return "";
        }
        return value.toLowerCase(Locale.ROOT).replaceAll("\\s+", "").trim();
    }

    public static boolean quoteMatches(String quote, String text)
    {
        String q = normalizeForMatch(quote);
        if (q.length() < 8)
        {
            return false;
        }
        String body = normalizeForMatch(text);
        String probe = q.length() > 80 ? q.substring(0, 80) : q;
        return body.contains(probe);
    }

    public static String excerpt(String text, int max)
    {
        if (text == null)
        {
            return "";
        }
        return text.length() <= max ? text : text.substring(0, max);
    }

    /**
     * 判断 HTML 是否只是「JS 渲染空壳」——正文要等浏览器执行脚本才生成，
     * 静态抓取拿到的是一个挂载点 div。
     *
     * 实测：flk.npc.gov.cn（国家法律法规数据库）返回 534 字节的 Vue 空壳，
     * 去掉 script 后正文只有 9 个字，且 /api/detail 等路径全部回落同一个页面，
     * 没有可以直取的 JSON 接口。这类来源不该被标成 reachable 假装核验过，
     * 而应明确标成 js_rendered，把「没核验」和「核验不了」区分开。
     *
     * 判定要同时满足两个条件，避免误伤正常的富脚本页面：
     * 有前端挂载点 / 注水数据，且去掉脚本后正文极短。
     */
    public static boolean looksLikeSpaShell(String html)
    {
        if (html == null || html.isEmpty())
        {
            return false;
        }
        String lower = html.toLowerCase(Locale.ROOT);
        boolean hasMountPoint = lower.contains("id=\"app\"")
                || lower.contains("id=\"root\"")
                || lower.contains("id='app'")
                || lower.contains("id='root'")
                || lower.contains("__next_data__")
                || lower.contains("__nuxt__")
                || lower.contains("window.__initial_state__");
        if (!hasMountPoint)
        {
            return false;
        }
        return toText(html).length() < SPA_SHELL_TEXT_LIMIT;
    }

    /**
     * 空壳判定的正文字数上限。
     *
     * 实测里静态可抓的 15 个政府页正文都在 7k 字以上，而 SPA 空壳只有 9 字，
     * 中间留了三个数量级的余量，200 这个阈值不会误伤正常页面。
     */
    private static final int SPA_SHELL_TEXT_LIMIT = 200;
}
