# 五行人格模块

> 落地时间：2026-10-20
> 定位：把「五行卦象」落成**可交互的人格画像功能**，闭合「人格测试数据库」需求

---

## 一、定位：确定性推导，不是心理测评

「五行属什么、对应什么性格」是**确定性推导链**，不是知识问答：

```
出生时间 → 四柱 → 日主（如 庚）→ 五行（金）→ 十四主星中同五行的主星（武曲/七杀）
        → 五行分布 / 生克 / 喜用神 / 文化意象
```

让 LLM 凭记忆答「你五行属什么」必然出错，故与八字排盘同层：**算出来的，可复现**。

---

## 二、数据来源

| 环节 | 来源 | 协议 |
|---|---|---|
| 排盘（四柱/日主/强弱/喜用神） | `tianzhi-core`（`datasets/raw/tianzhi-core`） | MIT |
| 十四主星五行映射 | `nihaixia`（`datasets/raw/nihaixia` → `D_wuxing_gua.json`） | MulanPSL-2.0（声明） |

---

## 三、架构

```
浏览器 (htlb-ui/src/views/Wuxing.vue)
    │  GET /api/htlb/wuxing/persona?birth=...&gender=...
    ▼
Java 薄代理 (htlb-knowledge/wuxing/WuxingService.java)
    │  POST http://127.0.0.1:5102/v1/persona
    ▼
Python 推导 (tools/wuxing_persona.py)
    │  fortune_api.paipan（tianzhi-core）+ D 模块十四主星
    ▼
五行人格画像
```

---

## 四、组件

| 层 | 文件 | 职责 |
|---|---|---|
| 推导 | `tools/wuxing_persona.py` | 日主 → 五行 → 主星映射 |
| 服务 | `tools/wuxing_server.py` | 回环 HTTP 服务（127.0.0.1:5102） |
| Java 服务 | `htlb-knowledge/wuxing/WuxingService.java` | 薄代理 + 降级 |
| Java 异常 | `htlb-knowledge/wuxing/WuxingException.java` | 带状态码的业务异常 |
| Java 控制器 | `htlb-knowledge/wuxing/HtlbWuxingController.java` | `/api/htlb/wuxing/{persona,persona-post,status}` |
| 前端 | `htlb-ui/src/views/Wuxing.vue` | 起算表单 + 画像展示 |
| 配置 | `htlb-admin/.../application.yml` | `htlb.wuxing.*` |

---

## 五、接口

### GET `/api/htlb/wuxing/persona`

| 参数 | 必填 | 说明 |
|---|---|---|
| `birth` | 是 | 出生时间，如 `1990-05-15T14:30` |
| `gender` | 否 | male（默认）/ female |
| `city` | 否 | 城市名（真太阳时修正） |
| `lng` | 否 | 经度 |

### POST `/api/htlb/wuxing/persona-post`

Body：`{"birth":"1990-05-15T14:30","gender":"male","city":"北京"}`

### 响应结构（节选）

```jsonc
{
  "code": 0,
  "data": {
    "ok": true,
    "persona": {
      "si_zhu": {"year":"庚午","month":"辛巳","day":"庚辰","hour":"癸未"},
      "day_master": "庚", "day_master_wuxing": "金",
      "strength_label": "偏旺",
      "yongshen": {"yong":"火","xi":"木","ji":"水","method":"扶抑·身旺抑"},
      "wuxing_count": {"木":0,"火":2,"土":2,"金":3,"水":1},
      "missing_wuxing": ["木"],
      "matched_stars": [
        {"name":"武曲","wuxing":"金","feature":"财星，主刚毅、果断"},
        {"name":"七杀","wuxing":"金","feature":"将星，主冲劲、变革"}
      ],
      "sheng": "水", "ke": "木",
      "image": "收敛、刚毅、决断，如金石锐利",
      "hint": "宜刚毅果决，忌过锐；对应义",
      "caveat": "五行人格为传统术数的文化参照，非客观心理测评，不可作诊断依据"
    }
  }
}
```

---

## 六、验证（实跑）

| 项 | 结果 |
|---|---|
| Python 推导 | 1990-05-15 14:30 → 庚午 辛巳 庚辰 癸未 / 日主庚金 / 偏旺 / 武曲·七杀 / 缺木 / 用火喜木忌水 |
| Python 服务 | `/v1/health` 200；`/v1/persona` 200 |
| Java 端到端 | status online；persona 字段完整；缺参数返回 400 |
| 前端构建 | vite build 通过（42 modules） |

---

## 七、接入智能体（对话上下文）

五行人格不仅是独立页面，也已接入两条装配链路：

| 链路 | 位置 | 段落 |
|---|---|---|
| 装配层 | `tools/agent_bridge.py` | 「五、五行人格（日主五行推导，非心理测评）」 |
| 对话层 | `tools/mini_agent.py` `_gather`/`_compose` | 「## 五行人格」块，与命盘、资料并列 |

- `mini_agent` 复用**已排好的命盘**（`persona_from_paipan`），同一出生时间只排一次盘。
- 未给出生时间时不推导（`_gather` 返回 `wuxing=None`），不影响其他段落。
- 推导失败静默降级（try/except），不阻断对话。
- 回复 JSON 增加 `wuxing` 字段，前端可独立展示。
- 冒烟断言：`tools/mini_smoke.py` 新增「产出五行人格 wuxing」「上下文含五行人格段」
  「无出生信息则无五行人格」三项，共 22 项全通过。

---

## 八、局限（必须随结论带出）

1. **性质**：五行人格是**传统术数的文化参照**，非客观心理测评，不可作诊断、招聘、婚恋依据。
2. **主星映射**：以「日主五行」匹配十四主星中同五行者，是**简化映射**——传统命理学中主星落宫还受
   月令、四化、格局等影响，本模块未纳入。
3. **缺失五行**：仅按四柱天干地支本气统计，未计藏干与纳音，属**文化意象**而非事实。
4. **真太阳时**：未提供经度时不做修正（`lng=0`），时柱在时辰边界可能变动。
5. **协议**：D 模块上游 nihaixia 声明 MulanPSL-2.0 但仓库内无 LICENSE 文件，需自行核实。
