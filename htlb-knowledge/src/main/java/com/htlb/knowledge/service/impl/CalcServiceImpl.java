package com.htlb.knowledge.service.impl;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.stereotype.Service;
import org.springframework.util.StringUtils;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.htlb.knowledge.domain.HtlbRule;
import com.htlb.knowledge.domain.HtlbRuleParam;
import com.htlb.knowledge.mapper.HtlbCalcMapper;
import com.htlb.knowledge.service.ICalcService;

/**
 * 算账器服务实现。
 *
 * 设计原则：公式在 Java 里，参数在 htlb_rule_param 里且带生效日期；
 * 每次计算都返回可复核的 trace，并落一条 htlb_calc_record（失败不影响返回）。
 *
 * @author htlb
 */
@Service
public class CalcServiceImpl implements ICalcService
{
    private static final Logger log = LoggerFactory.getLogger(CalcServiceImpl.class);
    private static final BigDecimal[] INJURY_MONTHS = {
            null,
            new BigDecimal("27"), new BigDecimal("25"), new BigDecimal("23"), new BigDecimal("21"),
            new BigDecimal("18"), new BigDecimal("16"), new BigDecimal("13"), new BigDecimal("11"),
            new BigDecimal("9"), new BigDecimal("7")
    };

    @Autowired
    private HtlbCalcMapper mapper;

    private final ObjectMapper objectMapper = new ObjectMapper();

    @Override
    public List<HtlbRule> listRules()
    {
        List<HtlbRule> rules = mapper.selectRules("active");
        String today = LocalDate.now().toString();
        for (HtlbRule rule : rules)
        {
            rule.setParams(mapper.selectParams(rule.getRuleKey(), today));
        }
        return rules;
    }

    @Override
    public HtlbRule getRule(String ruleKey)
    {
        HtlbRule rule = mapper.selectRule(ruleKey);
        if (rule == null || !"active".equals(rule.getStatus()))
        {
            throw new IllegalArgumentException("规则不存在或未启用：" + ruleKey);
        }
        rule.setParams(mapper.selectParams(ruleKey, LocalDate.now().toString()));
        return rule;
    }

    @Override
    public Map<String, Object> calculate(String ruleKey, Map<String, Object> inputs)
    {
        HtlbRule rule = getRule(ruleKey);
        if (inputs == null)
        {
            inputs = new HashMap<>();
        }
        Map<String, BigDecimal> params = new HashMap<>();
        for (HtlbRuleParam p : rule.getParams())
        {
            params.put(p.getParamKey(), decimalOf(p.getParamValue(), p.getParamKey()));
        }

        Map<String, Object> result = new LinkedHashMap<>();
        List<String> trace = new ArrayList<>();
        switch (ruleKey)
        {
            case "severance_cn":
                calcSeverance(inputs, params, result, trace);
                break;
            case "work_injury_cn":
                calcWorkInjury(inputs, params, result, trace);
                break;
            case "rent_deposit_cn":
                calcRentDeposit(inputs, params, result, trace);
                break;
            default:
                throw new IllegalArgumentException("暂不支持该算账规则：" + ruleKey);
        }

        Map<String, Object> response = new LinkedHashMap<>();
        response.put("ruleKey", rule.getRuleKey());
        response.put("ruleName", rule.getName());
        response.put("jurisdiction", rule.getJurisdiction());
        response.put("computedAt", LocalDate.now().toString());
        response.put("inputs", inputs);
        response.put("result", result);
        response.put("trace", trace);
        response.put("formula", rule.getFormula());
        response.put("sourceTitle", rule.getSourceTitle());
        response.put("sourceUrl", rule.getSourceUrl());
        response.put("disclaimer", rule.getDisclaimer());

        try
        {
            mapper.insertCalcRecord(ruleKey,
                    objectMapper.writeValueAsString(inputs),
                    objectMapper.writeValueAsString(result),
                    objectMapper.writeValueAsString(trace));
        }
        catch (Exception e)
        {
            log.warn("保存算账记录失败（不影响结果）：{}", e.getMessage());
        }
        return response;
    }

