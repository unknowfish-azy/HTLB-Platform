<template>
  <div>
    <div class="backline">
      <router-link to="/decisions">← 决策记录</router-link>
      <span v-if="d"> · #{{ d.id }}</span>
    </div>

    <div v-if="err" class="error">{{ err }}</div>
    <div v-if="loading" class="empty">加载中…</div>

    <div v-if="d" class="detail">
      <div class="page-head">
        <div>
          <h1>{{ d.question }}</h1>
          <p class="muted" v-if="d.contextText">{{ d.contextText }}</p>
        </div>
        <div class="head-badges">
          <span :class="['status', 'status-' + d.status]">{{ d.status === 'reviewed' ? '已复盘' : '待复盘' }}</span>
          <span v-if="isDue" class="due">到复盘日了</span>
          <button class="btn danger small" @click="remove">删除</button>
        </div>
      </div>

      <section v-if="d" class="panel chain-panel">
        <div class="chain-head">
          <span class="chain-tag">决</span>
          <div class="chain-title">
            <b>决策链</b>
            <span>{{ (d.createdAt || '').slice(0, 10) }} 建立 →
              {{ d.review ? (d.review.reviewedAt || '').slice(0, 10) + ' 复盘' : '未复盘' }}</span>
          </div>
        </div>
        <svg class="chain" viewBox="0 0 980 340" role="img" aria-label="决策链">
          <defs>
            <radialGradient id="chainCore" cx="50%" cy="42%" r="68%">
              <stop offset="0%" stop-color="#f9ecc2" />
              <stop offset="42%" stop-color="#d9ad3c" />
              <stop offset="100%" stop-color="#211806" />
            </radialGradient>
            <marker id="chainArrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7"
              orient="auto-start-reverse">
              <path d="M 0 0 L 10 5 L 0 10 z" fill="#cfa14a" />
            </marker>
          </defs>

          <!-- 主链：建立 → 选定 → 复盘 -->
          <line x1="196" y1="170" x2="418" y2="170" stroke="#cfa14a" stroke-opacity="0.75"
            stroke-width="1.6" marker-end="url(#chainArrow)" class="chain-flow" />
          <line x1="556" y1="170" x2="778" y2="170" stroke="#cfa14a" stroke-opacity="0.75"
            stroke-width="1.6" marker-end="url(#chainArrow)" class="chain-flow" />

          <!-- 节点一：建立 -->
          <circle cx="130" cy="170" r="64" fill="url(#chainCore)" class="chain-core" />
          <text x="130" y="178" text-anchor="middle" class="chain-char">建</text>
          <path v-if="d.confidence" :d="gaugePath(130, 170, 76, d.confidence / 100)" fill="none"
            stroke="#e8c34a" stroke-width="3.5" stroke-linecap="round" />
          <text x="130" y="112" text-anchor="middle" class="chain-label">{{ d.confidence }}/100</text>
          <text x="196" y="238" text-anchor="middle" class="chain-gauge">信心</text>
          <text x="130" y="288" text-anchor="middle" class="chain-fine">
            预期 {{ money(d.expectedCost) }} / {{ money(d.expectedBenefit) }}
          </text>

          <!-- 节点二：选定 -->
          <circle cx="490" cy="170" r="58" fill="url(#chainCore)" class="chain-core" />
          <text x="490" y="178" text-anchor="middle" class="chain-char">决</text>
          <text x="490" y="254" text-anchor="middle" class="chain-opt">{{ (d.chosenOption || '未记录').slice(0, 10) }}</text>
          <text x="490" y="288" text-anchor="middle" class="chain-fine">选定方案</text>

          <!-- 证据分支星（点击跳条目） -->
          <g v-for="(ev, i) in evidenceNodes" :key="'ev' + i" class="chain-ev" @click="goEntry(ev)">
            <line :x1="ev.lx" :y1="ev.ly" :x2="ev.x" :y2="ev.y" :stroke="ev.color" stroke-opacity="0.55"
              stroke-width="1.2" />
            <circle :cx="ev.x" :cy="ev.y" r="5" :fill="ev.color" opacity="0.2" />
            <circle :cx="ev.x" :cy="ev.y" r="2.6" :fill="ev.color" />
            <text :x="ev.tx" :y="ev.ty" text-anchor="middle" :fill="ev.color" font-size="12"
              font-weight="600">{{ ev.grade }}</text>
            <text :x="ev.tx" :y="ev.ty + 15" text-anchor="middle" fill="#9d8f6d" font-size="10.5">{{
              ev.entryKey }}</text>
            <circle :cx="ev.x" :cy="ev.y" r="16" class="hit" />
          </g>

          <!-- 节点三：复盘 -->
          <circle v-if="d.review" cx="850" cy="170" r="64" fill="url(#chainCore)" class="chain-core" />
          <circle v-else cx="850" cy="170" r="64" fill="none" stroke="#3a2f14" stroke-width="2"
            stroke-dasharray="5 6" />
          <text x="850" y="178" text-anchor="middle" :class="['chain-char', { dim: !d.review }]">复</text>
          <path v-if="d.review" :d="gaugePath(850, 170, 76, (d.review.satisfaction || 0) / 100)" fill="none"
            :stroke="outcomeColor(d.review.outcome)" stroke-width="3.5" stroke-linecap="round" />
          <text x="850" y="112" text-anchor="middle"
            :style="{ fill: d.review ? outcomeColor(d.review.outcome) : '#8d805f' }" class="chain-label">
            {{ d.review ? outcomeLabel(d.review.outcome) : '待复盘' }}
          </text>
          <text v-if="d.review" x="916" y="238" text-anchor="middle" class="chain-gauge">满意度</text>
          <text v-else x="916" y="238" text-anchor="middle" class="chain-gauge dim">复盘日</text>
          <text x="850" y="288" text-anchor="middle" class="chain-fine">
            {{ d.review
              ? '实际 ' + money(d.review.actualCost) + ' / ' + money(d.review.actualBenefit)
              : (d.reviewAt ? d.reviewAt + ' 到复盘日' : '未设置复盘日') }}
          </text>
        </svg>
      </section>

      <div class="split">
        <section class="panel">
          <h2>当时的选择</h2>
          <div class="choice-box">
            <div class="choice-label">选定方案</div>
            <div class="choice-value">{{ d.chosenOption || '—' }}</div>
          </div>

          <div class="kv-grid">
            <div class="kv"><span>预期成本</span><strong>{{ money(d.expectedCost) }}</strong></div>
            <div class="kv"><span>预期收益</span><strong>{{ money(d.expectedBenefit) }}</strong></div>
            <div class="kv"><span>信心</span><strong>{{ d.confidence }} / 100</strong></div>
            <div class="kv"><span>复盘日期</span><strong>{{ d.reviewAt || '未设置' }}</strong></div>
            <div class="kv"><span>建立时间</span><strong>{{ (d.createdAt || '').slice(0, 16) }}</strong></div>
            <div class="kv"><span>最近更新</span><strong>{{ (d.updatedAt || '').slice(0, 16) }}</strong></div>
          </div>

          <h3 class="subhead">引用证据</h3>
          <div v-if="!d.evidence || !d.evidence.length" class="empty small-empty">
            没有关联条目。可以回到检索页，在条目详情点“用这条做决策”。
          </div>
          <div v-else class="evidence-list">
            <router-link v-for="ev in d.evidence" :key="ev.id" :to="'/entry/' + ev.entryKey" class="evidence-row">
              <span :class="['grade', 'grade-' + ev.grade]">{{ ev.grade }}</span>
              <span class="evidence-title">{{ ev.title }}</span>
              <span class="card-key">{{ ev.entryKey }}</span>
            </router-link>
          </div>
        </section>

        <section class="panel">
          <h2>{{ d.review ? '复盘' : '到点复盘' }}</h2>
          <div v-if="d.review" class="review-summary">
            <div class="kv-grid">
              <div class="kv"><span>实际成本</span><strong>{{ money(d.review.actualCost) }}</strong></div>
              <div class="kv"><span>实际收益</span><strong>{{ money(d.review.actualBenefit) }}</strong></div>
              <div class="kv"><span>结果</span><strong>{{ outcomeLabel(d.review.outcome) }}</strong></div>
              <div class="kv"><span>满意度</span><strong>{{ d.review.satisfaction }} / 100</strong></div>
            </div>
            <p v-if="d.review.note" class="review-note">{{ d.review.note }}</p>
            <p class="hint">复盘于 {{ d.review.reviewedAt }}</p>
          </div>

          <form class="form review-form" @submit.prevent="submitReview">
            <h3 class="subhead">{{ d.review ? '更新复盘' : '填写复盘' }}</h3>
            <div class="form-grid">
              <label class="field-label">
                <span>实际成本（元）</span>
                <input v-model.number="review.actualCost" type="number" min="0" step="0.01" />
              </label>
              <label class="field-label">
                <span>实际收益（元）</span>
                <input v-model.number="review.actualBenefit" type="number" min="0" step="0.01" />
              </label>
            </div>
            <label class="field-label">
              <span>结果</span>
              <select v-model="review.outcome">
                <option value="better">比预期好</option>
                <option value="as_expected">符合预期</option>
                <option value="worse">比预期差</option>
                <option value="mixed">有好有坏</option>
              </select>
            </label>
            <label class="field-label">
              <span>满意度 {{ review.satisfaction }} / 100</span>
              <input v-model.number="review.satisfaction" type="range" min="0" max="100" />
            </label>
            <label class="field-label">
              <span>复盘笔记</span>
              <textarea v-model="review.note" rows="4" placeholder="实际发生了什么？下次会改哪一步？"></textarea>
            </label>
            <button class="btn primary" type="submit" :disabled="saving">{{ saving ? '保存中…' : '保存复盘' }}</button>
            <div v-if="reviewErr" class="error">{{ reviewErr }}</div>
          </form>
        </section>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { requestApi, postApi, deleteApi, anonHeaders } from '../api.js'

