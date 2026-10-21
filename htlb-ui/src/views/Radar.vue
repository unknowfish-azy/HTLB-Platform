<template>
  <div>
    <div class="page-head">
      <div>
        <h1>时效雷达</h1>
        <p>20 个高频官方来源按各自频率抓取。正文哈希变化会生成待复核事件，并把受影响条目列出来。</p>
      </div>
      <button class="btn primary" :disabled="checking" @click="checkNow">
        {{ checking ? '检查中…' : '检查到期来源' }}
      </button>
    </div>

    <div class="radar-stats">
      <div class="stat"><strong>{{ sources.length }}</strong><span>雷达来源</span></div>
      <div class="stat"><strong>{{ pendingTotal }}</strong><span>待复核变更</span></div>
      <div class="stat"><strong>{{ reachableCount }}</strong><span>来源可达</span></div>
      <div class="stat"><strong>{{ brokenCount }}</strong><span>抓取失败</span></div>
    </div>

    <div v-if="checkMsg" class="notice">{{ checkMsg }}</div>
    <div v-if="err" class="error">{{ err }}</div>

    <div class="split radar-layout">
      <section class="panel">
        <div class="panel-head">
          <h2>来源</h2>
          <span class="hint">每域名最多 2 个，避免单一站点刷屏</span>
        </div>
        <div class="table-wrap">
          <table class="data-table">
            <thead>
              <tr><th>来源</th><th>状态</th><th>条目</th><th>最后检查</th></tr>
            </thead>
            <tbody>
              <tr v-for="s in sources" :key="s.id">
                <td>
                  <a :href="s.url" target="_blank" rel="noreferrer" class="table-title">{{ s.title || s.url }}</a>
                  <div class="table-sub">{{ s.publisher }} · {{ s.domain }}</div>
                </td>
                <td>
                  <span :class="['verify', sourceClass(s)]">
                    {{ sourceLabel(s) }}
                  </span>
                </td>
                <td>{{ s.entryCount }}</td>
                <td class="nowrap">{{ s.lastCheckedAt || '未检查' }}</td>
              </tr>
            </tbody>
          </table>
          <div v-if="!sources.length" class="empty">还没有雷达来源。</div>
        </div>
      </section>

      <section class="panel">
        <div class="panel-head">
          <h2>变更事件</h2>
          <select v-model="changeStatus" @change="loadChanges">
            <option value="pending">待复核</option>
            <option value="">全部</option>
            <option value="confirmed">已确认</option>
            <option value="dismissed">已忽略</option>
          </select>
        </div>
        <div v-if="!changes.length" class="empty">这个筛选下没有变更。定时任务每天 04:30 检查最多 5 个到期来源。</div>
        <div v-else class="change-list">
          <article v-for="c in changes" :key="c.id" class="change-row">
            <div class="change-head">
              <span :class="['severity', 'severity-' + c.severity]">{{ severityLabel(c.severity) }}</span>
              <span :class="['status', 'status-' + c.status]">{{ changeStatusLabel(c.status) }}</span>
              <span class="decision-date">{{ c.createdAt }}</span>
            </div>
            <a :href="c.sourceUrl" target="_blank" rel="noreferrer" class="change-title">
              {{ c.sourcePublisher }} · {{ c.sourceTitle || c.sourceUrl }}
            </a>
            <p class="change-summary">{{ c.summary }}</p>
            <div class="change-meta">
              <router-link v-for="k in affectedKeys(c).slice(0, 4)" :key="k" :to="'/entry/' + k" class="chip">{{ k }}</router-link>
              <span v-if="affectedKeys(c).length > 4" class="hint">+{{ affectedKeys(c).length - 4 }} 条</span>
            </div>
            <div v-if="c.status === 'pending'" class="change-actions">
              <button class="btn small primary" @click="review(c, 'confirmed')">确认</button>
              <button class="btn small ghost" @click="review(c, 'dismissed')">忽略</button>
            </div>
            <p v-else-if="c.reviewedAt" class="hint">复核于 {{ c.reviewedAt }}</p>

            <!-- 逐字对比（懒加载） -->
            <div class="diff-box">
              <button class="btn small ghost diff-toggle" @click="toggleDiff(c)">
                {{ diffState(c.id).open ? '收起对比 ▲' : '逐字对比 ▼' }}
              </button>
              <div v-if="diffState(c.id).open" class="diff-body">
                <div v-if="diffState(c.id).loading" class="hint">正在计算差异…</div>
                <div v-else-if="diffState(c.id).err" class="error">{{ diffState(c.id).err }}</div>
                <template v-else-if="diffState(c.id).data">
                  <p v-if="!diffState(c.id).data.available" class="hint">不可对比：{{ diffState(c.id).data.reason }}</p>
                  <template v-else>
                    <div class="diff-stats">
                      <span class="ds add">+{{ diffState(c.id).data.stats.added }} 新增</span>
                      <span class="ds del">−{{ diffState(c.id).data.stats.removed }} 删除</span>
                      <span class="ds mod">{{ diffState(c.id).data.stats.modified }} 处改动</span>
                      <span class="ds eq">{{ diffState(c.id).data.stats.unchanged }} 段未变</span>
                      <span v-if="diffState(c.id).data.truncated" class="hint">超长部分已截断</span>
                    </div>
                    <p v-if="diffState(c.id).data.note" class="hint diff-note">{{ diffState(c.id).data.note }}</p>
                    <div class="diff-stream" spellcheck="false">
                      <template v-for="(b, i) in diffState(c.id).data.blocks" :key="i">
                        <span v-if="b.type === 'equal'" class="db eq">{{ eqlBrief(b.text) }}</span>
                        <span v-else-if="b.type === 'del'" class="db del">{{ b.text }}</span>
                        <span v-else-if="b.type === 'add'" class="db add">{{ b.text }}</span>
                        <span v-else class="db mod"><template v-for="(s, j) in b.segments" :key="j"><del
                          v-if="s.t === 'del'">{{ s.v }}</del><ins v-else-if="s.t === 'add'">{{ s.v }}</ins><span
                          v-else>{{ s.v }}</span></template></span>
                      </template>
                    </div>
                  </template>
                </template>
              </div>
            </div>
          </article>
        </div>
      </section>
    </div>

    <details class="remote-token">
      <summary>远程部署时填写雷达令牌</summary>
      <input v-model="radarToken" placeholder="X-Radar-Token（本机访问可留空）" @change="saveToken" />
    </details>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { api, requestApi } from '../api.js'

