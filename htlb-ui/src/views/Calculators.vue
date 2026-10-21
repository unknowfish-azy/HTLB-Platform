<template>
  <div class="calc-page">
    <div class="calc-head">
      <div class="chapter">
        <span class="chapter-glyph">算</span>
        <div>
          <h1>算账阵盘</h1>
          <p>把法条里的「月数 / 倍数 / 上限」排成一张可复核的盘：内环参数、盘枢总额、外环出处。改参数，盘自动重转。</p>
        </div>
      </div>
      <router-link to="/decisions" class="ghost-btn">记一条决策 →</router-link>
    </div>

    <div class="seals">
      <button v-for="r in rules" :key="r.ruleKey" :class="['seal', { active: active === r.ruleKey }]"
        @click="switchRule(r.ruleKey)">
        <span class="seal-num">{{ sealMeta(r.ruleKey).num }}</span>
        <span class="seal-name">{{ r.name }}</span>
      </button>
      <button v-if="!rules.length" class="seal active">
        <span class="seal-num">壹</span>
        <span class="seal-name">算账规则</span>
      </button>
    </div>

    <div class="split calc-grid">
      <section class="panel calc-panel">
        <div class="panel-tag">
          <span>法则</span>
          <code>{{ activeRule ? activeRule.formula : '—' }}</code>
        </div>

        <form v-if="active === 'severance_cn'" class="form" @submit.prevent="calculate(false)">
          <div class="form-grid">
            <label class="f-label">
              <span>月工资（元）</span>
              <input v-model.number="forms.severance.monthlyWage" type="number" min="0" step="0.01" required />
            </label>
            <label class="f-label">
              <span>当地上年度职工月平均工资（元，可空）</span>
              <input v-model.number="forms.severance.localAvgWage" type="number" min="0" step="0.01"
                placeholder="填了才会应用 3 倍封顶" />
            </label>
          </div>
          <div class="form-grid">
            <label class="f-label">
              <span>工作年限 · 整年</span>
              <input v-model.number="forms.severance.years" type="number" min="0" step="1" required />
            </label>
            <label class="f-label">
              <span>零头 · 月（0-11）</span>
              <input v-model.number="forms.severance.months" type="number" min="0" max="11" step="1" />
            </label>
          </div>
          <label class="check-label">
            <input v-model="forms.severance.noticePay" type="checkbox" />
            <span>未提前 30 日书面通知，另算 1 个月代通知金（N+1）</span>
          </label>
          <button class="cast-btn" type="submit" :disabled="loading">
            {{ loading ? '推算中…' : '起盘 · 计算经济补偿' }}
          </button>
        </form>

        <form v-else-if="active === 'work_injury_cn'" class="form" @submit.prevent="calculate(false)">
          <label class="f-label">
            <span>伤残等级</span>
            <select v-model.number="forms.injury.grade">
              <option v-for="g in 10" :key="g" :value="g">{{ g }} 级</option>
            </select>
          </label>
          <label class="f-label">
            <span>本人工资（元）</span>
            <input v-model.number="forms.injury.monthlyWage" type="number" min="0" step="0.01" required />
          </label>
          <p class="hint">本人工资通常指受伤前 12 个月平均月缴费工资，上下限按当地规定。</p>
          <button class="cast-btn" type="submit" :disabled="loading">
            {{ loading ? '推算中…' : '起盘 · 计算伤残补助金' }}
          </button>
        </form>

        <form v-else class="form" @submit.prevent="calculate(false)">
          <div class="form-grid">
            <label class="f-label">
              <span>押金（元）</span>
              <input v-model.number="forms.rent.deposit" type="number" min="0" step="0.01" required />
            </label>
            <label class="f-label">
              <span>实际损失（元，可空）</span>
              <input v-model.number="forms.rent.actualLoss" type="number" min="0" step="0.01"
                placeholder="不填则用欠租 + 损坏" />
            </label>
          </div>
          <div class="form-grid">
            <label class="f-label">
              <span>欠租（元）</span>
              <input v-model.number="forms.rent.unpaidRent" type="number" min="0" step="0.01" />
            </label>
            <label class="f-label">
              <span>损坏赔偿（元）</span>
              <input v-model.number="forms.rent.damages" type="number" min="0" step="0.01" />
            </label>
          </div>
          <label class="f-label">
            <span>合同约定违约金（元）</span>
            <input v-model.number="forms.rent.contractPenalty" type="number" min="0" step="0.01" />
          </label>
          <button class="cast-btn" type="submit" :disabled="loading">
            {{ loading ? '推算中…' : '起盘 · 估算可退押金' }}
          </button>
        </form>

        <div v-if="err" class="calc-error">{{ err }}</div>
      </section>

      <section class="panel disk-panel">
        <div class="disk-head">
          <div class="disk-chapter">
            <span class="disk-num">{{ sealMeta(active).num }}</span>
            <div class="disk-titles">
              <b>{{ activeRule ? activeRule.name : '算账' }}</b>
              <a v-if="activeSourceTitle" :href="activeSourceUrl" target="_blank" rel="noreferrer">{{
                activeSourceTitle }}</a>
              <span v-if="verifyUi.chip" :class="['verify-line', 'vl-' + verifyUi.tone]">
                <i></i>{{ verifyUi.chip }}
              </span>
            </div>
          </div>
          <div class="disk-side">
            <span>{{ result ? '盘成 · ' + result.computedAt : '盘空 · 待起算' }}</span>
            <span v-if="caliber" class="caliber">{{ caliber }}</span>
          </div>
        </div>

        <svg class="disk" viewBox="0 0 640 640" role="img" aria-label="算账阵盘">
          <defs>
            <radialGradient id="coreGrad" cx="50%" cy="40%" r="68%">
              <stop offset="0%" stop-color="#f9ecc2" />
              <stop offset="42%" stop-color="#d9ad3c" />
              <stop offset="100%" stop-color="#211806" />
            </radialGradient>
          </defs>

          <!-- 外圈刻度环：核验状态点亮外环 -->
          <circle cx="320" cy="320" r="298" fill="none" :stroke="verifyUi.ring" stroke-opacity="0.6" />
          <circle v-if="verifyUi.lit" cx="320" cy="320" r="304" fill="none" :stroke="verifyUi.ring"
            stroke-opacity="0.22" stroke-width="4" class="ring-glow" />
          <circle cx="320" cy="320" r="284" fill="none" stroke="#3a2f14" stroke-dasharray="2 7" />
          <line v-for="(t, i) in ticks" :key="'tick' + i" x1="320" y1="20" :x2="320" :y2="t.len === 1 ? 32 : 27"
            stroke="#8a7440" :stroke-opacity="t.len === 1 ? 0.75 : 0.4" :transform="'rotate(' + t.a + ' 320 320)'" />

          <!-- 八卦装饰内环（后天八卦 · 上北下南左西右东，纯装饰无占卜语义） -->
          <g fill="#b99b3e" fill-opacity="0.42" font-size="14" text-anchor="middle">
            <text v-for="(g, i) in baguaGlyphs" :key="'bagua' + i" :x="g.x" :y="g.y">{{ g.g }}</text>
          </g>

          <!-- 参数扇区连线 + 节点 -->
          <g class="net">
            <line v-for="(n, i) in sectorNodes" :key="'line' + i" v-show="n.filled" :x1="n.x" :y1="n.y"
              :x2="n.lx" :y2="n.lyy" :stroke="n.color" stroke-opacity="0.45" stroke-width="1.2" />
            <g v-for="(n, i) in sectorNodes" :key="'node' + i">
              <circle v-if="n.filled" :cx="n.x" :cy="n.y" r="11" :fill="n.color" opacity="0.16" />
              <circle :cx="n.x" :cy="n.y" r="4.5" :fill="n.filled ? n.color : 'none'" :stroke="n.color"
                stroke-width="1.3" />
              <text :x="n.tx" :y="n.ty" :text-anchor="n.anchor" :fill="n.filled ? '#e7d9ae' : '#6e6450'"
                font-size="16" font-weight="600">{{ n.value || '—' }}</text>
              <text :x="n.tx" :y="n.ly" :text-anchor="n.anchor" fill="#9d8f6d" font-size="12.5">{{ n.label }}</text>
            </g>
          </g>

          <!-- 盘枢 -->
          <g :key="pulseKey" :class="['core-group', { popped: result }]">
            <circle cx="320" cy="320" r="96" fill="none" :stroke="result ? '#caa24a' : '#382e18'"
              stroke-opacity="0.5" class="halo" />
            <circle cx="320" cy="320" r="80" fill="url(#coreGrad)" class="core" />
            <text v-if="heroValue !== null" x="320" y="318" text-anchor="middle"
              :class="['core-value', { small: coreMoney.length > 10 }]">{{ coreMoney }}</text>
            <text v-else x="320" y="316" text-anchor="middle" class="core-value core-empty">待起盘</text>
            <text x="320" y="348" text-anchor="middle" class="core-sub">{{ coreCaption }}</text>
          </g>
        </svg>

        <div class="legend">
          <span class="lg" v-for="l in LEGEND" :key="l.n" :style="{ '--c': l.c }"><i>{{ l.n }}</i>{{ l.d }}</span>
        </div>

        <template v-if="result">
          <h3 class="subhead">参数一览</h3>
          <div class="kv-grid result-grid">
            <div v-for="(v, k) in result.result" :key="k" class="kv">
              <span>{{ resultLabel(k) }}</span>
              <strong>{{ formatResult(k, v) }}</strong>
            </div>
          </div>

          <h3 class="subhead">算式 trace</h3>
          <ol class="trace-list">
            <li v-for="(t, i) in result.trace" :key="i">{{ t }}</li>
          </ol>

          <div class="source-box">
            <div class="source-head">
              <span>来源 · 规则参数</span>
            </div>
            <a :href="result.sourceUrl" target="_blank" rel="noreferrer">{{ result.sourceTitle || result.sourceUrl
            }}</a>
            <p class="hint">{{ result.disclaimer }}</p>
          </div>
        </template>
        <div v-else class="disk-empty note">填好左侧参数后点「起盘」，盘枢会显示测算结果；每个节点数值与出处都可逐项复核。</div>
      </section>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted, watch, nextTick } from 'vue'
