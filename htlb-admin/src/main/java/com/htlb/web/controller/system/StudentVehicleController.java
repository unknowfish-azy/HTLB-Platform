package com.htlb.web.controller.system;

import java.util.List;
import org.apache.shiro.authz.annotation.RequiresPermissions;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.stereotype.Controller;
import org.springframework.ui.ModelMap;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.ResponseBody;
import com.htlb.common.annotation.Log;
import com.htlb.common.core.controller.BaseController;
import com.htlb.common.core.domain.AjaxResult;
import com.htlb.common.core.page.TableDataInfo;
import com.htlb.common.enums.BusinessType;
import com.htlb.common.utils.poi.ExcelUtil;
import com.htlb.system.domain.StudentVehicle;
import com.htlb.system.service.IStudentVehicleService;

/**
 * 学生车辆 信息操作处理
 *
 * @author htlb
 */
@Controller
@RequestMapping("/system/studentvehicle")
public class StudentVehicleController extends BaseController
{
    private String prefix = "system/studentvehicle";

    @Autowired
    private IStudentVehicleService studentVehicleService;

    @RequiresPermissions("system:studentvehicle:view")
    @GetMapping()
    public String studentVehicle()
    {
        return prefix + "/studentvehicle";
    }

    /**
     * 查询学生车辆列表
     */
    @RequiresPermissions("system:studentvehicle:list")
    @PostMapping("/list")
    @ResponseBody
    public TableDataInfo list(StudentVehicle studentVehicle)
    {
        startPage();
        List<StudentVehicle> list = studentVehicleService.selectStudentVehicleList(studentVehicle);
        return getDataTable(list);
    }

    /**
     * 导出学生车辆列表
     */
    @RequiresPermissions("system:studentvehicle:export")
    @Log(title = "学生车辆", businessType = BusinessType.EXPORT)
    @PostMapping("/export")
    @ResponseBody
    public AjaxResult export(StudentVehicle studentVehicle)
    {
        List<StudentVehicle> list = studentVehicleService.selectStudentVehicleList(studentVehicle);
        ExcelUtil<StudentVehicle> util = new ExcelUtil<StudentVehicle>(StudentVehicle.class);
        return util.exportExcel(list, "学生车辆数据");
    }

    /**
     * 新增学生车辆
     */
    @RequiresPermissions("system:studentvehicle:add")
    @GetMapping("/add")
    public String add()
    {
        return prefix + "/add";
    }

    /**
     * 新增保存学生车辆
     */
    @RequiresPermissions("system:studentvehicle:add")
    @Log(title = "学生车辆", businessType = BusinessType.INSERT)
    @PostMapping("/add")
    @ResponseBody
    public AjaxResult addSave(@Validated StudentVehicle studentVehicle)
    {
        studentVehicle.setCreateBy(getLoginName());
        return toAjax(studentVehicleService.insertStudentVehicle(studentVehicle));
    }

    /**
     * 修改学生车辆
     */
    @RequiresPermissions("system:studentvehicle:edit")
    @GetMapping("/edit/{id}")
    public String edit(@PathVariable("id") Long id, ModelMap mmap)
    {
        mmap.put("studentVehicle", studentVehicleService.selectStudentVehicleById(id));
        return prefix + "/edit";
    }

    /**
     * 修改保存学生车辆
     */
    @RequiresPermissions("system:studentvehicle:edit")
    @Log(title = "学生车辆", businessType = BusinessType.UPDATE)
    @PostMapping("/edit")
    @ResponseBody
    public AjaxResult editSave(@Validated StudentVehicle studentVehicle)
    {
        studentVehicle.setUpdateBy(getLoginName());
        return toAjax(studentVehicleService.updateStudentVehicle(studentVehicle));
    }

    /**
     * 删除学生车辆
     */
    @RequiresPermissions("system:studentvehicle:remove")
    @Log(title = "学生车辆", businessType = BusinessType.DELETE)
    @PostMapping("/remove")
    @ResponseBody
    public AjaxResult remove(String ids)
    {
        return toAjax(studentVehicleService.deleteStudentVehicleByIds(ids));
    }
}
