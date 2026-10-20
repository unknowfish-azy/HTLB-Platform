package com.htlb.knowledge.service;

import java.util.List;
import java.util.Map;
import com.htlb.knowledge.domain.HtlbRule;

/**
 * 算账器服务。
 *
 * @author htlb
 */
public interface ICalcService
{
    List<HtlbRule> listRules();

    HtlbRule getRule(String ruleKey);

    Map<String, Object> calculate(String ruleKey, Map<String, Object> inputs);
}
