import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Paths;

import com.htlb.knowledge.util.HtmlText;
import com.htlb.knowledge.util.PdfText;

/**
 * 用真实站点样本验证两件事：
 * 1. PDFBox 能否从政府 PDF 里抽出正文（原来只能拿到二进制）
 * 2. SPA 空壳检测能否准确区分「JS 渲染」与「静态可抓」
 *
 * 样本全部来自 htlb_source 表里的真实来源，不是构造数据。
 */
public class RadarProbe
{
    public static void main(String[] args) throws Exception
    {
        String dir = args[0];

        System.out.println("=== 1. PDF 正文提取（nhc.gov.cn 急救指南，2.7 MB）===");
        byte[] pdf = Files.readAllBytes(Paths.get(dir, "nhc.pdf"));
        System.out.println("  原始字节: " + pdf.length);
        System.out.println("  超过旧上限 2 MB: " + (pdf.length > 2 * 1024 * 1024));
        System.out.println("  isPdf(Content-Type) = " + PdfText.isPdf("application/pdf", "http://x/a.pdf"));
        System.out.println("  isPdf(URL 后缀)   = " + PdfText.isPdf("text/html", "http://x/a.pdf?k=1"));
        System.out.println("  isPdf(普通 HTML)  = " + PdfText.isPdf("text/html", "http://x/a.html"));
        long t0 = System.currentTimeMillis();
        String text = PdfText.toText(pdf);
        long cost = System.currentTimeMillis() - t0;
        System.out.println("  提取字数: " + text.length() + "   耗时: " + cost + " ms");
        System.out.println("  前 260 字:");
        System.out.println("    " + text.substring(0, Math.min(260, text.length())).replace('\n', ' '));
        System.out.println("  空 PDF 输入 -> '" + PdfText.toText(new byte[0]) + "'");

        System.out.println();
        System.out.println("=== 2. SPA 空壳检测 ===");
        String[] files = { "flk_spa.html", "gov_static.html", "spp_static.html" };
        for (String f : files)
        {
            String html = new String(Files.readAllBytes(Paths.get(dir, f)), StandardCharsets.UTF_8);
            int bodyLen = HtmlText.toText(html).length();
            boolean shell = HtmlText.looksLikeSpaShell(html);
            System.out.printf("  %-18s 正文字数=%-8d looksLikeSpaShell=%s%n", f, bodyLen, shell);
        }

        System.out.println();
        System.out.println("=== 3. 引文逐字核验（用 PDF 抽出的正文）===");
        // 从 PDF 正文里取一段真实句子当作引文，验证 quoteMatches 能在新链路上命中
        String probe = text.length() > 60 ? collapse(text.substring(0, 60)) : "";
        System.out.println("  构造引文: " + probe);
        System.out.println("  quoteMatches(引文, PDF正文) = " + HtmlText.quoteMatches(probe, text));
        System.out.println("  quoteMatches(引文, 空正文)   = " + HtmlText.quoteMatches(probe, ""));
    }

    private static String collapse(String s)
    {
        return s.replaceAll("\\s+", "");
    }
}