const route = useRoute()
const router = useRouter()
const d = ref(null)
const loading = ref(true)
const saving = ref(false)
const err = ref('')
const reviewErr = ref('')

const review = ref({
  actualCost: null,
  actualBenefit: null,
  outcome: 'as_expected',
  satisfaction: 60,
  note: '',
})

const isDue = computed(() => d.value && d.value.status !== 'reviewed' && d.value.reviewAt &&
  d.value.reviewAt <= new Date().toISOString().slice(0, 10))

const OUTCOMES = {
  better: '比预期好',
  as_expected: '符合预期',
  worse: '比预期差',
  mixed: '有好有坏',
}

function outcomeLabel(value) {
  return OUTCOMES[value] || value || '—'
}

const OUTCOME_COLORS = {
  better: '#6ec48c',
  as_expected: '#e8c34a',
  worse: '#d96a6a',
  mixed: '#6ea8e8',
}
function outcomeColor(v) {
  return OUTCOME_COLORS[v] || '#8d99ae'
}

const GRADE_COLORS = { A: '#6ec48c', B: '#cfa14a', C: '#8d99ae' }

function goEntry(ev) {
  if (ev && ev.entryKey) router.push('/entry/' + ev.entryKey)
}

function polar(cx, cy, r, deg) {
  const a = deg * Math.PI / 180
  return [cx + r * Math.cos(a), cy + r * Math.sin(a)]
}
/* 环形表盘：从 -135° 顺时针扫 270° * ratio */
function gaugePath(cx, cy, r, ratio) {
  const a0 = -135
  const a1 = a0 + 270 * Math.min(1, Math.max(0.02, ratio))
  const [x0, y0] = polar(cx, cy, r, a0)
  const [x1, y1] = polar(cx, cy, r, a1)
  return `M ${x0} ${y0} A ${r} ${r} 0 ${a1 - a0 > 180 ? 1 : 0} 1 ${x1} ${y1}`
}

