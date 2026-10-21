-- ---------------------------------------------------------------------------
-- HTLB-Platform P0：证据来源、决策记录、算账规则、时效雷达
-- 对应桌面调研报告《HTLB-GitHub框架调研》第 3/4/5/6 节
-- 执行：mysql -uroot -ppassword --default-character-set=utf8mb4 htlb_platform < sql/htlb_p0.sql
-- ---------------------------------------------------------------------------

-- 来源登记：把条目 sources 文本里的 URL 升级为实体
create table if not exists htlb_source (
  id              bigint        not null auto_increment comment '来源主键',
  url             varchar(2000) not null                comment '原始链接',
  url_hash        char(64)      not null                comment 'URL 规范化后的 SHA-256，用于去重',
  domain          varchar(255)  default ''              comment '域名',
  title           varchar(1000) default ''              comment '来源标题（从引用文字提取）',
  publisher       varchar(255)  default ''              comment '发布机构（NHTSA/WHO/国家统计局等）',
  doc_type        varchar(32)   default 'other'         comment 'gov/who/academic/data/other',
  jurisdiction    varchar(32)   default 'other'         comment 'CN/US/INTL/other',
  check_freq_days int           default 30              comment '抓取频率（天）',
  ttl_days        int           default 365             comment '证据有效期（天）',
  status          varchar(16)   default 'registered'    comment 'registered/active/paused/error',
  radar_enabled   tinyint       default 0               comment '1=纳入过期雷达',
  last_checked_at datetime      null                    comment '最后抓取时间',
  last_http_status int          null                    comment '最后 HTTP 状态码',
  last_hash       char(64)      default ''              comment '最后一次内容哈希',
  entry_count     int           default 0               comment '引用该来源的条目数',
  created_at      datetime      default current_timestamp,
  updated_at      datetime      default current_timestamp on update current_timestamp,
  primary key (id),
  unique key uk_source_hash (url_hash),
  key idx_source_status (status, radar_enabled),
  key idx_source_domain (domain)
) engine=innodb default charset=utf8mb4 comment='HTLB-来源登记';

-- 条目-来源：引文、定位、有效期、核验状态
create table if not exists htlb_entry_source (
  id             bigint      not null auto_increment,
  entry_id       bigint      not null                comment 'htlb_entry.id',
  entry_key      varchar(32) not null                comment 's01e01',
  source_id      bigint      not null                comment 'htlb_source.id',
  citation_text  text                                comment '引用原文（不含 URL 的文献描述）',
  quote          text                                comment '引号内的原文摘录，用于逐字核验',
  locator        varchar(255) default ''             comment '段落/页码/图号等定位',
  effective_date date        null                    comment '来源生效日期',
  expires_at     date        null                    comment '来源有效期',
  verify_status  varchar(16) default 'unverified'    comment 'unverified/verified/reachable/broken',
  verified_at    datetime    null                    comment '最后核验时间',
  snapshot_id    bigint      null                    comment '核验时的快照 id',
  created_at     datetime    default current_timestamp,
  primary key (id),
  unique key uk_entry_source (entry_id, source_id),
  key idx_es_entry (entry_key),
  key idx_es_source (source_id),
  key idx_es_status (verify_status)
) engine=innodb default charset=utf8mb4 comment='HTLB-条目来源关联';

-- 抓取快照
create table if not exists htlb_source_snapshot (
  id            bigint       not null auto_increment,
  source_id     bigint       not null,
  fetched_at    datetime     default current_timestamp,
  http_status   int          null,
  content_hash  char(64)     default '',
  text_length   int          default 0,
  text_excerpt  mediumtext,
  text_body     mediumtext                          comment '分段规范化正文（逐字 diff 的对比基线，截断至 30 万字符）',
  diff_summary  varchar(1000) default '',
  error_msg     varchar(500) default '',
  primary key (id),
  key idx_snapshot_source (source_id, id)
) engine=innodb default charset=utf8mb4 comment='HTLB-来源抓取快照';

-- 变更事件（过期雷达的待复核队列）
create table if not exists htlb_change_event (
  id                 bigint       not null auto_increment,
  source_id          bigint       not null,
  old_snapshot_id    bigint       null,
  new_snapshot_id    bigint       null,
  severity           varchar(16)  default 'medium'   comment 'high/medium/low',
  summary            varchar(1500) default '',
  affected_entry_keys text,
  status             varchar(16)  default 'pending'  comment 'pending/confirmed/dismissed',
  note               varchar(500) default '',
  reviewed_by        varchar(64)  default '',
  reviewed_at        datetime     null,
  created_at         datetime     default current_timestamp,
  primary key (id),
  key idx_change_status (status, id),
  key idx_change_source (source_id)
) engine=innodb default charset=utf8mb4 comment='HTLB-来源变更事件';

