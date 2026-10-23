package com.htlb;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.jdbc.autoconfigure.DataSourceAutoConfiguration;
import org.springframework.scheduling.annotation.EnableScheduling;
import org.mybatis.spring.annotation.MapperScan;

/**
 * 启动程序
 * 
 * @author htlb
 */
@EnableScheduling
// framework 模块已随若依骨架删除，mapper 扫描登记到主类
@MapperScan("com.htlb.**.mapper")
@SpringBootApplication(exclude = { DataSourceAutoConfiguration.class })
public class HtlbApplication
{
    public static void main(String[] args)
    {
        SpringApplication.run(HtlbApplication.class, args);
        System.out.println("(♥◠‿◠)ﾉﾞ  HTLB启动成功   ლ(´ڡ`ლ)ﾞ  \n" +
                " .-------.       ____     __        \n" +
                " |  _ _   \\      \\   \\   /  /    \n" +
                " | ( ' )  |       \\  _. /  '       \n" +
                " |(_ o _) /        _( )_ .'         \n" +
                " | (_,_).' __  ___(_ o _)'          \n" +
                " |  |\\ \\  |  ||   |(_,_)'         \n" +
                " |  | \\ `'   /|   `-'  /           \n" +
                " |  |  \\    /  \\      /           \n" +
                " ''-'   `'-'    `-..-'              ");
    }
}