import { api, postApi } from '../api.js'

const rules = ref([])
const active = ref('severance_cn')
const loading = ref(false)
const result = ref(null)
const err = ref('')
const pulseKey = ref(0)
let autoTimer = null

const forms = reactive({
  severance: { monthlyWage: 10000, years: 3, months: 0, localAvgWage: null, noticePay: false },
  injury: { monthlyWage: 8000, grade: 9 },
  rent: { deposit: 5000, unpaidRent: 0, damages: 0, contractPenalty: 0, actualLoss: null },
})

const SEAL_META = {
  severance_cn: { num: '壹' },
  work_injury_cn: { num: '贰' },
  rent_deposit_cn: { num: '叁' },
}
function sealMeta(key) {
  return SEAL_META[key] || { num: '·' }
}

const LEGEND = [
  { n: '金', d: '应得金额', c: '#f0d78c' },
  { n: '木', d: '计发基数', c: '#6ec48c' },
  { n: '水', d: '扣减项', c: '#6ea8e8' },
  { n: '火', d: '月数年限', c: '#d96a6a' },
  { n: '土', d: '口径状态', c: '#cfa14a' },
]

const NODE_DEFS = {
  severance_cn: [
    { k: 'rawYears', label: '折算年限', cat: 'cnt' },
    { k: 'usedYears', label: '计发年限', cat: 'cnt' },
    { k: 'monthlyWage', label: '月工资', cat: 'base' },
    { k: 'baseWage', label: '计发基数', cat: 'base' },
    { k: 'severance', label: '经济补偿', cat: 'money' },
    { k: 'noticePay', label: '代通知金', cat: 'money' },
    { k: 'capApplied', label: '三倍封顶', cat: 'status' },
    { k: 'capBaseWage', label: '封顶基数', cat: 'deduct' },
  ],
  work_injury_cn: [
    { k: 'grade', label: '伤残等级', cat: 'cnt' },
    { k: 'months', label: '计发月数', cat: 'cnt' },
    { k: 'monthlyWage', label: '本人工资', cat: 'base' },
    { k: 'amount', label: '一次性补助金', cat: 'money' },
  ],
  rent_deposit_cn: [
    { k: 'deposit', label: '押金', cat: 'base' },
    { k: 'unpaidRent', label: '欠租', cat: 'deduct' },
    { k: 'damages', label: '损坏赔偿', cat: 'deduct' },
    { k: 'contractPenalty', label: '合同违约金', cat: 'deduct' },
    { k: 'actualLoss', label: '实际损失', cat: 'deduct' },
    { k: 'maxReferencePenalty', label: '违约金上限', cat: 'deduct' },
    { k: 'adjustedPenalty', label: '调整后违约金', cat: 'deduct' },
    { k: 'refund', label: '估算可退', cat: 'money' },
  ],
}

