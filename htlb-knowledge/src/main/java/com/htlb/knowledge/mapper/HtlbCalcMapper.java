package com.htlb.knowledge.mapper;

import java.util.List;
import org.apache.ibatis.annotations.Param;
import com.htlb.knowledge.domain.HtlbRule;
import com.htlb.knowledge.domain.HtlbRuleParam;

/**
 * 算账规则与参数 Mapper。
 *
 * @author htlb
 */
public interface HtlbCalcMapper
{
    List<HtlbRule> selectRules(@Param("status") String status);

    HtlbRule selectRule(@Param("ruleKey") String ruleKey);

    List<HtlbRuleParam> selectParams(@Param("ruleKey") String ruleKey, @Param("at") String at);

    int insertCalcRecord(@Param("ruleKey") String ruleKey,
            @Param("inputsJson") String inputsJson,
            @Param("resultJson") String resultJson,
            @Param("traceJson") String traceJson);
}