    private void calcSeverance(Map<String, Object> in, Map<String, BigDecimal> params,
            Map<String, Object> result, List<String> trace)
    {
        BigDecimal wage = requiredNonNegative(in, "monthlyWage", "月工资");
        if (wage.signum() == 0)
        {
            throw new IllegalArgumentException("月工资必须大于 0");
        }
        int years = intOf(in, "years", 0);
        int months = intOf(in, "months", 0);
        if (years < 0 || months < 0 || months > 11)
        {
            throw new IllegalArgumentException("工作年限必须为非负数，月份需在 0-11 之间");
        }

        BigDecimal rawN = BigDecimal.valueOf(years);
        if (months >= 6)
        {
            rawN = rawN.add(BigDecimal.ONE);
        }
        else if (months > 0)
        {
            rawN = rawN.add(new BigDecimal("0.5"));
        }
        if (rawN.signum() == 0)
        {
            throw new IllegalArgumentException("工作年限不能为 0");
        }

        BigDecimal capMultiplier = params.getOrDefault("cap_multiplier", new BigDecimal("3"));
        BigDecimal capYears = params.getOrDefault("cap_years", new BigDecimal("12"));
        BigDecimal localAvg = optionalNonNegative(in, "localAvgWage", "当地上年度职工月平均工资");
        BigDecimal baseWage = wage;
        BigDecimal usedN = rawN;
        BigDecimal capBase = null;
        boolean capApplied = false;
        if (localAvg != null && localAvg.signum() > 0)
        {
            capBase = localAvg.multiply(capMultiplier).setScale(2, RoundingMode.HALF_UP);
            if (wage.compareTo(capBase) > 0)
            {
                baseWage = capBase;
                capApplied = true;
                if (usedN.compareTo(capYears) > 0)
                {
                    usedN = capYears;
                }
            }
        }

        BigDecimal severance = baseWage.multiply(usedN).setScale(2, RoundingMode.HALF_UP);
        boolean noticePay = boolOf(in, "noticePay", false);
        BigDecimal notice = noticePay ? wage.setScale(2, RoundingMode.HALF_UP) : BigDecimal.ZERO.setScale(2);
        BigDecimal total = severance.add(notice).setScale(2, RoundingMode.HALF_UP);

        result.put("label", noticePay ? "N+1" : "N");
        result.put("rawYears", rawN);
        result.put("usedYears", usedN);
        result.put("monthlyWage", wage.setScale(2, RoundingMode.HALF_UP));
        result.put("baseWage", baseWage.setScale(2, RoundingMode.HALF_UP));
        result.put("capApplied", capApplied);
        result.put("capBaseWage", capBase);
        result.put("severance", severance);
        result.put("noticePay", notice);
        result.put("total", total);

        trace.add("工作年限折算：满 " + years + " 年 + " + months + " 个月 → N = " + rawN.stripTrailingZeros().toPlainString());
        if (capApplied)
        {
            trace.add("月工资 " + wage.toPlainString() + " > 当地月平均工资 × " + capMultiplier.stripTrailingZeros().toPlainString()
                    + " = " + capBase.toPlainString() + "，按封顶基数计算；年限按 " + capYears.stripTrailingZeros().toPlainString() + " 年封顶。");
        }
        else if (localAvg != null && localAvg.signum() > 0)
        {
            trace.add("月工资未超过当地上年度职工月平均工资 × " + capMultiplier.stripTrailingZeros().toPlainString()
                    + "（" + capBase.toPlainString() + "），未触发封顶。");
        }
        else
        {
            trace.add("未填写当地上年度职工月平均工资，未应用 3 倍封顶；如适用请补充后重算。");
        }
        trace.add("经济补偿 = 基数 " + baseWage.setScale(2, RoundingMode.HALF_UP).toPlainString()
                + " × 年限 " + usedN.stripTrailingZeros().toPlainString()
                + " = " + severance.toPlainString() + " 元。");
        if (noticePay)
        {
            trace.add("未提前 30 日书面通知，另计 1 个月代通知金 " + notice.toPlainString() + " 元（按当前月工资）。");
        }
    }

    private void calcWorkInjury(Map<String, Object> in, Map<String, BigDecimal> params,
            Map<String, Object> result, List<String> trace)
    {
        int grade = intOf(in, "grade", 0);
        if (grade < 1 || grade > 10)
        {
            throw new IllegalArgumentException("伤残等级必须是 1-10 级");
        }
        BigDecimal wage = requiredNonNegative(in, "monthlyWage", "本人工资");
        if (wage.signum() == 0)
        {
            throw new IllegalArgumentException("本人工资必须大于 0");
        }
        BigDecimal months = params.get("months_" + grade);
        if (months == null)
        {
            months = INJURY_MONTHS[grade];
        }
        BigDecimal amount = wage.multiply(months).setScale(2, RoundingMode.HALF_UP);
        result.put("grade", grade);
        result.put("months", months);
        result.put("monthlyWage", wage.setScale(2, RoundingMode.HALF_UP));
        result.put("amount", amount);
        trace.add("伤残等级 " + grade + " 级，对应 " + months.stripTrailingZeros().toPlainString() + " 个月本人工资。");
        trace.add("一次性伤残补助金 = " + wage.setScale(2, RoundingMode.HALF_UP).toPlainString()
                + " × " + months.stripTrailingZeros().toPlainString()
                + " = " + amount.toPlainString() + " 元。");
        trace.add("本人工资通常指工伤职工因工作遭受事故伤害或患职业病前 12 个月平均月缴费工资；上下限按当地规定。");
    }

