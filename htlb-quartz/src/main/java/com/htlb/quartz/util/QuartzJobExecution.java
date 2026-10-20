package com.htlb.quartz.util;

import org.quartz.JobExecutionContext;
import com.htlb.quartz.domain.SysJob;

/**
 * 定时任务处理（允许并发执行）
 * 
 * @author htlb
 *
 */
public class QuartzJobExecution extends AbstractQuartzJob
{
    @Override
    protected void doExecute(JobExecutionContext context, SysJob sysJob) throws Exception
    {
        JobInvokeUtil.invokeMethod(sysJob);
    }
}