/* 证据以星形分支挂在「选定」节点（490,170）上方 */
const evidenceNodes = computed(() => {
  const list = d.value?.evidence || []
  const n = list.length
  if (!n) return []
  const cx = 490, cy = 170, r = 132
  const a0 = -165, a1 = -15
  return list.slice(0, 5).map((ev, i) => {
    const ang = a0 + (a1 - a0) * (n === 1 ? 0.5 : i / (n - 1))
    const [x, y] = polar(cx, cy, r, ang)
    const [lx, ly] = polar(cx, cy, 74, ang)
    const [tx, ty] = polar(cx, cy, r + 26, ang)
    return {
      x, y, lx, ly, tx, ty,
      grade: ev.grade || '·',
      entryKey: ev.entryKey || '',
      color: GRADE_COLORS[ev.grade] || '#8d99ae',
    }
  })
})

function money(v) {
  if (v === null || v === undefined || v === '') return '—'
  return Number(v).toLocaleString('zh-CN', { maximumFractionDigits: 2 })
}

async function load(id) {
  loading.value = true
  err.value = ''
  try {
    d.value = await requestApi('/api/htlb/decisions/' + id, { headers: anonHeaders() })
    if (d.value.review) {
      review.value = {
        actualCost: d.value.review.actualCost,
        actualBenefit: d.value.review.actualBenefit,
        outcome: d.value.review.outcome || 'as_expected',
        satisfaction: d.value.review.satisfaction ?? 60,
        note: d.value.review.note || '',
      }
    }
  } catch (x) {
    err.value = '加载失败：' + x.message
  } finally {
    loading.value = false
  }
}

