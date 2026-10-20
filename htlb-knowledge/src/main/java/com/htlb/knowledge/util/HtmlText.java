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
}
