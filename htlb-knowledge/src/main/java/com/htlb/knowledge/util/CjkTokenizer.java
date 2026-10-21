package com.htlb.knowledge.util;

import java.util.Locale;

/**
 * 中文查询串切分：让查询端的分词与索引端对齐。
 *
 * <p>背景（实测结论，见 data/eval_report_semantic.json）：
 * {@code htlb_entry} 的全文索引是 MySQL {@code with parser ngram}（默认 2-gram），
 * 即索引里存的词条是「骑电」「电驴」「送外」…这样的 bigram。而查询端原样把用户
 * 整句丢进 {@code MATCH ... AGAINST(? IN BOOLEAN MODE)}，MySQL 会把整句当成
 * <b>一个</b>词条去比对，于是永远匹配不上 —— 人工语义评测里 raw 口径
 * （用户原样整句）Recall@5 只有 0.0833，而人工空格分词的 tokens 口径有 0.9792，
 * 差距全部来自这里。
 *
 * <p>修法不是换分词器，而是把查询串切成与索引端同构的 bigram 串，
 * 与 SQLite 侧 {@code tools/rag_search.py} 的 {@code bigram()} 保持一致：
 * <ul>
 *   <li>连续中文段：长度 1 保留单字，长度 &ge;2 按步长 1 滑窗切 2-gram；</li>
 *   <li>连续英数段：整段作为一个词条并转小写（"HIV" → "hiv"）；</li>
 *   <li>标点、空白及其它符号一律当分隔符丢弃 —— 顺带避开 BOOLEAN MODE 里
 *       {@code + - > < ( ) ~ * "} 这些运算符被用户输入误触发的问题。</li>
 * </ul>
 *
 * <p>BOOLEAN MODE 下多个词条默认是 OR，召回会变大（实测整句从 0 条涨到几百条），
 * 但相关度排序仍把正确条目顶在首位，rank 与人工分词口径持平。
 *
 * @author htlb
 */
public final class CjkTokenizer
{
    private CjkTokenizer()
    {
    }

    /**
     * 把自然语言查询串转成全文检索可用的 MATCH 表达式内容。
     *
     * @param q 用户原始输入，允许为 null/空白
     * @return bigram 词条串（空格分隔）；输入为空时返回 ""
     */
    public static String toMatchQuery(String q)
    {
        if (q == null)
        {
            return "";
        }
        String s = q.trim();
        if (s.isEmpty())
        {
            return "";
        }
        StringBuilder sb = new StringBuilder();
        int i = 0;
        int n = s.length();
        while (i < n)
        {
            char c = s.charAt(i);
            if (isCjk(c))
            {
                int j = i;
                while (j < n && isCjk(s.charAt(j)))
                {
                    j++;
                }
                appendCjk(sb, s.substring(i, j));
                i = j;
            }
            else if (isAlnum(c))
            {
                int j = i;
                while (j < n && isAlnum(s.charAt(j)))
                {
                    j++;
                }
                append(sb, s.substring(i, j).toLowerCase(Locale.ROOT));
                i = j;
            }
            else
            {
                // 标点 / 空白 / 其它符号：分隔符，直接跳过
                i++;
            }
        }
        return sb.toString().trim();
    }

    private static void appendCjk(StringBuilder sb, String seg)
    {
        if (seg.length() == 1)
        {
            append(sb, seg);
            return;
        }
        for (int k = 0; k + 1 < seg.length(); k++)
        {
            append(sb, seg.substring(k, k + 2));
        }
    }

    private static void append(StringBuilder sb, String token)
    {
        if (sb.length() > 0)
        {
            sb.append(' ');
        }
        sb.append(token);
    }

    private static boolean isCjk(char c)
    {
        return c >= '\u4e00' && c <= '\u9fff';
    }

    private static boolean isAlnum(char c)
    {
        return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9');
    }
}
