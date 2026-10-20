package com.htlb.system.service;

import java.util.List;
import com.htlb.system.domain.StudentVehicle;

/**
 * 学生车辆 服务层
 *
 * @author htlb
 */
public interface IStudentVehicleService
{
    /**
     * 查询学生车辆信息
     *
     * @param id 学生车辆ID
     * @return 学生车辆信息
     */
    public StudentVehicle selectStudentVehicleById(Long id);

    /**
     * 查询学生车辆列表
     *
     * @param studentVehicle 学生车辆信息
     * @return 学生车辆集合
     */
    public List<StudentVehicle> selectStudentVehicleList(StudentVehicle studentVehicle);

    /**
     * 新增学生车辆
     *
     * @param studentVehicle 学生车辆信息
     * @return 结果
     */
    public int insertStudentVehicle(StudentVehicle studentVehicle);

    /**
     * 修改学生车辆
     *
     * @param studentVehicle 学生车辆信息
     * @return 结果
     */
    public int updateStudentVehicle(StudentVehicle studentVehicle);

    /**
     * 批量删除学生车辆
     *
     * @param ids 需要删除的数据ID
     * @return 结果
     */
    public int deleteStudentVehicleByIds(String ids);
}
