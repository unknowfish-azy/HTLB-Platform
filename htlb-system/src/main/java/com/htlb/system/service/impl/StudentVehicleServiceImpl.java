package com.htlb.system.service.impl;

import java.util.List;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.stereotype.Service;
import com.htlb.common.core.text.Convert;
import com.htlb.system.domain.StudentVehicle;
import com.htlb.system.mapper.StudentVehicleMapper;
import com.htlb.system.service.IStudentVehicleService;

/**
 * 学生车辆 服务层实现
 *
 * @author htlb
 */
@Service
public class StudentVehicleServiceImpl implements IStudentVehicleService
{
    @Autowired
    private StudentVehicleMapper studentVehicleMapper;

    /**
     * 查询学生车辆信息
     *
     * @param id 学生车辆ID
     * @return 学生车辆信息
     */
    @Override
    public StudentVehicle selectStudentVehicleById(Long id)
    {
        return studentVehicleMapper.selectStudentVehicleById(id);
    }

    /**
     * 查询学生车辆列表
     *
     * @param studentVehicle 学生车辆信息
     * @return 学生车辆集合
     */
    @Override
    public List<StudentVehicle> selectStudentVehicleList(StudentVehicle studentVehicle)
    {
        return studentVehicleMapper.selectStudentVehicleList(studentVehicle);
    }

    /**
     * 新增学生车辆
     *
     * @param studentVehicle 学生车辆信息
     * @return 结果
     */
    @Override
    public int insertStudentVehicle(StudentVehicle studentVehicle)
    {
        return studentVehicleMapper.insertStudentVehicle(studentVehicle);
    }

    /**
     * 修改学生车辆
     *
     * @param studentVehicle 学生车辆信息
     * @return 结果
     */
    @Override
    public int updateStudentVehicle(StudentVehicle studentVehicle)
    {
        return studentVehicleMapper.updateStudentVehicle(studentVehicle);
    }

    /**
     * 批量删除学生车辆
     *
     * @param ids 需要删除的数据ID
     * @return 结果
     */
    @Override
    public int deleteStudentVehicleByIds(String ids)
    {
        return studentVehicleMapper.deleteStudentVehicleByIds(Convert.toStrArray(ids));
    }
}
