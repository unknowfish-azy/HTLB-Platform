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