const CAT_COLOR = {
  money: '#f0d78c',
  base: '#6ec48c',
  deduct: '#6ea8e8',
  cnt: '#d96a6a',
  status: '#cfa14a',
}

const MONEY_KEYS = new Set([
  'monthlyWage', 'baseWage', 'capBaseWage', 'severance', 'noticePay', 'total', 'amount',
  'deposit', 'unpaidRent', 'damages', 'contractPenalty', 'actualLoss',
  'maxReferencePenalty', 'adjustedPenalty', 'rawRefund', 'refund',
])

const activeRule = computed(() => rules.value.find(r => r.ruleKey === active.value))
const activeSourceTitle = computed(() => activeRule.value?.sourceTitle || result.value?.sourceTitle || '')
const activeSourceUrl = computed(() => activeRule.value?.sourceUrl || result.value?.sourceUrl || '')

/* 来源/引文核验状态：点亮外环 */
const verifyInfo = ref(null)
const verifyUi = computed(() => {
  const v = verifyInfo.value
  if (!v) return { ring: '#5b4a20', lit: false, tone: 'dim', chip: '' }
  const vf = v.verify || {}
  const verified = Number(vf.verified || 0)
  const reachable = Number(vf.reachable || 0)
  const disputed = Number(vf.disputed || 0)
  const total = Number(vf.total || 0)
  if (verified > 0) {
    return { ring: '#6ec48c', lit: true, tone: 'ok', chip: `引文已核验 ${verified} 条` }
  }
  if (v.match === 'source') {
    const src = v.source || {}
    if ((src.lastCheckedAt || null) && src.status === 'unreachable') {
      return { ring: '#d96a6a', lit: true, tone: 'bad', chip: '来源最近检查不可达' }
    }
    if (reachable > 0) {
      return { ring: '#e8c34a', lit: true, tone: 'warn', chip: `来源可达 · 引文待核验 ${total - verified} 条` }
    }
    return { ring: '#5b4a20', lit: false, tone: 'dim', chip: '来源已登记 · 引文未检查' }
  }
  const sourceCount = Number(v.sourceCount || 0)
  if (reachable > 0) {
    return { ring: '#e8c34a', lit: true, tone: 'warn', chip: `同域 ${sourceCount} 个来源 · 引文可达 ${reachable} 条` }
  }
  if (sourceCount > 0) {
    return { ring: '#5b4a20', lit: false, tone: 'dim', chip: `同域 ${sourceCount} 个来源 · 引文未检查` }
  }
  return { ring: '#5b4a20', lit: false, tone: 'dim', chip: '来源未登记' }
})