-- 决策记录
create table if not exists htlb_decision (
  id               bigint       not null auto_increment,
  anon_id          varchar(64)  not null                comment '匿名标识（前端生成，服务端按此隔离）',
  question         varchar(1000) not null               comment '要决定的问题',
  context_text     text                                 comment '背景/约束',
  chosen_option    varchar(500) default ''              comment '选定的选项',
  expected_cost    decimal(18,2) null                   comment '预期成本（用户口径，可空）',
  expected_benefit decimal(18,2) null                   comment '预期收益（用户口径，可空）',
  confidence       int          default 50              comment '信心 0-100',
  review_at        date         null                    comment '复盘日期',
  status           varchar(16)  default 'open'          comment 'open/reviewed/cancelled',
  created_at       datetime     default current_timestamp,
  updated_at       datetime     default current_timestamp on update current_timestamp,
  primary key (id),
  key idx_decision_anon (anon_id, id)
) engine=innodb default charset=utf8mb4 comment='HTLB-决策记录';

create table if not exists htlb_decision_option (
  id          bigint       not null auto_increment,
  decision_id bigint       not null,
  label       varchar(500) default '',
  cost_text   varchar(500) default '',
  benefit_text varchar(500) default '',
  sort_no     int          default 0,
  primary key (id),
  key idx_option_decision (decision_id)
) engine=innodb default charset=utf8mb4 comment='HTLB-决策选项';

create table if not exists htlb_decision_evidence (
  id          bigint      not null auto_increment,
  decision_id bigint      not null,
  entry_id    bigint      null,
  entry_key   varchar(32) not null,
  stance      varchar(16) default 'support' comment 'support/against/neutral',
  weight      int         default 0         comment '用户认为的重要度 0-100',
  note        varchar(500) default '',
  primary key (id),
  unique key uk_decision_entry (decision_id, entry_key),
  key idx_de_decision (decision_id)
) engine=innodb default charset=utf8mb4 comment='HTLB-决策证据';

create table if not exists htlb_decision_review (
  id             bigint      not null auto_increment,
  decision_id    bigint      not null,
  actual_cost    decimal(18,2) null,
  actual_benefit decimal(18,2) null,
  outcome        varchar(32) default '' comment 'better/as_expected/worse/mixed',
  satisfaction   int         default 50 comment '满意度 0-100',
  note           varchar(1000) default '',
  reviewed_at    datetime    default current_timestamp,
  primary key (id),
  unique key uk_review_decision (decision_id)
) engine=innodb default charset=utf8mb4 comment='HTLB-决策复盘';

-- 规则即代码：算账规则与参数（带生效区间）
create table if not exists htlb_rule (
  id            bigint       not null auto_increment,
  rule_key      varchar(64)  not null,
  name          varchar(255) not null,
  jurisdiction  varchar(64)  default 'CN',
  effective_from date        null,
  effective_to   date        null,
  formula       text,
  source_title  varchar(500) default '',
  source_url    varchar(2000) default '',
  disclaimer    varchar(1000) default '',
  version       varchar(32)  default 'v1',
  status        varchar(16)  default 'active',
  primary key (id),
  unique key uk_rule_key (rule_key)
) engine=innodb default charset=utf8mb4 comment='HTLB-算账规则';

create table if not exists htlb_rule_param (
  id             bigint      not null auto_increment,
  rule_key       varchar(64) not null,
  param_key      varchar(64) not null,
  param_value    varchar(64) not null,
  unit           varchar(32) default '',
  effective_from date        null,
  effective_to   date        null,
  source_url     varchar(2000) default '',
  note           varchar(500) default '',
  primary key (id),
  unique key uk_rule_param (rule_key, param_key, effective_from)
) engine=innodb default charset=utf8mb4 comment='HTLB-算账参数';

create table if not exists htlb_calc_record (
  id          bigint      not null auto_increment,
  rule_key    varchar(64) not null,
  inputs_json text,
  result_json text,
  trace_json  text,
  created_at  datetime    default current_timestamp,
  primary key (id),
  key idx_calc_rule (rule_key, id)
) engine=innodb default charset=utf8mb4 comment='HTLB-算账记录';

-- ---------------------------------------------------------------------------
-- 规则种子数据（P0 先做 3 个；参数带生效日期）
-- 说明：深链多已失效，统一指向「国家法律法规数据库」，标题中给出法律与条文。
-- ---------------------------------------------------------------------------

