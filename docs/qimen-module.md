# 奇门遁甲排盘模块

> 落地时间：2026-10-20
> 溯源依据：`../88-奇门遁甲-逆向溯源报告.md` §2.2 / §6
> 算法来源：`qfdk/qimen`（MIT，github.com/qfdk/qimen，★206，2017 起持续维护）

---

## 一、架构：算的归算，检索归检索

奇门排盘是**确定性算法**（时柱 + 节气 → 遁局 → 九宫盘面），不是知识问答。
让 LLM「回忆」阴遁几局、八门怎么排，必然产生幻觉 —— 与八字层同构。

```
浏览器 (htlb-console/src/pages/Qimen.tsx / Divination.tsx)
    │  GET /api/htlb/qimen/pan?when=...&method=时家
    │  POST /api/htlb/mini/chat（卦题 + 起局时间）
    ▼
Java 薄代理 (htlb-knowledge/qimen/QimenService.java)
    │  POST http://127.0.0.1:5100/v1/pan
    ▼
Python 排盘引擎 (tools/qimen_api.py)
    │  历法底座：lunar-python（寿星天文历）
    ▼
盘面 JSON
```

Java 侧**不持有任何排盘算法**，只做转发与降级；与 `MiniAgentService` 同一模式。

聊天侧由 `mini_agent` 调用 `qimen` 工具排盘，再按盘面取 E 模块的
值符星/值使门/用神/关键宫格局。**这是「盘面 + 检索」的拼装，不是断卦规则引擎**：
应期、用神旺衰、宫位生克等仍需人工判断或后续规则层。

---

## 二、组件清单

| 层 | 文件 | 职责 |
|---|---|---|
| 引擎 | `tools/qimen_api.py` | 排盘核心（地盘/天盘/九星/八门/八神/暗干） |
| 服务 | `tools/qimen_server.py` | 回环 HTTP 服务（127.0.0.1:5100），支持 chunked |
| Java 服务 | `htlb-knowledge/.../qimen/QimenService.java` | 薄代理 + 降级 |
| Java 异常 | `htlb-knowledge/.../qimen/QimenException.java` | 带 HTTP 状态码的业务异常 |
| Java 控制器 | `htlb-knowledge/.../qimen/HtlbQimenController.java` | `/api/htlb/qimen/{pan,pan-post,status}` |
| 前端 | `htlb-console/src/pages/Qimen.tsx` | 九宫盘面展示 |
| 聊天装配 | `tools/mini_agent.py` → `qimen` 工具 | 盘面 + E 模块引用，不实现断卦规则 |
| 配置 | `htlb-admin/.../application.yml` | `htlb.qimen.*` |

---

## 三、启动

```bash
# 1. 奇门本地服务（必须先起）
python tools/qimen_server.py

# 2. 后端
java -jar htlb-admin/target/htlb-admin.jar --server.port=8088

# 3. 前端
cd htlb-ui && npm run dev
```

环境变量：`HTLB_QIMEN_PORT`（默认 5100）、`HTLB_QIMEN_TOKEN`、`HTLB_QIMEN_DEBUG=1`（打印请求体）。

---

## 四、接口

### GET `/api/htlb/qimen/pan`

| 参数 | 必填 | 说明 |
|---|---|---|
| `when` | 是 | 公历时间，如 `2026-10-20T16:00` |
| `method` | 否 | 时家（默认）/ 日家 / 月家 / 年家 |

### POST `/api/htlb/qimen/pan-post`

Body：`{"when": "2026-10-20T16:00", "method": "时家"}`（`when` 亦可用 `date` / `birth`）

### GET `/api/htlb/qimen/status`

返回 `online` / `offline`。

### 响应结构（节选）

```jsonc
{
  "code": 0, "msg": "操作成功",
  "data": {
    "si_zhu": {"year":"丙午","month":"戊戌","day":"丁卯","time":"戊申"},
    "jie_qi": "寒露", "yuan": "上元",
    "yin_yang": "阴遁", "ju_num": 6, "ju_full": "阴遁6局（上元）",
    "xun": "甲辰", "xun_shou": "壬",
    "kong_wang": ["寅","卯"], "ma_zhi": "寅",
    "zhi_fu_xing": "天芮", "zhi_fu_gong": "2", "zhi_fu_luo_gong": "6",
    "zhi_shi_men": "死门", "zhi_shi_gong": "7",
    "di_pan": {...}, "tian_pan": {...},
    "jiu_xing": {...}, "ba_men": {...}, "ba_shen": {...}, "an_gan": {...},
    "gongs": [ {"gong":"4","gong_name":"巽","di_gan":"庚","tian_gan":"壬",
                "xing":"天辅","men":"杜门","shen":"白虎"}, ... ]  // 9 项
  }
}
```

