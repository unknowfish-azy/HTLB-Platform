<template>
  <div>
    <div class="backline">
      <router-link to="/">← 回到检索</router-link>
      <span v-if="e"> · {{ e.sectionNo }}. {{ e.sectionTitle }}</span>
    </div>

    <div v-if="err" class="error">{{ err }}</div>
    <div v-if="e" class="detail">
      <h2>{{ e.title }}</h2>
      <div class="meta">
        <span :class="['grade', 'grade-' + e.grade]">{{ e.grade }}</span>
        <span class="tag" v-if="e.scope">{{ e.scope }}</span>
        <span class="tag tag-cost">钱={{ e.costMoney }}</span>
        <span class="tag tag-cost">时间={{ e.costTime }}</span>
        <span class="tag tag-cost">毅力={{ e.costWill }}</span>
        <span class="tag">收益={{ e.ratio }}</span>
        <span v-if="e.isDispute" class="dispute"></span>
        <span class="card-key">{{ e.entryKey }} · 收益单位随口径,四口径不可比</span>
      </div>

      <div class="actions">
        <button class="btn primary" @click="makeDecision">用这条做决策 →</button>
        <span class="hint">把 {{ e.entryKey }} 作为证据带入决策记录，复盘时能指回原文</span>
      </div>

      <section class="field" v-if="e.plain">
        <div class="f-label">说人话</div>
        <div class="f-plain">{{ e.plain }}</div>
      </section>

      <section class="field" v-if="e.gain">
        <div class="f-label">收益 · 原始数字</div>
        <div class="f-text">{{ e.gain }}</div>
      </section>

      <section class="field" v-if="sources.length || sourceItems.length">
        <div class="f-label">来源 · {{ sources.length ? sources.length + ' 条结构化证据' : '每根证据线可点开' }}</div>
        <div v-if="sources.length" class="source-grid">
          <article v-for="s in sources" :key="s.id" class="source-card">
            <div class="source-head">
              <span class="source-publisher">{{ s.publisher || s.domain }}</span>
              <span :class="['verify', 'verify-' + (s.verifyStatus || 'unverified')]">{{ verifyLabel(s.verifyStatus) }}</span>
            </div>
            <a :href="s.url" target="_blank" rel="noreferrer" class="source-title">{{ s.title || s.url }}</a>
            <p v-if="s.quote && (!s.title || !s.title.includes(s.quote))" class="source-quote">「{{ s.quote }}」</p>
            <p v-else-if="s.citationText && s.citationText !== s.title" class="source-cite">{{ s.citationText }}</p>
            <div class="source-meta">
              {{ s.domain }} · {{ s.lastCheckedAt ? '核验于 ' + s.lastCheckedAt : '尚未核验' }}
              <span v-if="s.lastHttpStatus"> · HTTP {{ s.lastHttpStatus }}</span>
            </div>
          </article>
        </div>
        <div v-else class="srcline sources">
          <div v-for="(item, i) in sourceItems" :key="i" class="srcitem">
            <span v-if="item.text">{{ item.text }}</span>
            <a v-for="(u, j) in item.urls" :key="j" :href="u" target="_blank" rel="noreferrer">{{ u }}</a>
          </div>
        </div>
      </section>

      <section class="field" v-if="e.costText">
        <div class="f-label">成本</div>
        <div class="f-text">{{ e.costText }}</div>
      </section>

      <section class="field" v-if="e.note">
        <div class="f-label">备注 · 适用人群/边界/例外</div>
        <div class="f-text">{{ e.note }}</div>
      </section>

      <div class="nextbtn">
        上游原文:第 {{ e.sectionNo }} 节第 {{ e.entryNo }} 条 ·
        commit <code>{{ (e.commitHash || '—').slice(0, 10) }}</code> ·
        同步 {{ (e.syncedAt || '').slice(0, 16) }}
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { api } from '../api.js'

const route = useRoute()
const router = useRouter()
const e = ref(null)
const err = ref('')
const sources = ref([])

const VERIFY_LABELS = {
  verified: '引文已核验',
  reachable: '链接可达',
  unverified: '待核验',
  broken: '链接失效',
}

function verifyLabel(status) {
  return VERIFY_LABELS[status] || status || '待核验'
}

function makeDecision() {
  if (!e.value) return
  router.push({ path: '/decisions', query: { entry: e.value.entryKey, title: e.value.title } })
}

const sourceItems = computed(() => {
  if (!e.value || !e.value.sources) return []
  const urlRe = /https?:\/\/[^\s<>"'）)】]+/g
  return e.value.sources
    .split(/；{1,2}\s*/)
    .map(seg => {
      const urls = [...seg.matchAll(urlRe)].map(m => m[0])
      let text = seg
        .replace(urlRe, '')
        .replace(/[<>]/g, '')
        .replace(/\s{2,}/g, ' ')
        .trim()
      return { text, urls }
    })
    .filter(item => item.text || item.urls.length)
})

async function loadSources(key) {
  try {
    sources.value = await api('/api/htlb/entries/' + encodeURIComponent(key) + '/sources') || []
  } catch (x) {
    sources.value = []
    console.warn('结构化来源加载失败，回退原文', x)
  }
}

async function load(key) {
  err.value = ''
  e.value = null
  sources.value = []
  try {
    const [entry] = await Promise.all([
      api('/api/htlb/entries/key/' + encodeURIComponent(key)),
      loadSources(key),
    ])
    e.value = entry
  } catch (x) {
    err.value = '加载失败: ' + x.message
  }
}

watch(() => route.params.key, k => k && load(k))
onMounted(() => load(route.params.key))
</script>