    private void calcRentDeposit(Map<String, Object> in, Map<String, BigDecimal> params,
            Map<String, Object> result, List<String> trace)
    {
        BigDecimal deposit = requiredNonNegative(in, "deposit", "押金");
        BigDecimal unpaid = optionalNonNegative(in, "unpaidRent", "欠租");
        BigDecimal damages = optionalNonNegative(in, "damages", "损坏赔偿");
        BigDecimal penalty = optionalNonNegative(in, "contractPenalty", "合同违约金");
        BigDecimal actualLoss = optionalNonNegative(in, "actualLoss", "实际损失");
        BigDecimal loss = actualLoss != null && actualLoss.signum() > 0
                ? actualLoss : unpaid.add(damages);
        BigDecimal rawRefund = deposit.subtract(unpaid).subtract(damages).subtract(penalty)
                .setScale(2, RoundingMode.HALF_UP);
        BigDecimal pct = params.getOrDefault("penalty_over_loss_pct", new BigDecimal("30"));
        BigDecimal maxPenalty = null;
        BigDecimal adjustedPenalty = penalty;
        BigDecimal adjustedRefund = rawRefund;
        boolean penaltyReduced = false;
        if (loss.signum() > 0)
        {
            maxPenalty = loss.multiply(BigDecimal.ONE.add(pct.divide(new BigDecimal("100"), 6, RoundingMode.HALF_UP)))
                    .setScale(2, RoundingMode.HALF_UP);
            if (penalty.compareTo(maxPenalty) > 0)
            {
                adjustedPenalty = maxPenalty;
                penaltyReduced = true;
                adjustedRefund = deposit.subtract(unpaid).subtract(damages).subtract(adjustedPenalty)
                        .setScale(2, RoundingMode.HALF_UP);
            }
        }
        result.put("deposit", deposit.setScale(2, RoundingMode.HALF_UP));
        result.put("unpaidRent", unpaid.setScale(2, RoundingMode.HALF_UP));
        result.put("damages", damages.setScale(2, RoundingMode.HALF_UP));
        result.put("contractPenalty", penalty.setScale(2, RoundingMode.HALF_UP));
        result.put("actualLoss", loss.setScale(2, RoundingMode.HALF_UP));
        result.put("maxReferencePenalty", maxPenalty);
        result.put("adjustedPenalty", adjustedPenalty.setScale(2, RoundingMode.HALF_UP));
        result.put("penaltyReduced", penaltyReduced);
        result.put("rawRefund", rawRefund);
        result.put("refund", adjustedRefund);
        trace.add("押金退还（按合同直接算）= " + deposit.toPlainString() + " − 欠租 " + unpaid.toPlainString()
                + " − 损坏 " + damages.toPlainString() + " − 违约金 " + penalty.toPlainString()
                + " = " + rawRefund.toPlainString() + " 元。");
        if (loss.signum() > 0)
        {
            trace.add("实际损失按 " + loss.setScale(2, RoundingMode.HALF_UP).toPlainString()
                    + " 元计；违约金参考上限 = 实际损失 × (1 + " + pct.stripTrailingZeros().toPlainString()
                    + "%) = " + maxPenalty.toPlainString() + " 元。");
            if (penaltyReduced)
            {
                trace.add("合同违约金超过参考上限，按上限酌减后，押金退还 = " + adjustedRefund.toPlainString() + " 元。");
            }
            else
            {
                trace.add("合同违约金未超过参考上限，无需酌减。");
            }
        }
        else
        {
            trace.add("未填写实际损失，且没有欠租/损坏金额，无法判断违约金是否过高；建议补充损失证据。");
        }
    }

    private static BigDecimal requiredNonNegative(Map<String, Object> in, String key, String label)
    {
        BigDecimal value = optionalNonNegative(in, key, label);
        if (value == null)
        {
            throw new IllegalArgumentException("请填写" + label);
        }
        return value;
    }

    private static BigDecimal optionalNonNegative(Map<String, Object> in, String key, String label)
    {
        Object raw = in.get(key);
        if (raw == null || !StringUtils.hasText(String.valueOf(raw)))
        {
            return BigDecimal.ZERO;
        }
        BigDecimal value = decimalOf(raw, label);
        if (value.signum() < 0)
        {
            throw new IllegalArgumentException(label + "不能为负数");
        }
        return value;
    }

    private static BigDecimal decimalOf(Object raw, String label)
    {
        if (raw == null)
        {
            return BigDecimal.ZERO;
        }
        try
        {
            return new BigDecimal(String.valueOf(raw).replace(",", "").trim());
        }
        catch (NumberFormatException e)
        {
            throw new IllegalArgumentException(label + "必须是数字");
        }
    }

    private static int intOf(Map<String, Object> in, String key, int fallback)
    {
        Object raw = in.get(key);
        if (raw == null || !StringUtils.hasText(String.valueOf(raw)))
        {
            return fallback;
        }
        try
        {
            return new BigDecimal(String.valueOf(raw).trim()).intValue();
        }
        catch (NumberFormatException e)
        {
            throw new IllegalArgumentException(key + "必须是整数");
        }
    }

    private static boolean boolOf(Map<String, Object> in, String key, boolean fallback)
    {
        Object raw = in.get(key);
        if (raw == null)
        {
            return fallback;
        }
        if (raw instanceof Boolean)
        {
            return (Boolean) raw;
        }
        return "true".equalsIgnoreCase(String.valueOf(raw)) || "1".equals(String.valueOf(raw));
    }
}
