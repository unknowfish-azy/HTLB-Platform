package com.htlb.web.controller.console;

import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.concurrent.TimeUnit;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.CacheControl;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

import jakarta.servlet.http.HttpServletRequest;

/**
 * React 控制台（htlb-console）单端口托管。
 *
 * <p>把 htlb-console 的构建产物（dist）挂在 /console/** 下，与 RuoYi 自带的
 * /login、/css、/js 等路径不冲突；未命中的子路径一律回落到 index.html，
 * 保证 /console/rag 这类前端路由刷新时也能正常工作（SPA fallback）。
 *
 * <p>产物目录走外部配置 htlb.console.dist，前端重新 build 不需要重打后端 jar。
 */
@RestController
public class ConsoleViewController
{
    private static final String PREFIX = "/console";

    /** htlb-console 构建产物目录 */
    @Value("${htlb.console.dist:}")
    private String dist;

    @GetMapping({ "/console", "/console/", "/console/**" })
    public ResponseEntity<byte[]> console(HttpServletRequest request)
    {
        if (dist == null || dist.trim().isEmpty())
        {
            return text(404, "未配置 htlb.console.dist：React 控制台构建产物目录未指定。请先在 htlb-console 下执行 npm run build。");
        }

        Path root;
        try
        {
            root = Paths.get(dist.trim()).toAbsolutePath().normalize();
        }
        catch (Exception e)
        {
            return text(500, "htlb.console.dist 路径非法：" + dist);
        }
        if (!Files.isDirectory(root))
        {
            return text(404, "React 控制台产物目录不存在：" + root + "（请先执行 npm run build）");
        }

        String uri = request.getRequestURI();
        String ctx = request.getContextPath();
        if (ctx != null && !ctx.isEmpty() && uri.startsWith(ctx))
        {
            uri = uri.substring(ctx.length());
        }
        String sub = uri.length() > PREFIX.length() ? uri.substring(PREFIX.length()) : "";
        while (sub.startsWith("/"))
        {
            sub = sub.substring(1);
        }
        try
        {
            sub = URLDecoder.decode(sub, StandardCharsets.UTF_8.name());
        }
        catch (Exception ignore)
        {
            // 非法编码保持原样，最终会落到 index.html
        }

        Path file = root.resolve("index.html");
        boolean isIndex = true;
        if (!sub.isEmpty())
        {
            Path candidate = root.resolve(sub).normalize();
            // 防目录穿越
            if (candidate.startsWith(root) && Files.isRegularFile(candidate))
            {
                file = candidate;
                isIndex = false;
            }
        }

        if (!Files.isRegularFile(file))
        {
            return text(404, "React 控制台产物缺少 index.html：" + root);
        }

        try
        {
            byte[] body = Files.readAllBytes(file);
            CacheControl cc = isIndex
                    ? CacheControl.noCache()
                    : CacheControl.empty().cachePublic().maxAge(7, TimeUnit.DAYS);
            return ResponseEntity.ok()
                    .contentType(mediaTypeOf(file))
                    .cacheControl(cc)
                    .body(body);
        }
        catch (Exception e)
        {
            return text(500, "读取控制台产物失败：" + e.getMessage());
        }
    }

    private MediaType mediaTypeOf(Path file)
    {
        String name = file.getFileName().toString().toLowerCase();
        if (name.endsWith(".html"))
        {
            return MediaType.TEXT_HTML;
        }
        if (name.endsWith(".js") || name.endsWith(".mjs"))
        {
            return MediaType.valueOf("application/javascript");
        }
        if (name.endsWith(".css"))
        {
            return MediaType.valueOf("text/css");
        }
        if (name.endsWith(".json"))
        {
            return MediaType.APPLICATION_JSON;
        }
        if (name.endsWith(".svg"))
        {
            return MediaType.valueOf("image/svg+xml");
        }
        if (name.endsWith(".png"))
        {
            return MediaType.IMAGE_PNG;
        }
        if (name.endsWith(".jpg") || name.endsWith(".jpeg"))
        {
            return MediaType.IMAGE_JPEG;
        }
        if (name.endsWith(".woff2"))
        {
            return MediaType.valueOf("font/woff2");
        }
        if (name.endsWith(".woff"))
        {
            return MediaType.valueOf("font/woff");
        }
        if (name.endsWith(".ttf"))
        {
            return MediaType.valueOf("font/ttf");
        }
        if (name.endsWith(".ico"))
        {
            return MediaType.valueOf("image/x-icon");
        }
        try
        {
            String probed = Files.probeContentType(file);
            if (probed != null)
            {
                return MediaType.valueOf(probed);
            }
        }
        catch (Exception ignore)
        {
            // 走默认
        }
        return MediaType.APPLICATION_OCTET_STREAM;
    }

    private ResponseEntity<byte[]> text(int status, String msg)
    {
        return ResponseEntity.status(status)
                .contentType(MediaType.valueOf("text/plain;charset=UTF-8"))
                .body(msg.getBytes(StandardCharsets.UTF_8));
    }
}