async function loadVerify() {
  const u = activeSourceUrl.value
  if (!u) {
    verifyInfo.value = null
    return
  }
  verifyInfo.value = null
  try {
    verifyInfo.value = await api('/api/htlb/sources/verify', { url: u })
  } catch (x) {
    console.warn('核验状态查询失败', x)
  }
}
watch(activeSourceUrl, loadVerify)
const heroLabel = computed(() => {
  if (!result.value) return ''
  return result.value.ruleKey === 'severance_cn' ? '补偿合计（N / N+1）'
    : result.value.ruleKey === 'work_injury_cn' ? '一次性伤残补助金'
      : '估算可退押金'
})
const heroValue = computed(() => {
  if (!result.value) return null
  const r = result.value.result
  return result.value.ruleKey === 'severance_cn' ? r.total
    : result.value.ruleKey === 'work_injury_cn' ? r.amount
      : r.refund
})
const coreMoney = computed(() => (heroValue.value === null || heroValue.value === undefined) ? '' : '¥ ' + money(heroValue.value))
const coreCaption = computed(() => {
  if (result.value?.ruleKey === 'severance_cn') return '补偿合计 · ' + result.value.result.label
  if (result.value?.ruleKey === 'work_injury_cn') return '伤残补助金'
  if (result.value?.ruleKey === 'rent_deposit_cn') return '估算可退押金'
  return ''
})
const caliber = computed(() => {
  if (!result.value) return ''
  if (result.value.ruleKey === 'severance_cn') return '口径 · ' + result.value.result.label
  if (result.value.ruleKey === 'rent_deposit_cn') {
    return result.value.result.penaltyReduced ? '违约金已按上限酌减' : '按合同直接计算'
  }
  return result.value.result.grade + ' 级 · ' + result.value.result.months + ' 月'
})

