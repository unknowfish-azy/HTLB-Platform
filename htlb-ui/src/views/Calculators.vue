<template>
  <div>
    <div class="page-head">
      <div>
        <h1>算账</h1>
        <p>把法条里的“月数/倍数/上限”拆成可复核的算式。每个结果都带公式、参数来源和免责声明。</p>
      </div>
      <router-link to="/decisions" class="btn ghost">记一条决策 →</router-link>
    </div>

    <div class="tabs">
      <button v-for="r in rules" :key="r.ruleKey" :class="['tab', { active: active === r.ruleKey }]"
        @click="switchRule(r.ruleKey)">
        {{ r.name }}
      </button>
      <button v-if="!rules.length" class="tab active">算账规则</button>
    </div>

    <div class="split calc-layout">
      <section class="panel">
        <h2>{{ activeRule ? activeRule.name : '输入' }}</h2>
        <p v-if="activeRule" class="muted rule-formula">{{ activeRule.formula }}</p>

        <form v-if="active === 'severance_cn'" class="form" @submit.prevent="calculate">
          <div class="form-grid">
            <label class="field-label">
              <span>月工资（元）</span>
              <input v-model.number="forms.severance.monthlyWage" type="number" min="0" step="0.01" required />
            </label>
            <label class="field-label">
              <span>当地上年度职工月平均工资（元，可空）</span>
              <input v-model.number="forms.severance.localAvgWage" type="number" min="0" step="0.01" placeholder="填了才会应用 3 倍封顶" />
            </label>
          </div>
          <div class="form-grid">
            <label class="field-label">
              <span>工作年限 · 整年</span>
              <input v-model.number="forms.severance.years" type="number" min="0" step="1" required />
            </label>
            <label class="field-label">
              <span>零头 · 月（0-11）</span>
              <input v-model.number="forms.severance.months" type="number" min="0" max="11" step="1" />
            </label>
          </div>
          <label class="check-label">
            <input v-model="forms.severance.noticePay" type="checkbox" />
            <span>未提前 30 日书面通知，另算 1 个月代通知金（N+1）</span>
          </label>
          <button class="btn primary" type="submit" :disabled="loading">{{ loading ? '计算中…' : '计算经济补偿' }}</button>
        </form>

        <form v-else-if="active === 'work_injury_cn'" class="form" @submit.prevent="calculate">
          <label class="field-label">
            <span>伤残等级</span>
            <select v-model.number="forms.injury.grade">
              <option v-for="g in 10" :key="g" :value="g">{{ g }} 级</option>
            </select>
          </label>
          <label class="field-label">
            <span>本人工资（元）</span>
            <input v-model.number="forms.injury.monthlyWage" type="number" min="0" step="0.01" required />
          </label>
          <p class="hint">本人工资通常指受伤前 12 个月平均月缴费工资，上下限按当地规定。</p>
          <button class="btn primary" type="submit" :disabled="loading">{{ loading ? '计算中…' : '计算一次性伤残补助金' }}</button>
        </form>

        <form v-else class="form" @submit.prevent="calculate">
          <div class="form-grid">
            <label class="field-label">
              <span>押金（元）</span>
              <input v-model.number="forms.rent.deposit" type="number" min="0" step="0.01" required />
            </label>
            <label class="field-label">
              <span>实际损失（元，可空）</span>
              <input v-model.number="forms.rent.actualLoss" type="number" min="0" step="0.01" placeholder="不填则用欠租 + 损坏" />
            </label>
          </div>
          <div class="form-grid">
            <label class="field-label">
              <span>欠租（元）</span>
              <input v-model.number="forms.rent.unpaidRent" type="number" min="0" step="0.01" />
            </label>
            <label class="field-label">
              <span>损坏赔偿（元）</span>
              <input v-model.number="forms.rent.damages" type="number" min="0" step="0.01" />
            </label>
          </div>
          <label class="field-label">
            <span>合同约定违约金（元）</span>
            <input v-model.number="forms.rent.contractPenalty" type="number" min="0" step="0.01" />
          </label>
          <button class="btn primary" type="submit" :disabled="loading">{{ loading ? '计算中…' : '估算可退押金' }}</button>
        </form>

        <div v-if="err" class="error">{{ err }}</div>
      </section>

      <section class="panel result-panel">
        <h2>结果</h2>
        <div v-if="!result" class="empty">
          填完左边，点计算。结果会同时给出算式和来源，方便你复核。
        </div>
        <div v-else>
          <div class="calc-hero">
            <div class="calc-hero-label">{{ heroLabel }}</div>
            <div class="calc-hero-value">¥ {{ money(heroValue) }}</div>
            <div class="hint" v-if="result.ruleKey === 'severance_cn'">口径：{{ result.result.label }}</div>
            <div class="hint" v-else-if="result.ruleKey === 'rent_deposit_cn'">
              {{ result.result.penaltyReduced ? '违约金按参考上限酌减后' : '按合同直接计算' }}
            </div>
          </div>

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
              <span>来源</span>
              <span class="verify verify-reachable">规则参数</span>
            </div>
            <a :href="result.sourceUrl" target="_blank" rel="noreferrer">{{ result.sourceTitle || result.sourceUrl }}</a>
            <p class="hint">{{ result.disclaimer }}</p>
          </div>
        </div>
      </section>
    </div>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted, watch } from 'vue'
import { api, postApi } from '../api.js'

const rules = ref([])
const active = ref('severance_cn')
const loading = ref(false)
const result = ref(null)
const err = ref('')

const forms = reactive({
  severance: { monthlyWage: 10000, years: 3, months: 0, localAvgWage: null, noticePay: false },
  injury: { monthlyWage: 8000, grade: 9 },
  rent: { deposit: 5000, unpaidRent: 0, damages: 0, contractPenalty: 0, actualLoss: null },
})

const activeRule = computed(() => rules.value.find(r => r.ruleKey === active.value))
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

function money(v) {
  if (v === null || v === undefined || v === '') return '—'
  return Number(v).toLocaleString('zh-CN', { maximumFractionDigits: 2 })
}

function formatResult(key, value) {
  if (value === null || value === undefined) return '—'
  if (typeof value === 'boolean') return value ? '是' : '否'
  if (key === 'label') return value
  if (key === 'penaltyReduced') return value ? '是' : '否'
  if (typeof value === 'number') return money(value)
  return String(value)
}

function switchRule(key) {
  active.value = key
  result.value = null
  err.value = ''
}

async function loadRules() {
  try {
    rules.value = await api('/api/htlb/calc/rules') || []
    if (rules.value.length && !rules.value.some(r => r.ruleKey === active.value)) {
      active.value = rules.value[0].ruleKey
    }
  } catch (x) {
    console.warn('算账规则加载失败', x)
  }
}

async function calculate() {
  err.value = ''
  loading.value = true
  result.value = null
  try {
    const input = { ...forms[active.value === 'severance_cn' ? 'severance' : active.value === 'work_injury_cn' ? 'injury' : 'rent'] }
    Object.keys(input).forEach(k => {
      if (input[k] === '' || input[k] === undefined) delete input[k]
    })
    result.value = await postApi('/api/htlb/calc/' + active.value, input)
  } catch (x) {
    err.value = '计算失败：' + x.message
  } finally {
    loading.value = false
  }
}

watch(active, () => { result.value = null; err.value = '' })
onMounted(loadRules)
</script>
