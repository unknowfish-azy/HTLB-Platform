package com.htlb.knowledge.util;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * 快照正文的「逐字差异」计算：分段（行 / 句）级 diff + 段内字符级高亮。
 *
 * 纯 Java 实现，不引入外部依赖，输出结构可直接被前端渲染：
 * <pre>
 * { mode, truncated, stats:{added,removed,unchanged,modified}, blocks:[
 *     {type:"equal", text},
 *     {type:"del",   text},
 *     {type:"add",   text},
 *     {type:"mod",   segments:[{t:"eq"|"del"|"add", v}]}
 * ] }
 * </pre>
 *
 * 中文正文没有词间空格，且 HTML 抽文后往往是整段长串，因此不能按「词」对齐；
 * 这里按行 + 中英文句末标点切成 200 字以内的片段做 LCS，再对配对的片段做字符级细化，
 * 兼顾可读性与计算量（LCS 单元数超阈值时退化为整段「删除 / 新增」）。
 *
 * @author htlb
 */
public final class TextDiff
{
    /** LCS 动态规划的最大单元数，超出则退化为整段对比 */
    private static final int MAX_LCS_CELLS = 2_000_000;
    /** 单个片段的最大字符数（切分时的硬上限） */
    private static final int MAX_CHUNK_CHARS = 240;
    /** 片段内做字符级细化的最大长度 */
    private static final int MAX_REFINE_CHARS = 1200;
    /** 片段内字符级 LCS 的最大单元数 */
    private static final int MAX_REFINE_CELLS = 400_000;
    /** 单个输出块的最大字符数 */
    private static final int MAX_BLOCK_CHARS = 6000;
    /** 输出的最大块数 */
    private static final int MAX_BLOCKS = 400;
    /** 未变块两端保留的字符数，中间省略 */
    private static final int MAX_EQUAL_EDGE = 240;
    /** 句末标点：中英文都切 */
    private static final String ENDERS = "。！？；!?;";
    private static final int EQ = 0;
    private static final int DEL = 1;
    private static final int ADD = 2;

    private TextDiff()
    {
    }

    /**
     * 计算新旧正文的差异。
     *
     * @param oldText 旧正文（可为空）
     * @param newText 新正文
     */
    public static Map<String, Object> diff(String oldText, String newText)
    {
        List<String> oldChunks = splitChunks(oldText);
        List<String> newChunks = splitChunks(newText);

        int prefix = 0;
        int maxPrefix = Math.min(oldChunks.size(), newChunks.size());
        while (prefix < maxPrefix && oldChunks.get(prefix).equals(newChunks.get(prefix)))
        {
            prefix++;
        }
        int suffix = 0;
        int maxSuffix = Math.min(oldChunks.size(), newChunks.size()) - prefix;
        while (suffix < maxSuffix
                && oldChunks.get(oldChunks.size() - 1 - suffix).equals(newChunks.get(newChunks.size() - 1 - suffix)))
        {
            suffix++;
        }

        List<String> middleOld = oldChunks.subList(prefix, oldChunks.size() - suffix);
        List<String> middleNew = newChunks.subList(prefix, newChunks.size() - suffix);

        boolean coarse = (long) middleOld.size() * middleNew.size() > MAX_LCS_CELLS;
        List<int[]> script = coarse ? null : lcsScript(middleOld, middleNew);

        List<Map<String, Object>> blocks = new ArrayList<>();
        int addedChars = 0;
        int removedChars = 0;
        int unchangedChars = 0;
        int modifiedBlocks = 0;

        int prefixChars = chunkChars(oldChunks, 0, prefix);
        int suffixChars = chunkChars(oldChunks, oldChunks.size() - suffix, oldChunks.size());
        unchangedChars += prefixChars + suffixChars;
        if (prefix > 0)
        {
            blocks.add(equalBlock(join(oldChunks, 0, prefix)));
        }

        if (coarse)
        {
            if (!middleOld.isEmpty())
            {
                blocks.add(delBlock(join(middleOld, 0, middleOld.size())));
                removedChars += chunkChars(middleOld, 0, middleOld.size());
            }
            if (!middleNew.isEmpty())
            {
                blocks.add(addBlock(join(middleNew, 0, middleNew.size())));
                addedChars += chunkChars(middleNew, 0, middleNew.size());
            }
        }
        else if (script != null)
        {
            int index = 0;
            while (index < script.size())
            {
                int code = script.get(index)[0];
                if (code == EQ)
                {
                    int start = index;
                    StringBuilder sb = new StringBuilder();
                    while (index < script.size() && script.get(index)[0] == EQ)
                    {
                        sb.append(middleOld.get(script.get(index)[1]));
                        index++;
                    }
                    String value = sb.toString();
                    unchangedChars += value.length();
                    if (index - start >= 2)
                    {
                        blocks.add(equalBlock(value));
                    }
                }
                else
                {
                    List<String> deleted = new ArrayList<>();
                    List<String> inserted = new ArrayList<>();
                    while (index < script.size() && script.get(index)[0] != EQ)
                    {
                        int[] op = script.get(index);
                        if (op[0] == DEL)
                        {
                            deleted.add(middleOld.get(op[1]));
                            removedChars += middleOld.get(op[1]).length();
                        }
                        else
                        {
                            inserted.add(middleNew.get(op[1]));
                            addedChars += middleNew.get(op[1]).length();
                        }
                        index++;
                    }
                    int pairs = Math.min(deleted.size(), inserted.size());
                    for (int k = 0; k < pairs; k++)
                    {
                        List<Map<String, Object>> segments = refine(deleted.get(k), inserted.get(k));
                        if (segments == null)
                        {
                            blocks.add(delBlock(deleted.get(k)));
                            blocks.add(addBlock(inserted.get(k)));
                        }
                        else
                        {
                            blocks.add(modBlock(segments));
                            modifiedBlocks++;
                        }
                    }
                    if (deleted.size() > pairs)
                    {
                        blocks.add(delBlock(join(deleted, pairs, deleted.size())));
                    }
                    if (inserted.size() > pairs)
                    {
                        blocks.add(addBlock(join(inserted, pairs, inserted.size())));
                    }
                }
            }
        }

        if (suffix > 0)
        {
            blocks.add(equalBlock(join(oldChunks, oldChunks.size() - suffix, oldChunks.size())));
        }

        boolean truncated = false;
        if (blocks.size() > MAX_BLOCKS)
        {
            blocks = new ArrayList<>(blocks.subList(0, MAX_BLOCKS));
            truncated = true;
        }

        Map<String, Object> stats = new LinkedHashMap<>();
        stats.put("added", addedChars);
        stats.put("removed", removedChars);
        stats.put("unchanged", unchangedChars);
        stats.put("modified", modifiedBlocks);

        Map<String, Object> result = new LinkedHashMap<>();
        result.put("mode", coarse ? "coarse" : "segment");
        result.put("truncated", truncated);
        result.put("stats", stats);
        result.put("blocks", blocks);
        return result;
    }