function money(v) {
  if (v === null || v === undefined || v === '') return '—'
  return Number(v).toLocaleString('zh-CN', { maximumFractionDigits: 2 })
}
function compactMoney(v) {
  const n = Number(v)
  if (!isFinite(n)) return '—'
  if (Math.abs(n) >= 10000) {
    return '¥' + String(parseFloat((n / 10000).toFixed(2))) + '万'
  }
  return '¥' + n.toLocaleString('zh-CN', { maximumFractionDigits: 0 })
}
function trimZero(v) {
  const n = Number(v)
  return String(isFinite(n) ? n : v)
}
function fmtNode(k, v) {
  if (v === null || v === undefined || v === '') return null
  if (typeof v === 'boolean') return v ? '是' : '否'
  if (MONEY_KEYS.has(k)) return compactMoney(v)
  if (k === 'rawYears' || k === 'usedYears') return trimZero(v) + ' 年'
  if (k === 'months') return trimZero(v) + ' 月'
  if (k === 'grade') return String(v) + ' 级'
  return String(v)
}

/* 刻度环：72 格，逢 3 长一刻（纯装饰） */
const ticks = Array.from({ length: 72 }, (_, i) => ({ a: i * 5, len: i % 3 === 0 ? 1 : 0 }))

/* 后天八卦（地图方位：上北下南左西右东），内环装饰 */
const BAGUA = ['坎', '艮', '震', '巽', '离', '坤', '兑', '乾']
const baguaGlyphs = BAGUA.map((g, i) => {
  const a = (-90 + i * 45) * Math.PI / 180
  return { g, x: 320 + 130 * Math.cos(a), y: 320 + 130 * Math.sin(a) + 5 }
})

/* 八方位参数节点 + 盘枢连线 */
const sectorNodes = computed(() => {
  const defs = NODE_DEFS[active.value] || []
  const rows = result.value ? result.value.result : null
  const out = []
  for (let i = 0; i < 8; i++) {
    const d = defs[i] || { label: '虚位', cat: 'status' }
    const ang = (-90 + i * 45) * Math.PI / 180
    const cos = Math.cos(ang), sin = Math.sin(ang)
    const x = 320 + 228 * cos, y = 320 + 228 * sin
    // 统一居中排版：数值贴节点上方，标签在节点下方，避免左右长文本超出盘面
    const anchor = 'middle'
    let tx, ty, ly
    if (sin < -0.35) { tx = x; ty = y - 16; ly = ty - 20 }          // 上方节点：标签再压到数值之上
    else if (sin > 0.35) { tx = x; ty = y + 18; ly = ty + 21 }      // 下方节点
    else { tx = x; ty = y - 16; ly = y + 27 }                        // 左右节点
    const color = CAT_COLOR[d.cat] || '#cfa14a'
    let value = null
    let filled = false
    if (rows) {
      const v = rows[d.k]
      if (v !== null && v !== undefined && v !== '') {
        value = fmtNode(d.k, v)
        filled = true
      }
    }
    const connectorEnd = 98
    const lx = 320 + connectorEnd * cos, lyy = 320 + connectorEnd * sin
    out.push({ x, y, tx, ty, ly, anchor, color, value, filled, label: d.label, lx, lyy })
  }
  return out
})

