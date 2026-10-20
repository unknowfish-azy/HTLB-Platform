-- ----------------------------
-- 学生车辆管理（安阳师范示例）
-- 1. 学生车辆记录表
-- 2. 菜单与按钮权限
-- 3. 示例数据
-- ----------------------------

create table student_vehicle (
  id            BIGINT UNSIGNED NOT NULL AUTO_INCREMENT COMMENT '主键',
  vehicle_type  VARCHAR(20)  NOT NULL COMMENT '车辆类型：自行车/电动自行车',
  plate_no      VARCHAR(20)  NOT NULL COMMENT '车牌',
  student_no    VARCHAR(20)  DEFAULT NULL COMMENT '学生学号',
  student_name  VARCHAR(50)  NOT NULL COMMENT '学生姓名',
  college       VARCHAR(50)  DEFAULT NULL COMMENT '学院',
  phone         VARCHAR(20)  NOT NULL COMMENT '联系电话',
  register_date DATE         DEFAULT NULL COMMENT '登记日期',
  status        TINYINT      NOT NULL DEFAULT 1 COMMENT '状态：1启用 2停用',
  remark        VARCHAR(200) DEFAULT NULL COMMENT '备注',
  create_by     VARCHAR(64)  DEFAULT '' COMMENT '创建者',
  create_time   DATETIME     DEFAULT NULL COMMENT '创建时间',
  update_by     VARCHAR(64)  DEFAULT '' COMMENT '更新者',
  update_time   DATETIME     DEFAULT NULL COMMENT '更新时间',
  PRIMARY KEY (id),
  KEY idx_plate_no (plate_no),
  KEY idx_student_name (student_name)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci COMMENT='学生车辆记录表';

-- 一级菜单：学生车辆
insert into sys_menu (menu_name, parent_id, order_num, url, target, menu_type, visible, is_refresh, perms, icon, create_by, create_time, remark)
values ('学生车辆', 0, 5, 'system/studentvehicle', '', 'C', '0', '1', 'system:studentvehicle:view', 'fa fa-bicycle', 'admin', sysdate(), '学生车辆管理菜单');
set @vehicleMenuId = LAST_INSERT_ID();

-- 按钮权限
insert into sys_menu (menu_name, parent_id, order_num, url, target, menu_type, visible, is_refresh, perms, icon, create_by, create_time, remark) values
('学生车辆查询', @vehicleMenuId, 1, '#', '', 'F', '0', '1', 'system:studentvehicle:list',   '#', 'admin', sysdate(), ''),
('学生车辆新增', @vehicleMenuId, 2, '#', '', 'F', '0', '1', 'system:studentvehicle:add',   '#', 'admin', sysdate(), ''),
('学生车辆修改', @vehicleMenuId, 3, '#', '', 'F', '0', '1', 'system:studentvehicle:edit',  '#', 'admin', sysdate(), ''),
('学生车辆删除', @vehicleMenuId, 4, '#', '', 'F', '0', '1', 'system:studentvehicle:remove','#', 'admin', sysdate(), ''),
('学生车辆导出', @vehicleMenuId, 5, '#', '', 'F', '0', '1', 'system:studentvehicle:export','#', 'admin', sysdate(), '');

-- 示例数据
insert into student_vehicle (vehicle_type, plate_no, student_no, student_name, college, phone, register_date, status, remark, create_by, create_time) values
('自行车', '安阳师001', '20230101', '张明宇', '计算机与信息工程学院', '13800000001', '2026-09-01', 1, '示例数据', 'admin', sysdate()),
('电动自行车', '安阳师002', '20230102', '李文静', '外国语学院', '13800000002', '2026-09-03', 1, '示例数据', 'admin', sysdate()),
('自行车', '安阳师003', '20230103', '王浩然', '化学化工学院', '13800000003', '2026-09-05', 2, '毕业离校，示例数据', 'admin', sysdate());
