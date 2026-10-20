package com.htlb.knowledge.util;

import java.net.URI;
import java.util.Locale;

/**
 * 抓取 URL 的最小安全校验：只允许 http/https，阻断本机、内网和常见元数据地址。
 * 来源 URL 全部来自数据库登记，P0 不做任意 URL 抓取。
 *
 * @author htlb
 */
public final class UrlSafety
{
    private UrlSafety()
    {
    }

    public static boolean isAllowed(String url)
    {
        if (url == null || url.trim().isEmpty())
        {
            return false;
        }
        try
        {
            URI uri = URI.create(url.trim());
            String scheme = uri.getScheme();
            if (scheme == null || (!"http".equalsIgnoreCase(scheme) && !"https".equalsIgnoreCase(scheme)))
            {
                return false;
            }
            if (uri.getUserInfo() != null)
            {
                return false;
            }
            String host = uri.getHost();
            if (host == null || host.isEmpty())
            {
                return false;
            }
            host = host.toLowerCase(Locale.ROOT);
            if ("localhost".equals(host) || host.endsWith(".localhost") || host.endsWith(".local")
                    || host.endsWith(".internal"))
            {
                return false;
            }
            if (host.startsWith("127.") || host.startsWith("10.") || host.startsWith("192.168.")
                    || host.startsWith("169.254.") || host.startsWith("0."))
            {
                return false;
            }
            if (host.startsWith("172."))
            {
                String[] parts = host.split("\\.");
                if (parts.length >= 2)
                {
                    try
                    {
                        int second = Integer.parseInt(parts[1]);
                        if (second >= 16 && second <= 31)
                        {
                            return false;
                        }
                    }
                    catch (NumberFormatException ignored)
                    {
                        return false;
                    }
                }
            }
            String h = host.startsWith("[") ? host.substring(1, host.length() - 1) : host;
            if ("::1".equals(h) || h.startsWith("fc") || h.startsWith("fd") || h.startsWith("fe80"))
            {
                return false;
            }
            return true;
        }
        catch (Exception e)
        {
            return false;
        }
    }
}
