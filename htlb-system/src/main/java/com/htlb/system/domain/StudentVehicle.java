package com.htlb.system.domain;

import java.util.Date;
import com.fasterxml.jackson.annotation.JsonFormat;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;
import org.springframework.format.annotation.DateTimeFormat;
import com.htlb.common.annotation.Excel;
import com.htlb.common.core.domain.BaseEntity;

/**
 * 学生车辆记录表 student_vehicle
 *
 * @author htlb
 */
public class StudentVehicle extends BaseEntity
{
    private static final long serialVersionUID = 1L;

    /** 主键 */
    @Excel(name = "序号")
    private Long id;

    /** 车辆类型：自行车/电动自行车 */
    @Excel(name = "车辆类型")
    @NotBlank(message = "车辆类型不能为空")
    private String vehicleType;

    /** 车牌 */
    @Excel(name = "车牌")
    @NotBlank(message = "车牌不能为空")
    @Size(min = 0, max = 20, message = "车牌长度不能超过20个字符")
    private String plateNo;

    /** 学生学号 */
    @Excel(name = "学生学号")
    private String studentNo;

    /** 学生姓名 */
    @Excel(name = "学生姓名")
    @NotBlank(message = "学生姓名不能为空")
    @Size(min = 0, max = 50, message = "学生姓名长度不能超过50个字符")
    private String studentName;

    /** 学院 */
    @Excel(name = "学院")
    private String college;

    /** 联系电话 */
    @Excel(name = "联系电话")
    @NotBlank(message = "联系电话不能为空")
    @Size(min = 0, max = 20, message = "联系电话长度不能超过20个字符")
    private String phone;

    /** 登记日期 */
    @Excel(name = "登记日期", width = 30, dateFormat = "yyyy-MM-dd")
    @JsonFormat(pattern = "yyyy-MM-dd", timezone = "GMT+8")
    @DateTimeFormat(pattern = "yyyy-MM-dd")
    private Date registerDate;

    /** 状态：1启用 2停用 */
    @Excel(name = "状态", readConverterExp = "1=启用,2=停用")
    private Integer status;

    public Long getId()
    {
        return id;
    }

    public void setId(Long id)
    {
        this.id = id;
    }

    public String getVehicleType()
    {
        return vehicleType;
    }

    public void setVehicleType(String vehicleType)
    {
        this.vehicleType = vehicleType;
    }

    public String getPlateNo()
    {
        return plateNo;
    }

    public void setPlateNo(String plateNo)
    {
        this.plateNo = plateNo;
    }

    public String getStudentNo()
    {
        return studentNo;
    }

    public void setStudentNo(String studentNo)
    {
        this.studentNo = studentNo;
    }

    public String getStudentName()
    {
        return studentName;
    }

    public void setStudentName(String studentName)
    {
        this.studentName = studentName;
    }

    public String getCollege()
    {
        return college;
    }

    public void setCollege(String college)
    {
        this.college = college;
    }

    public String getPhone()
    {
        return phone;
    }

    public void setPhone(String phone)
    {
        this.phone = phone;
    }

    public Date getRegisterDate()
    {
        return registerDate;
    }

    public void setRegisterDate(Date registerDate)
    {
        this.registerDate = registerDate;
    }

    public Integer getStatus()
    {
        return status;
    }

    public void setStatus(Integer status)
    {
        this.status = status;
    }

    @Override
    public String toString() {
        return new org.apache.commons.lang3.builder.ToStringBuilder(this,org.apache.commons.lang3.builder.ToStringStyle.MULTI_LINE_STYLE)
            .append("id", getId())
            .append("vehicleType", getVehicleType())
            .append("plateNo", getPlateNo())
            .append("studentNo", getStudentNo())
            .append("studentName", getStudentName())
            .append("college", getCollege())
            .append("phone", getPhone())
            .append("registerDate", getRegisterDate())
            .append("status", getStatus())
            .append("remark", getRemark())
            .toString();
    }
}
