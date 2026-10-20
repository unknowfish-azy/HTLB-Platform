<template>
  <div>
    <div class="page-head">
      <div>
        <h1>决策记录</h1>
        <p>把“当时为什么这么选”写下来。预期成本/收益、证据、复盘日期都留在同一条记录里。</p>
      </div>
      <router-link to="/calc" class="btn ghost">先算一笔账 →</router-link>
    </div>

    <div class="split">
      <section class="panel">
        <h2>新建决策</h2>
        <form class="form" @submit.prevent="create">
          <label class="field-label">
            <span>要决定什么？</span>
            <textarea v-model="form.question" rows="2" required
              placeholder="例：要不要花 3000 元报一个健身私教课？"></textarea>
          </label>

          <label class="field-label">
            <span>背景 / 约束</span>
            <textarea v-model="form.contextText" rows="3"
              placeholder="收入、时间、家庭情况、已经试过什么……"></textarea>
          </label>

          <label class="field-label">
            <span>我倾向的选择</span>
            <input v-model="form.chosenOption" required placeholder="例：先买 10 节课试试" />
          </label>

          <div class="form-grid">
            <label class="field-label">
              <span>预期成本（元）</span>
              <input v-model.number="form.expectedCost" type="number" min="0" step="0.01" placeholder="可空" />
            </label>
            <label class="field-label">
              <span>预期收益（元）</span>
              <input v-model.number="form.expectedBenefit" type="number" min="0" step="0.01" placeholder="可空" />
            </label>
          </div>

          <label class="field-label">
            <span>信心 {{ form.confidence }} / 100</span>
            <input v-model.number="form.confidence" type="range" min="0" max="100" />
          </label>

          <div class="form-grid">
            <label class="field-label">
              <span>复盘日期</span>
              <input v-model="form.reviewAt" type="date" />
            </label>
            <label class="field-label">
              <span>关联证据 entryKey</span>
              <input v-model="evidenceKeys" placeholder="s01e01, s07e01" />
            </label>
          </div>
          <p class="hint" v-if="route.query.title">已带入：{{ route.query.entry }} · {{ route.query.title }}</p>

          <div class="form-actions">
            <button class="btn primary" type="submit" :disabled="saving">{{ saving ? '保存中…' : '保存决策' }}</button>
            <span class="hint">匿名记录，只存在当前浏览器标识下</span>
          </div>
          <div v-if="err" class="error">{{ err }}</div>
        </form>
      </section>

      <section class="panel">
        <div class="panel-head">
          <h2>我的记录</h2>
          <button class="btn ghost small" @click="loadList">刷新</button>
        </div>
        <div v-if="loading" class="empty">加载中…</div>
        <div v-else-if="!rows.length" class="empty">
          还没有记录。先从一个真实的小决定开始，比收藏一堆建议更有用。
        </div>
        <div v-else class="decision-list">
          <article v-for="d in rows" :key="d.id" class="decision-row"
            @click="$router.push('/decisions/' + d.id)">
            <div class="decision-row-head">
              <span :class="['status', 'status-' + d.status]">{{ d.status === 'reviewed' ? '已复盘' : '待复盘' }}</span>
              <span v-if="isDue(d)" class="due">到复盘日了</span>
              <span class="decision-date">{{ (d.createdAt || '').slice(0, 10) }}</span>
            </div>
            <h3>{{ d.question }}</h3>
            <p class="decision-option" v-if="d.chosenOption">→ {{ d.chosenOption }}</p>
            <div class="decision-meta">
              <span v-if="d.expectedCost !== null">成本 {{ money(d.expectedCost) }}</span>
              <span v-if="d.expectedBenefit !== null">收益 {{ money(d.expectedBenefit) }}</span>
              <span>信心 {{ d.confidence }}</span>
              <span v-if="d.reviewAt">复盘 {{ d.reviewAt }}</span>
            </div>
          </article>
        </div>
        <div v-if="listErr" class="error">{{ listErr }}</div>
      </section>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { requestApi, postApi, anonHeaders } from '../api.js'

const route = useRoute()
const router = useRouter()
const rows = ref([])
const loading = ref(false)
const saving = ref(false)
const err = ref('')
const listErr = ref('')
const evidenceKeys = ref(typeof route.query.entry === 'string' ? route.query.entry : '')

const defaultReview = () => {
  const d = new Date()
  d.setDate(d.getDate() + 30)
  return d.toISOString().slice(0, 10)
}

const form = ref({
  question: '',
  contextText: '',
  chosenOption: '',
  expectedCost: null,
  expectedBenefit: null,
  confidence: 60,
  reviewAt: defaultReview(),
})

function money(v) {
  if (v === null || v === undefined || v === '') return '—'
  return Number(v).toLocaleString('zh-CN', { maximumFractionDigits: 2 })
}

function isDue(d) {
  return d.status !== 'reviewed' && d.reviewAt && d.reviewAt <= new Date().toISOString().slice(0, 10)
}

async function loadList() {
  loading.value = true
  listErr.value = ''
  try {
    rows.value = await requestApi('/api/htlb/decisions', { headers: anonHeaders(), params: { limit: 50 } }) || []
  } catch (x) {
    listErr.value = '加载失败：' + x.message
  } finally {
    loading.value = false
  }
}

async function create() {
  err.value = ''
  saving.value = true
  try {
    const entryKeys = evidenceKeys.value
      .split(/[,，\s]+/)
      .map(s => s.trim())
      .filter(Boolean)
    const payload = {
      ...form.value,
      expectedCost: form.value.expectedCost === '' ? null : form.value.expectedCost,
      expectedBenefit: form.value.expectedBenefit === '' ? null : form.value.expectedBenefit,
      entryKeys,
    }
    const created = await postApi('/api/htlb/decisions', payload, anonHeaders())
    router.push('/decisions/' + created.id)
  } catch (x) {
    err.value = '保存失败：' + x.message
  } finally {
    saving.value = false
  }
}

onMounted(loadList)
</script>