    /** 按行与句末标点切分，并限制单片段长度 */
    static List<String> splitChunks(String text)
    {
        List<String> chunks = new ArrayList<>();
        if (text == null || text.isEmpty())
        {
            return chunks;
        }
        StringBuilder sb = new StringBuilder();
        for (int i = 0; i < text.length(); i++)
        {
            char c = text.charAt(i);
            if (c == '\n')
            {
                flush(chunks, sb);
                continue;
            }
            sb.append(c);
            boolean ender = ENDERS.indexOf(c) >= 0;
            boolean sentenceDot = c == '.' && (i + 1 >= text.length()
                    || Character.isWhitespace(text.charAt(i + 1))) && sb.length() >= 20;
            if (ender || sentenceDot)
            {
                flush(chunks, sb);
            }
            else if (sb.length() >= MAX_CHUNK_CHARS)
            {
                flush(chunks, sb);
            }
        }
        flush(chunks, sb);
        return chunks;
    }

    private static void flush(List<String> chunks, StringBuilder sb)
    {
        String value = sb.toString().trim();
        sb.setLength(0);
        if (!value.isEmpty())
        {
            chunks.add(value);
        }
    }

    /** 片段序列的最小编辑脚本；返回 [op, 索引]，op ∈ {EQ, DEL, ADD} */
    private static List<int[]> lcsScript(List<String> oldChunks, List<String> newChunks)
    {
        int a = oldChunks.size();
        int b = newChunks.size();
        int[][] dp = new int[a + 1][b + 1];
        for (int i = a - 1; i >= 0; i--)
        {
            for (int j = b - 1; j >= 0; j--)
            {
                dp[i][j] = oldChunks.get(i).equals(newChunks.get(j))
                        ? dp[i + 1][j + 1] + 1
                        : Math.max(dp[i + 1][j], dp[i][j + 1]);
            }
        }
        List<int[]> script = new ArrayList<>();
        int i = 0;
        int j = 0;
        while (i < a && j < b)
        {
            if (oldChunks.get(i).equals(newChunks.get(j)))
            {
                script.add(new int[] { EQ, i });
                i++;
                j++;
            }
            else if (dp[i + 1][j] >= dp[i][j + 1])
            {
                script.add(new int[] { DEL, i });
                i++;
            }
            else
            {
                script.add(new int[] { ADD, j });
                j++;
            }
        }
        while (i < a)
        {
            script.add(new int[] { DEL, i++ });
        }
        while (j < b)
        {
            script.add(new int[] { ADD, j++ });
        }
        return script;
    }