const LABELS = {
  label: '口径',
  rawYears: '折算年限（未封顶）',
  usedYears: '计发年限',
  monthlyWage: '月工资',
  baseWage: '计发基数',
  capApplied: '是否触发 3 倍封顶',
  capBaseWage: '3 倍封顶基数',
  severance: '经济补偿',
  noticePay: '代通知金',
  total: '合计',
  grade: '伤残等级',
  months: '计发月数',
  amount: '补助金',
  deposit: '押金',
  unpaidRent: '欠租',
  damages: '损坏赔偿',
  contractPenalty: '合同违约金',
  actualLoss: '实际损失',
  maxReferencePenalty: '违约金参考上限',
  adjustedPenalty: '调整后违约金',
  penaltyReduced: '违约金是否酌减',
  rawRefund: '直接计算可退',
  refund: '估算可退',
}
function resultLabel(key) {
  return LABELS[key] || key
}
function formatResult(key, value) {
  if (value === null || value === undefined) return '—'
  if (typeof value === 'boolean') return value ? '是' : '否'
  if (key === 'label') return value
  if (typeof value === 'number') return money(value)
  return String(value)
}

function switchRule(key) {
  active.value = key
  result.value = null
  err.value = ''
  nextTick(() => calculate(true))
}

function requiredOk() {
  if (active.value === 'severance_cn') return forms.severance.monthlyWage > 0
  if (active.value === 'work_injury_cn') return forms.injury.monthlyWage > 0
  return forms.rent.deposit > 0
}

function scheduleAuto() {
  if (autoTimer) clearTimeout(autoTimer)
  if (!requiredOk()) { result.value = null; return }
  autoTimer = setTimeout(() => calculate(true), 500)
}
watch(forms, scheduleAuto, { deep: true })
watch(active, () => { result.value = null; err.value = '' })

async function calculate(silent) {
  if (!activeRule.value) return
  if (!requiredOk()) {
    if (!silent) err.value = '请先把必填参数填好（工资 / 押金需大于 0）'
    return
  }
  err.value = silent ? err.value : ''
  if (!silent) loading.value = true
  try {
    const input = { ...forms[active.value === 'severance_cn' ? 'severance' : active.value === 'work_injury_cn' ? 'injury' : 'rent'] }
    Object.keys(input).forEach(k => {
      if (input[k] === '' || input[k] === undefined) delete input[k]
    })
    const r = await postApi('/api/htlb/calc/' + active.value, input)
    result.value = r
    pulseKey.value++
    if (!silent) err.value = ''
  } catch (x) {
    if (!silent) err.value = '计算失败：' + x.message
  } finally {
    loading.value = false
  }
}

async function loadRules() {
  try {
    rules.value = await api('/api/htlb/calc/rules') || []
    if (rules.value.length && !rules.value.some(r => r.ruleKey === active.value)) {
      active.value = rules.value[0].ruleKey
    }
    nextTick(() => calculate(true))
  } catch (x) {
    console.warn('算账规则加载失败', x)
  }
}
onMounted(loadRules)
</script>

<style scoped>
/* 页头章节 */
.calc-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 20px;
  margin: 8px 0 20px;
}
.chapter {
  display: flex;
  gap: 14px;
  align-items: flex-start;
}
.chapter-glyph {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 46px;
  height: 46px;
  border: 1px solid rgba(232, 195, 74, 0.5);
  border-radius: 8px;
  color: #e8c34a;
  font-size: 22px;
  box-shadow: 0 0 18px rgba(232, 195, 74, 0.15) inset;
  margin-top: 4px;
}
.calc-head h1 {
  margin: 0 0 4px;
  font-size: 27px;
  color: #e8c34a;
  text-shadow: 0 0 18px rgba(232, 195, 74, 0.3);
}
.calc-head p {
  margin: 0;
  color: #9d8f6d;
  font-size: 14px;
}
.ghost-btn {
  margin-top: 6px;
  padding: 8px 16px;
  border: 1px solid rgba(232, 195, 74, 0.4);
  border-radius: 999px;
  color: #cfc08c;
  text-decoration: none;
  font-size: 13px;
  white-space: nowrap;
}
.ghost-btn:hover {
  border-color: #e8c34a;
  color: #e8c34a;
  box-shadow: 0 0 14px rgba(232, 195, 74, 0.18);
}

/* 三枚卦章切换 */
.seals {
  display: flex;
  gap: 12px;
  margin-bottom: 18px;
  flex-wrap: wrap;
}
.seal {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 9px 18px 9px 12px;
  background: #14110a;
  border: 1px solid #33270e;
  border-radius: 10px;
  color: #b6a77a;
  font-family: inherit;
  font-size: 14px;
  cursor: pointer;
  transition: all 0.15s ease;
}
.seal-num {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 30px;
  height: 30px;
  border: 1px solid #55431a;
  border-radius: 6px;
  color: #cfa14a;
  font-size: 14px;
  background: #1a150a;
}
.seal:hover {
  border-color: #6b5522;
  color: #e0d3a8;
}
.seal.active {
  border-color: #e8c34a;
  color: #f0e2b0;
  box-shadow: 0 0 16px rgba(232, 195, 74, 0.22);
}
.seal.active .seal-num {
  background: #2b2007;
  border-color: #cfa14a;
  color: #f3dd8d;
}

