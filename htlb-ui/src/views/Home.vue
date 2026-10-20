<template>
  <div>
    <section class="hero">
      <h1>该不该做，先查证据再花钱</h1>
      <p>765 条带证据等级的生活建议 · 每条都能指回第几节第几条 · 四口径(死亡率/时间/钱/自由)分列，不混排</p>
    </section>

    <div class="searchbar">
      <input
        v-model="q"
        placeholder="试试:被裁了 / 安全带 / 押金 / 喝酒 / 桶装水…"
        @keydown.enter="runSearch"
      />
      <button @click="runSearch">查一查</button>
    </div>

    <div class="filters">
      <span>过滤:</span>
      <select v-model="fGrade">
        <option value="">证据等级(全部)</option>
        <option value="A">A ·大型试验</option>
        <option value="B">B · 观察研究</option>
        <option value="C">C · 个案/推断</option>
      </select>
      <select v-model="fRatio">
        <option value="">收益(全部)</option>
        <option value="大">大</option>
        <option value="中">中</option>
        <option value="小">小</option>
      </select>
      <select v-model="fMoney">
        <option value="">花多少·钱(全部)</option>
        <option value="0">0 元</option>
        <option value="少">少</option>
        <option value="多">多</option>
      </select>
      <select v-model="fScope">
        <option value="">口径(全部)</option>
        <option value="死亡率">死亡率</option>
        <option value="时间">时间</option>
        <option value="金钱">金钱</option>
        <option value="自由">自由</option>
      </select>
      <select v-model="fWill">
        <option value="">花多少·毅力(全部)</option>
        <option value="否">否</option>
        <option value="些">些</option>
        <option value="是">是</option>
      </select>
      <label><input type="checkbox" v-model="fDispute" /> 只看带争议标注的</label>
      <button class="tag right-gap" @click="lucky">随便一条</button>
    </div>

    <div v-if="err" class="error">{{ err }}</div>
    <div v-else-if="!loading && rows.length === 0" class="empty">
      没查到相关条目——书里没写的东西，这里也不会编出来。
    </div>
    <p v-if="total" style="color: var(--ink-soft); font-size: 13px;">共 {{ total }} 条命中</p>

    <div class="results">
      <article v-for="e in rows" :key="e.id" class="card" @click="go(e)">
        <div class="card-head">
          <span :class="['grade', 'grade-' + e.grade]">{{ e.grade }}</span>
          <span class="tag" v-if="e.scope">{{ e.scope }}</span>
          <span class="tag tag-cost">钱={{ e.costMoney }}</span>
          <span class="tag tag-cost">时间={{ e.costTime }}</span>
          <span class="tag tag-cost">毅力={{ e.costWill }}</span>
          <span class="tag">收益={{ e.ratio }}</span>
          <span v-if="e.isDispute" class="dispute"></span>
          <span class="card-key">{{ e.sectionNo }}.{{ e.entryNo }}</span>
        </div>
        <h3 class="card-title">{{ e.title }}</h3>
        <p class="card-plain">{{ e.plain }}</p>
        <div class="card-more">{{ e.sectionTitle }} · 点击看完整证据链(收益数字/来源文献)</div>
      </article>
    </div>
  </div>
</template>

<script setup>
import { ref, watch, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { pageApi, api } from '../api.js'

const route = useRoute()
const router = useRouter()
const q = ref(route.query.q || '')
const fGrade = ref('')
const fRatio = ref('')
const fMoney = ref('')
const fWill = ref('')
const fScope = ref('')
const fDispute = ref(false)
const rows = ref([])
const total = ref(0)
const loading = ref(false)
const err = ref('')

function filterParams(extra = {}) {
  return {
    q: q.value,
    grade: fGrade.value,
    ratio: fRatio.value,
    costMoney: fMoney.value,
    costWill: fWill.value,
    scope: fScope.value,
    isDispute: fDispute.value ? 1 : '',
    ...extra,
  }
}

async function runSearch() {
  loading.value = true
  err.value = ''
  if (q.value) router.replace({ query: { q: q.value } })
  else if (route.query.q) router.replace({ query: {} })
  try {
    const { total: t, rows: r } = await pageApi('/api/htlb/search', filterParams({ pageNum: 1, pageSize: 20 }))
    total.value = t
    rows.value = r
  } catch (e) {
    err.value = '查询失败: ' + e.message
  } finally {
    loading.value = false
  }
}

function go(e) {
  router.push('/entry/' + e.entryKey)
}

async function lucky() {
  try {
    const sections = await api('/api/htlb/sections')
    const s = sections[Math.floor(Math.random() * sections.length)]
    const { rows: r } = await pageApi('/api/htlb/entries', { sectionNo: s.sectionNo, pageSize: 1 })
    if (r.length) go(r[0])
  } catch (e) {
    err.value = e.message
  }
}

watch([fGrade, fRatio, fMoney, fWill, fScope, fDispute], runSearch)
onMounted(runSearch)
</script>
