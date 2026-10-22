package com.htlb.knowledge.job;

import java.util.Map;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;
import com.htlb.knowledge.service.IRadarService;

/**
 * 时效雷达定时任务：默认每天 04:30 检查到期来源。
 *
 * 单轮上限由 htlb.radar.max-per-run 决定（原为硬编码 5）。20 个启用源按各自
 * check_freq_days 排队，一轮跑完的周期从 4 天缩到 1 天；同一站点仍然串行抓取，
 * 不会给政府站点造成并发压力。
 *
 * @author htlb
 */
@Component
public class RadarCheckJob
{
    private static final Logger log = LoggerFactory.getLogger(RadarCheckJob.class);

    @Autowired
    private IRadarService radarService;

    @Value("${htlb.radar.max-per-run:20}")
    private int maxPerRun;

    @Scheduled(cron = "${htlb.radar.cron:0 30 4 * * ?}")
    public void run()
    {
        try
        {
            Map<String, Object> summary = radarService.checkDueSources(maxPerRun);
            log.info("时效雷达完成：{}", summary);
        }
        catch (Exception e)
        {
            log.warn("时效雷达定时任务失败：{}", e.getMessage());
        }
    }
}