delete from htlb_rule_param;
delete from htlb_rule;

insert ignore into htlb_rule (rule_key, name, jurisdiction, effective_from, formula, source_title, source_url, disclaimer, version) values
('severance_cn', '经济补偿金（N / N+1）', 'CN', '2008-01-01',
 'N = 工作年限折算：每满 1 年计 1；6 个月以上不满 1 年计 1；不满 6 个月计 0.5。月工资高于用人单位所在直辖市、设区的市级人民政府公布的本地区上年度职工月平均工资 3 倍的，按 3 倍封顶，且年限最高 12 年。N+1 = 经济补偿 + 1 个月代通知金（未提前 30 日书面通知时）。',
 '《中华人民共和国劳动合同法》第四十条、第四十七条',
 'https://flk.npc.gov.cn/',
 '结果基于公开法条与用户输入推算，不构成法律意见；经济补偿的基数、封顶口径与特殊情形（医疗期、工伤、协商解除等）以当地最新规定和裁判口径为准。',
 'v1'),
('work_injury_cn', '一次性伤残补助金（1–10 级）', 'CN', '2011-01-01',
 '一次性伤残补助金 = 本人工资 × 对应月数。月数：一级 27、二级 25、三级 23、四级 21、五级 18、六级 16、七级 13、八级 11、九级 9、十级 7。',
 '《工伤保险条例》第三十五条、第三十六条、第三十七条',
 'https://flk.npc.gov.cn/',
 '结果仅为一次性伤残补助金的简单估算；本人工资口径、上下限、其他待遇（伤残津贴、一次性工伤医疗补助金/伤残就业补助金等）与地方标准有关，请以当地社保经办机构和最新规定为准。',
 'v1'),
('rent_deposit_cn', '租房押金 / 违约金参考', 'CN', '2021-01-01',
 '押金退还 = 押金 − 欠租 − 损坏赔偿 − 违约金。约定的违约金超过实际损失 30% 的部分，法院或仲裁机构可能认定“过分高于损失”并酌减。',
 '《中华人民共和国民法典》第五百八十五条',
 'https://flk.npc.gov.cn/',
 '押金与违约金的处理需要看合同约定、实际损失和证据，各地裁判口径不同；本结果为参考口径，不构成法律意见。',
 'v1');

insert ignore into htlb_rule_param (rule_key, param_key, param_value, unit, effective_from, source_url, note) values
('severance_cn', 'cap_multiplier', '3', '倍', '2008-01-01', 'https://flk.npc.gov.cn/', '月工资高于当地上年度职工月平均工资的倍数上限'),
('severance_cn', 'cap_years', '12', '年', '2008-01-01', 'https://flk.npc.gov.cn/', '适用 3 倍封顶时，补偿年限最高 12 年'),
('severance_cn', 'half_year_months', '6', '月', '2008-01-01', 'https://flk.npc.gov.cn/', '满 6 个月不满 1 年按 1 年计'),
('work_injury_cn', 'months_1', '27', '月', '2011-01-01', 'https://flk.npc.gov.cn/', '一级伤残'),
('work_injury_cn', 'months_2', '25', '月', '2011-01-01', 'https://flk.npc.gov.cn/', '二级伤残'),
('work_injury_cn', 'months_3', '23', '月', '2011-01-01', 'https://flk.npc.gov.cn/', '三级伤残'),
('work_injury_cn', 'months_4', '21', '月', '2011-01-01', 'https://flk.npc.gov.cn/', '四级伤残'),
('work_injury_cn', 'months_5', '18', '月', '2011-01-01', 'https://flk.npc.gov.cn/', '五级伤残'),
('work_injury_cn', 'months_6', '16', '月', '2011-01-01', 'https://flk.npc.gov.cn/', '六级伤残'),
('work_injury_cn', 'months_7', '13', '月', '2011-01-01', 'https://flk.npc.gov.cn/', '七级伤残'),
('work_injury_cn', 'months_8', '11', '月', '2011-01-01', 'https://flk.npc.gov.cn/', '八级伤残'),
('work_injury_cn', 'months_9', '9', '月', '2011-01-01', 'https://flk.npc.gov.cn/', '九级伤残'),
('work_injury_cn', 'months_10', '7', '月', '2011-01-01', 'https://flk.npc.gov.cn/', '十级伤残'),
('rent_deposit_cn', 'penalty_over_loss_pct', '30', '%', '2021-01-01', 'https://flk.npc.gov.cn/', '违约金超过实际损失 30% 可能被酌减（参考口径）');
