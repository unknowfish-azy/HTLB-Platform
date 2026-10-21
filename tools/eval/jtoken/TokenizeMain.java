import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Paths;
import java.util.ArrayList;
import java.util.List;

import com.htlb.knowledge.util.CjkTokenizer;

/**
 * 等价性验证辅助类：把生产代码 CjkTokenizer.toMatchQuery() 的真实输出
 * 逐行落盘，交给 Python 探针打真实 API，验证「改造上线后的实际指标」。
 *
 * 输入：stdin，每行一条用户原始查询（UTF-8）
 * 输出：参数指定的文件，每行一条 MATCH 表达式内容（UTF-8）
 * 用法：java TokenizeMain <outFile>
 */
public class TokenizeMain
{
    public static void main(String[] args) throws Exception
    {
        if (args.length < 1)
        {
            System.err.println("usage: java TokenizeMain <outFile>");
            System.exit(2);
        }
        List<String> out = new ArrayList<>();
        try (BufferedReader br = new BufferedReader(
                new InputStreamReader(System.in, StandardCharsets.UTF_8)))
        {
            String line;
            while ((line = br.readLine()) != null)
            {
                if (!line.isEmpty())
                {
                    out.add(CjkTokenizer.toMatchQuery(line));
                }
            }
        }
        Files.write(Paths.get(args[0]), out, StandardCharsets.UTF_8);
        System.err.println("tokenized " + out.size() + " lines -> " + args[0]);
    }
}