const sources = ref([])
const changes = ref([])
const pendingTotal = ref(0)
const changeStatus = ref('pending')
const checking = ref(false)
const err = ref('')
const checkMsg = ref('')
const radarToken = ref(localStorage.getItem('htlb_radar_token') || '')

const reachableCount = computed(() => sources.value.filter(s => s.lastHttpStatus >= 200 && s.lastHttpStatus < 300).length)
const brokenCount = computed(() => sources.value.filter(s =>
  (s.lastCheckedAt && !s.lastHttpStatus) || (s.lastHttpStatus && s.lastHttpStatus >= 400)).length)

function sourceLabel(s) {
  if (s.lastHttpStatus) return 'HTTP ' + s.lastHttpStatus
  return s.lastCheckedAt ? '抓取失败' : '未检查'
}

function sourceClass(s) {
  if (s.lastHttpStatus >= 200 && s.lastHttpStatus < 300) return 'verify-reachable'
  if ((s.lastCheckedAt && !s.lastHttpStatus) || s.lastHttpStatus >= 400) return 'verify-broken'
  return 'verify-unverified'
}

function authHeaders() {
  return radarToken.value ? { 'X-Radar-Token': radarToken.value } : {}
}

function saveToken() {
  if (radarToken.value) localStorage.setItem('htlb_radar_token', radarToken.value)
  else localStorage.removeItem('htlb_radar_token')
}

function affectedKeys(c) {
  return (c.affectedEntryKeys || '').split(',').map(s => s.trim()).filter(Boolean)
}

function severityLabel(v) {
  return { high: '高', medium: '中', low: '低' }[v] || v
}

function changeStatusLabel(v) {
  return { pending: '待复核', confirmed: '已确认', dismissed: '已忽略' }[v] || v
}

