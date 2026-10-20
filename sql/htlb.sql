-- ---------------------------------------------------------------------------
-- HTLB-Platform 知识库业务表（系统表见 ry_20260319.sql / quartz.sql）
-- 数据来源：HowToLiveBetter 仓库 book/*.md 快照，由 tools/import_book.py 生成并导入
-- 导入顺序：先执行 htlf 创建库的 init 脚本，再执行本文件的表结构，再从
-- data/htlb_import.sql 导入条目数据。
-- ---------------------------------------------------------------------------

-- 节（34 个主题节）
drop table if exists htlb_section;
create table htlb_section (
  section_no     int           not null                comment '节号 01..34',
  title          varchar(255)  not null default ''     comment '节名',
  intro          mediumtext                            comment '节导语',
  file_name      varchar(255)  default ''              comment '源文件 book/01-不要早死.md',
  entry_count    int           default 0               comment '条目数',
  commit_hash    varchar(64)   default ''              comment '上游快照 commit',
  synced_at      datetime      null                    comment '同步时间',
  primary key (section_no)
) engine=innodb auto_increment=1 default charset=utf8mb4 comment='知识库-节';

-- 条目
drop table if exists htlb_entry;
create table htlb_entry (
  id             bigint        not null auto_increment comment '自增主键',
  section_no     int           not null                comment '节号',
  section_title  varchar(255)  default ''              comment '节名（冗余，便于列表展示）',
  entry_no       int           not null                comment '条号（节内从 1 开始）',
  entry_key      varchar(32)   not null                comment '稳定键 s{sec}e{no}，上游条号变动时靠它对账',
  title          varchar(1024) not null                comment '条目标题',
  cost_label     varchar(255)  default ''              comment '成本标签原文',
  cost_money     varchar(4)    default ''              comment '成本·钱 0/少/多',
  cost_time      varchar(4)    default ''              comment '成本·时间 少/多',
  cost_will      varchar(4)    default ''              comment '成本·毅力 否/少/多',
  ratio          varchar(4)    default ''              comment '收益量级 大/中/小',
  scope          varchar(16)   default ''              comment '口径：死亡率/时间/金钱/自由（四口径不可比）',
  audience       varchar(255)  default ''              comment '适用人群（上游「人群=」标签，可能为空）',
  cost_text      mediumtext                            comment '成本栏全文',
  plain          mediumtext                            comment '说人话栏全文',
  gain           mediumtext                            comment '收益栏全文（含原始数字）',
  grade          char(1)       default 'C'             comment '证据等级 A/B/C',
  sources        mediumtext                            comment '来源栏全文（文献与链接）',
  note           mediumtext                            comment '备注栏全文（适用人群/争议/例外）',
  is_dispute     tinyint       default 0               comment '1=备注以「争议」开头（上游约定）',
  extra_fields   text                                  comment '未知字段 JSON 兜底',
  commit_hash    varchar(64)   default ''              comment '上游快照 commit',
  synced_at      datetime      null                    comment '同步时间',
  primary key (id),
  unique key uk_sec_entry (section_no, entry_no),
  unique key uk_entry_key (entry_key),
  fulltext index ft_entry (title, plain, gain, note) with parser ngram
) engine=innodb auto_increment=1 default charset=utf8mb4 comment='知识库-条目';