async function submitReview() {
  reviewErr.value = ''
  saving.value = true
  try {
    d.value = await postApi('/api/htlb/decisions/' + d.value.id + '/review', review.value, anonHeaders())
  } catch (x) {
    reviewErr.value = '保存失败：' + x.message
  } finally {
    saving.value = false
  }
}

async function remove() {
  if (!confirm('确定删除这条决策记录？删除后不可恢复。')) return
  try {
    await deleteApi('/api/htlb/decisions/' + d.value.id, anonHeaders())
    router.push('/decisions')
  } catch (x) {
    err.value = '删除失败：' + x.message
  }
}

watch(() => route.params.id, id => id && load(id))
onMounted(() => load(route.params.id))
</script>

<style scoped>
/* 决策链 · 暗盘面板 */
.chain-panel {
  background:
    radial-gradient(700px 300px at 50% 0%, rgba(122, 94, 18, 0.14) 0%, rgba(0, 0, 0, 0) 70%),
    #100e08;
  border-color: #2c2514;
  margin-bottom: 22px;
}
.chain-head {
  display: flex;
  align-items: center;
  gap: 12px;
}
.chain-tag {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 34px;
  height: 34px;
  border: 1px solid rgba(232, 195, 74, 0.55);
  border-radius: 6px;
  color: #e8c34a;
  font-size: 16px;
}
.chain-title {
  display: flex;
  align-items: baseline;
  gap: 12px;
  flex-wrap: wrap;
}
.chain-title b {
  color: #f0e2b0;
  font-size: 16px;
}
.chain-title span {
  color: #77704f;
  font-size: 12.5px;
  font-variant-numeric: tabular-nums;
}
.chain {
  display: block;
  width: 100%;
  margin-top: 6px;
}
.chain-core {
  filter: drop-shadow(0 0 16px rgba(232, 195, 74, 0.3));
}
.chain-char {
  fill: #2c1f04;
  font-size: 30px;
  font-weight: 700;
  font-family: Georgia, 'Source Han Serif SC', serif;
}
.chain-char.dim {
  fill: #6e5c33;
}
.chain-label {
  font-size: 14.5px;
  font-weight: 600;
  fill: #e7d9ae;
}
.chain-gauge {
  font-size: 12px;
  letter-spacing: 1px;
  fill: #9d8f6d;
}
.chain-gauge.dim {
  fill: #5c5238;
}
.chain-opt {
  font-size: 13.5px;
  font-weight: 600;
  fill: #e7d9ae;
}
.chain-fine {
  font-size: 12px;
  fill: #9d8f6d;
  font-variant-numeric: tabular-nums;
}
.chain-flow {
  stroke-dasharray: 7 5;
  animation: chainDash 1.6s linear infinite;
}
@keyframes chainDash {
  to { stroke-dashoffset: -12; }
}
.chain-ev {
  cursor: pointer;
}
.chain-ev .hit {
  fill: transparent;
  pointer-events: all;
}

@media (max-width: 700px) {
  .chain-fine, .chain-opt { font-size: 10.5px; }
}
</style>