async function loadSources() {
  sources.value = await api('/api/htlb/radar/sources') || []
}

async function loadChanges() {
  const params = changeStatus.value ? { status: changeStatus.value } : {}
  changes.value = await api('/api/htlb/radar/changes', params) || []
}

async function loadPendingCount() {
  const pending = await api('/api/htlb/radar/changes', { status: 'pending' }) || []
  pendingTotal.value = pending.length
}

async function loadAll() {
  err.value = ''
  try {
    await Promise.all([loadSources(), loadChanges(), loadPendingCount()])
  } catch (x) {
    err.value = '加载失败：' + x.message
  }
}

async function checkNow() {
  checking.value = true
  checkMsg.value = ''
  err.value = ''
  try {
    const summary = await requestApi('/api/htlb/radar/check', {
      method: 'POST',
      params: { limit: 3 },
      headers: authHeaders(),
    })
    checkMsg.value = `检查 ${summary.checked} 个来源：${summary.changed} 个内容变化，${summary.failed} 个失败。`
    await loadAll()
  } catch (x) {
    err.value = '检查失败：' + x.message
  } finally {
    checking.value = false
  }
}

async function review(c, status) {
  try {
    await requestApi(`/api/htlb/radar/changes/${c.id}/review`, {
      method: 'POST',
      params: { status },
      headers: authHeaders(),
    })
    await loadChanges()
    await loadPendingCount()
  } catch (x) {
    err.value = '复核失败：' + x.message
  }
}

/* ---- 逐字 diff ---- */
const diffs = ref({})

function diffState(id) {
  if (!diffs.value[id]) diffs.value[id] = { open: false, loading: false, data: null, err: '' }
  return diffs.value[id]
}

async function toggleDiff(c) {
  const st = diffState(c.id)
  st.open = !st.open
  if (st.open && !st.data && !st.loading) {
    st.loading = true
    try {
      st.data = await api(`/api/htlb/radar/changes/${c.id}/diff`)
    } catch (x) {
      st.err = '差异加载失败：' + x.message
    } finally {
      st.loading = false
    }
  }
}

/* 未变段落太长时折叠展示，保住首尾各一小段 */
function eqlBrief(t) {
  if (!t) return ''
  if (t.length <= 110) return t
  return t.slice(0, 64) + ' ⋯ ' + t.slice(-44)
}

onMounted(loadAll)
</script>

<style scoped>
.diff-box {
  margin-top: 10px;
}
.diff-toggle {
  font-variant-numeric: tabular-nums;
}
.diff-body {
  margin-top: 8px;
}
.diff-stats {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  margin-bottom: 8px;
}
.ds {
  font-size: 12px;
  padding: 2px 8px;
  border-radius: 999px;
  border: 1px solid transparent;
  font-variant-numeric: tabular-nums;
}
.ds.add {
  color: #276b47;
  background: #e7f4ec;
  border-color: #bfe0cc;
}
.ds.del {
  color: #9c3636;
  background: #faecec;
  border-color: #e8c4c4;
}
.ds.mod {
  color: #7a5a14;
  background: #faf3e0;
  border-color: #e8d8ab;
}
.ds.eq {
  color: #5d6b7a;
  background: #eff2f5;
  border-color: #d7dee5;
}
.diff-note {
  margin: 0 0 8px;
}
.diff-stream {
  max-height: 420px;
  overflow: auto;
  padding: 12px 14px;
  border: 1px solid #dde3ea;
  border-radius: 10px;
  background: #fbfcfd;
  font-size: 13px;
  line-height: 1.9;
  white-space: pre-wrap;
  word-break: break-word;
}
.db {
  border-radius: 3px;
  padding: 1px 2px;
}
.db.eq {
  color: #7b8593;
}
.db.add {
  color: #14532d;
  background: #e2f3e9;
}
.db.del {
  color: #7f1d1d;
  background: #fbe4e4;
  text-decoration: line-through;
}
.db.mod del {
  color: #7f1d1d;
  background: #fbe4e4;
  text-decoration: line-through;
}
.db.mod ins {
  color: #14532d;
  background: #e2f3e9;
  text-decoration: none;
}
</style>