### 错误码

| 码 | 场景 |
|---|---|
| 400 | 缺 `when` / 时间格式非法 / `method` 非法 |
| 422 | 盘面自校验未通过（八门八神九星不唯一）—— **不给错盘** |
| 503 | 本地服务未启动 / 未启用 |
| 502 | 本地服务调用异常 |

---

## 五、验证证据

### 5.1 与上游逐盘比对（tools/_qimen_verify.log）

Python 实现 vs 上游 `qfdk/qimen` JS 实现，10 个时刻 × 69 项 = **690 项，0 项不一致**。

比对覆盖：四柱、节气、阴阳遁、局数、三元、旬首、值符落宫/值符星、值使宫/值使门、
旬空、驿马、九宫全盘（地盘/天盘/九星/八门/八神/暗干 各 9 宫）。

```bash
# 上游侧（需 node + lunar-javascript）
node .tmp/qimen-run/compare_qimen.js > qimen_upstream.json
python tools/_qimen_compare.py
```

### 5.2 端到端验收（tools/_qimen_e2e.log）

```
[1] 服务健康检查      后端 /status -> online
[2] GET 排盘          阴遁6局（上元）/ 寒露 / 与 lunar-python 基准真值一致
[3] POST 排盘         code=0
[4] 四种排盘方法      时家/日家/月家/年家 全部通过自校验
[5] 错误处理          缺参数 -> 400；非法时间 -> 400
[6] 后端代理 == Python 直连   15 个关键字段全一致
[7] 与既有接口共存    /api/htlb/stats 正常
```

### 5.3 基准真值对照

| 来源 | 2026-10-20 16:00 结果 |
|---|---|
| lunar-python（历法基准） | 丙午 戊戌 丁卯 戊申 / 农历九月十一 / 寒露 |
| `tools/qimen_api.py` | 同上 + 阴遁6局（上元） |
| 上游 `qfdk/qimen` | 同上 + 阴遁6局（上元） |
| ~~`chinese-metaphysics-skills/qimen-pan-skill`~~ | ~~阳遁1局 / 节气冬至 / 月柱己子（非法）~~ ❌ |

---

## 六、为什么不采用 chinese-metaphysics-skills/qimen-pan-skill

该实现实测有硬缺陷（报告 §4，本次已复现）：

1. 节气误判 —— 10/20 判为「冬至」（实际寒露）→ 阴阳遁与局数全错
2. 月柱「己子」—— 非法干支（己阴干 × 子阳支）
3. 农历错 —— 报「正月初一」（实际九月十一）
4. 八神「值符」重复落两宫且缺「白虎」
5. 八门「休门」重复

它与 `dglijin-oss/qimen-dunjia` 的三个脚本 SHA256 完全相同，是**同一份实现**。

---

## 七、局限

1. 比对样本 10 盘，**未做全量 1080 局枚举校验**（1080 = 18 局 × 60 时）。
2. `qfdk/qimen` 与 `lunar-python` 是**两套独立历法库**，长期运行可能有微小偏差；本次 10 盘一致但非穷举证明。
3. 只实现了**转盘排法**；飞盘、置闰拆补差异未实现（`kentang2017/kinqimen` 支持拆补/置闰双路，可作对照）。
4. **格局吉凶的断语未实现** —— 本模块只输出盘面，不做吉凶判断。断语属主观推断，须另设模块并明确标注。
5. 跨语言一致性（JS 上游 ↔ Python 实现）仅在上述 10 盘验证。

---

## 八、协议与归属

- 引擎算法：**qfdk/qimen，MIT**（github.com/qfdk/qimen）
- 历法底座：**lunar-python**（寿星天文历）；当前验证版本 `1.4.8`，
  安装：`pip install "lunar-python==1.4.8"`。未安装时奇门工具返回可读错误，
  其他模块不受影响。
- 本模块代码：HTLB-Platform 内部实现，随项目 LICENSE