    /** 片段内字符级细化；片段过长时返回 null，由调用方退化为整段删除 / 新增 */
    static List<Map<String, Object>> refine(String oldText, String newText)
    {
        int n = oldText.length();
        int m = newText.length();
        if (n == 0 || m == 0)
        {
            return null;
        }
        if (n > MAX_REFINE_CHARS || m > MAX_REFINE_CHARS || (long) n * m > MAX_REFINE_CELLS)
        {
            return null;
        }
        int[][] dp = new int[n + 1][m + 1];
        for (int i = n - 1; i >= 0; i--)
        {
            for (int j = m - 1; j >= 0; j--)
            {
                dp[i][j] = oldText.charAt(i) == newText.charAt(j)
                        ? dp[i + 1][j + 1] + 1
                        : Math.max(dp[i + 1][j], dp[i][j + 1]);
            }
        }
        List<Map<String, Object>> segments = new ArrayList<>();
        StringBuilder buffer = new StringBuilder();
        int mode = -1;
        int i = 0;
        int j = 0;
        while (i < n && j < m)
        {
            int next;
            if (oldText.charAt(i) == newText.charAt(j))
            {
                next = EQ;
            }
            else
            {
                next = dp[i + 1][j] >= dp[i][j + 1] ? DEL : ADD;
            }
            if (next != mode && buffer.length() > 0)
            {
                segments.add(segment(mode, buffer.toString()));
                buffer.setLength(0);
            }
            mode = next;
            if (next == EQ)
            {
                buffer.append(oldText.charAt(i));
                i++;
                j++;
            }
            else if (next == DEL)
            {
                buffer.append(oldText.charAt(i++));
            }
            else
            {
                buffer.append(newText.charAt(j++));
            }
        }
        while (i < n)
        {
            if (mode != DEL && buffer.length() > 0)
            {
                segments.add(segment(mode, buffer.toString()));
                buffer.setLength(0);
            }
            mode = DEL;
            buffer.append(oldText.charAt(i++));
        }
        while (j < m)
        {
            if (mode != ADD && buffer.length() > 0)
            {
                segments.add(segment(mode, buffer.toString()));
                buffer.setLength(0);
            }
            mode = ADD;
            buffer.append(newText.charAt(j++));
        }
        if (buffer.length() > 0)
        {
            segments.add(segment(mode, buffer.toString()));
        }
        return segments;
    }

    private static Map<String, Object> segment(int mode, String value)
    {
        Map<String, Object> segment = new LinkedHashMap<>();
        segment.put("t", mode == EQ ? "eq" : mode == DEL ? "del" : "add");
        segment.put("v", value);
        return segment;
    }

    private static Map<String, Object> equalBlock(String text)
    {
        Map<String, Object> block = new LinkedHashMap<>();
        block.put("type", "equal");
        if (text.length() > MAX_EQUAL_EDGE * 2 + 40)
        {
            int omitted = text.length() - MAX_EQUAL_EDGE * 2;
            block.put("text", text.substring(0, MAX_EQUAL_EDGE)
                    + "\n…（省略 " + omitted + " 字未变）…\n"
                    + text.substring(text.length() - MAX_EQUAL_EDGE));
        }
        else
        {
            block.put("text", text);
        }
        return block;
    }

    private static Map<String, Object> delBlock(String text)
    {
        Map<String, Object> block = new LinkedHashMap<>();
        block.put("type", "del");
        block.put("text", HtmlText.excerpt(text, MAX_BLOCK_CHARS));
        return block;
    }

    private static Map<String, Object> addBlock(String text)
    {
        Map<String, Object> block = new LinkedHashMap<>();
        block.put("type", "add");
        block.put("text", HtmlText.excerpt(text, MAX_BLOCK_CHARS));
        return block;
    }

    private static Map<String, Object> modBlock(List<Map<String, Object>> segments)
    {
        Map<String, Object> block = new LinkedHashMap<>();
        block.put("type", "mod");
        block.put("segments", segments);
        return block;
    }

    private static String join(List<String> chunks, int from, int to)
    {
        StringBuilder sb = new StringBuilder();
        for (int i = from; i < to && i < chunks.size(); i++)
        {
            if (sb.length() > 0)
            {
                sb.append('\n');
            }
            sb.append(chunks.get(i));
        }
        return sb.toString();
    }

    private static int chunkChars(List<String> chunks, int from, int to)
    {
        int total = 0;
        for (int i = from; i < to && i < chunks.size(); i++)
        {
            total += chunks.get(i).length();
        }
        return total;
    }
}