/* 布局 */
.split.calc-grid {
  grid-template-columns: minmax(0, 0.92fr) minmax(0, 1.08fr);
}
.calc-panel {
  background: var(--card);
  border-color: var(--line);
}
.disk-panel {
  position: sticky;
  top: 78px;
  background:
    radial-gradient(640px 340px at 50% 0%, rgba(122, 94, 18, 0.12) 0%, rgba(0, 0, 0, 0) 70%),
    #100e08;
  border-color: #2c2514;
}

/* 表单 */
.panel-tag {
  display: flex;
  align-items: baseline;
  gap: 10px;
  padding-bottom: 12px;
  margin-bottom: 16px;
  border-bottom: 1px dashed #33290f;
}
.panel-tag > span {
  flex: none;
  font-size: 12px;
  letter-spacing: 2px;
  color: #cfa14a;
}
.panel-tag code {
  font-family: Consolas, monospace;
  font-size: 13px;
  color: #d9c98e;
}
.f-label {
  display: flex;
  flex-direction: column;
  gap: 5px;
  font-size: 13px;
  color: #9d8f6d;
}
.f-label > span {
  font-weight: 600;
  color: #d6cba2;
}
.f-label input,
.f-label select {
  padding: 9px 12px;
  border: 1px solid #3a2f14;
  border-radius: 8px;
  background: #17130b;
  color: #efe7d2;
  font-family: inherit;
  font-size: 14px;
  outline: none;
}
.f-label input::placeholder {
  color: #6e6450;
}
.f-label input:focus,
.f-label select:focus {
  border-color: #cfa14a;
  box-shadow: 0 0 10px rgba(232, 195, 74, 0.15);
}
.calc-panel .check-label {
  font-size: 13px;
  color: #d6cba2;
}
.calc-panel .check-label input {
  accent-color: #cfa14a;
}
.cast-btn {
  padding: 11px 20px;
  border: 1px solid #cfa14a;
  border-radius: 10px;
  background: linear-gradient(180deg, #2b2007, #1a1406);
  color: #f3dd8d;
  font-family: inherit;
  font-size: 14.5px;
  letter-spacing: 1px;
  cursor: pointer;
  box-shadow: 0 0 16px rgba(232, 195, 74, 0.14);
  transition: all 0.15s ease;
}
.cast-btn:hover:not(:disabled) {
  background: linear-gradient(180deg, #3a2b09, #241b07);
  box-shadow: 0 0 22px rgba(232, 195, 74, 0.3);
}
.cast-btn:disabled {
  opacity: 0.55;
  cursor: not-allowed;
}
.calc-error {
  margin-top: 12px;
  color: #d96a6a;
  font-size: 13.5px;
}
.calc-error::before {
  content: '⚠ ';
}

/* 盘面 */
.disk {
  display: block;
  width: 100%;
  max-width: 640px;
  margin: 6px auto 0;
}
.disk-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 12px;
  margin-bottom: 4px;
}
.disk-chapter {
  display: flex;
  gap: 12px;
  align-items: center;
}
.disk-num {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 40px;
  height: 40px;
  border: 1px solid rgba(232, 195, 74, 0.55);
  border-radius: 6px;
  color: #e8c34a;
  font-size: 19px;
  text-shadow: 0 0 10px rgba(232, 195, 74, 0.4);
}
.disk-titles {
  display: flex;
  flex-direction: column;
  gap: 2px;
}
.disk-titles b {
  color: #f0e2b0;
  font-size: 17px;
}
.disk-titles a {
  color: #a79a6f;
  font-size: 12px;
  text-decoration: none;
}
.disk-titles a:hover {
  color: #e8c34a;
}
.disk-side {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  gap: 3px;
  color: #77704f;
  font-size: 12px;
  font-variant-numeric: tabular-nums;
}
.disk-side .caliber {
  color: #cfa14a;
}
.verify-line {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  margin-top: 2px;
}
.verify-line i {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: currentColor;
  box-shadow: 0 0 8px currentColor;
  flex: none;
}
.verify-line.vl-ok {
  color: #6ec48c;
}
.verify-line.vl-warn {
  color: #e8c34a;
}
.verify-line.vl-bad {
  color: #d96a6a;
}
.verify-line.vl-dim {
  color: #8d805f;
}
.ring-glow {
  animation: ringBreath 3.2s ease-in-out infinite;
}
@keyframes ringBreath {
  0%, 100% { opacity: 0.14; }
  50% { opacity: 0.3; }
}

.core-group .core {
  filter: drop-shadow(0 0 18px rgba(232, 195, 74, 0.35));
}
.core-group .core-value {
  fill: #2c1f04;
  font-size: 30px;
  font-weight: 700;
  font-family: Georgia, 'Source Han Serif SC', serif;
}
.core-group .core-value.small {
  font-size: 22px;
}
.core-group .core-value.core-empty {
  fill: #2c1f04;
  font-weight: 700;
}
.core-group .core-sub {
  fill: #3d2e06;
  font-size: 13px;
  letter-spacing: 1px;
  font-weight: 600;
}
.core-group.popped {
  animation: corePop 0.9s ease-out;
  transform-box: fill-box;
  transform-origin: center;
}
@keyframes corePop {
  0% { transform: scale(0.86); opacity: 0.4; }
  60% { transform: scale(1.05); opacity: 1; }
  100% { transform: scale(1); }
}
.net line {
  transition: all 0.25s ease;
}
.net circle {
  transition: all 0.25s ease;
}

/* 图例 */
.legend {
  display: flex;
  flex-wrap: wrap;
  gap: 10px 18px;
  justify-content: center;
  padding: 8px 0 4px;
  border-bottom: 1px dashed #33290f;
  font-size: 12.5px;
  color: #9d8f6d;
}
.legend .lg {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}
.legend .lg i {
  font-style: normal;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 22px;
  height: 22px;
  border-radius: 50%;
  border: 1px solid var(--c);
  color: var(--c);
  font-size: 12px;
}

/* 结果明细 */
.subhead {
  margin: 16px 0 8px;
  font-size: 14px;
  letter-spacing: 2px;
  color: #cfa14a;
}
.kv-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 6px 16px;
}
.kv {
  display: flex;
  justify-content: space-between;
  gap: 10px;
  padding: 4px 0;
  border-bottom: 1px dashed #241e10;
  font-size: 13px;
}
.kv span {
  color: #9d8f6d;
}
.kv strong {
  color: #e7d9ae;
  font-variant-numeric: tabular-nums;
}
.trace-list {
  margin: 4px 0 12px;
  padding: 0;
  list-style: none;
  counter-reset: tr;
  font-size: 13px;
  color: #c9bd97;
}
.trace-list li {
  counter-increment: tr;
  padding: 6px 0 6px 30px;
  border-left: 2px solid #4a3b16;
  margin-left: 10px;
  position: relative;
}
.trace-list li::before {
  content: counter(tr, cjk-ideographic);
  position: absolute;
  left: 2px;
  top: 6px;
  width: 20px;
  height: 20px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border: 1px solid #55431a;
  border-radius: 50%;
  font-size: 11px;
  color: #cfa14a;
  background: #17130b;
}
.trace-list li + li {
  margin-top: 6px;
}
.source-box {
  border: 1px solid #33290f;
  border-radius: 10px;
  padding: 10px 14px;
  background: #14110a;
  font-size: 13px;
}
.source-head {
  font-size: 12px;
  letter-spacing: 1px;
  color: #cfa14a;
  margin-bottom: 4px;
}
.source-box a {
  color: #d9c98e;
  word-break: break-all;
  text-decoration: none;
}
.source-box a:hover {
  color: #e8c34a;
}
.disk-empty {
  padding: 22px 0 8px;
  text-align: center;
  color: #8d805f;
  font-size: 13px;
}

@media (max-width: 900px) {
  .split.calc-grid {
    grid-template-columns: 1fr;
  }
  .disk-panel {
    position: static;
  }
  .calc-head {
    flex-direction: column;
  }
}
</style>
