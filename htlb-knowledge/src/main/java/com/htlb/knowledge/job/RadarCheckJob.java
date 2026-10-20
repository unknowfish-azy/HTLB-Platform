package com.htlb.knowledge.job;

import java.util.Map;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;
import com.htlb.knowledge.service.IRadarService;

/**
 * 时效雷达定时任务：默认每天 04:30 检查最多 5 个到期来源。
 *
 * 不抓全量：20 个来源按各自 check_freq_days 排队，避免对政府站点造成压力。
 *
 * @author htlb
 */
@Component
public class RadarCheckJob
{
    private static final Logger log = LoggerFactory.getLogger(RadarCheckJob.class);

    @Autowired
    private IRadarService radarService;

    @Scheduled(cron = "${htlb.radar.cron:0 30 4 * * ?}")
    public void run()
    {
        try
        {
            Map<String, Object> summary = radarService.checkDueSources(5);
            log.info("时效雷达完成：{}", summary);
        }
        catch (Exception e)
        {
            log.warn("时效雷达定时任务失败：{}", e.getMessage());
        }
    }
}
