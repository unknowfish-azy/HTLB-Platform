<template>
  <div class="mini-wrap">
    <div class="page-head">
      <div>
        <h1>Mini 命理助手</h1>
        <p>本地微型算卦智能体：确定性排盘 + 本地知识库检索，回答只引用可溯源的资料，绝不编造。</p>
      </div>
      <div class="status-pill" :class="statusClass">
        <span class="dot"></span>
        <span v-if="status">{{ statusText }}</span>
        <span v-else>状态加载中…</span>
      </div>
    </div>

    <div class="mini-layout">
      <!-- 左：出生信息 -->
      <aside class="panel side">
        <div class="side-head" @click="showProfile = !showProfile">
          <h2>出生信息（可选）</h2>
          <span class="chev" :class="{ open: showProfile }">▸</span>
        </div>
        <p class="muted" v-if="!showProfile">填了才会触发八字排盘，否则只做人生策略问答。</p>
        <form v-else class="form" @submit.prevent>
          <label class="field-label">
            <span>出生时间</span>
            <input v-model="profile.birth" type="text" placeholder="1990-05-15 14:30" />
          </label>
          <label class="field-label">
            <span>性别</span>
            <select v-model="profile.gender">
              <option value="male">男</option>
              <option value="female">女</option>
            </select>
          </label>
          <label class="field-label">
            <span>经度（可空，用于真太阳时）</span>
            <input v-model.number="profile.longitude" type="number" step="0.01" placeholder="如 116.40" />
          </label>
          <label class="field-label">
            <span>城市（可空）</span>
            <input v-model="profile.city" type="text" placeholder="如 北京" />
          </label>
          <p class="hint">时间格式：年-月-日 时:分。不确定时间时留空即可。</p>
        </form>

        <div class="side-head">
          <h2>可用能力</h2>
        </div>
        <div class="chips">
          <span v-for="t in tools" :key="t.name" class="chip" :class="{ off: !t.enabled }" :title="t.description">
            {{ t.title }}<em v-if="!t.enabled"> · 未启用</em>
          </span>
          <span v-if="!tools.length" class="muted">加载中…</span>
        </div>
      </aside>

      <!-- 右：对话 -->
      <section class="panel chat">
        <div class="chat-scroll" ref="scrollEl">
          <div v-if="!messages.length" class="empty">
            先试试下面这些，或直接提问。Mini 只引用本地资料作答，并可给出八字命盘（需填出生信息）。
          </div>

          <div v-for="(m, i) in messages" :key="i" class="msg" :class="m.role">
            <div class="msg-role">{{ m.role === 'user' ? '你' : 'Mini' }}</div>
            <div class="bubble">
              <p class="msg-text">{{ m.content }}</p>

              <div v-if="m.chart" class="chart-card">
                <div class="chart-head">命盘摘要</div>
                <div class="kv-grid">
                  <div class="kv" v-if="m.chart.strength"><span>日主强弱</span><strong>{{ m.chart.strength }}</strong></div>
                  <div class="kv" v-if="m.chart.pattern"><span>格局</span><strong>{{ m.chart.pattern }}</strong></div>
                  <div class="kv" v-if="yong(m.chart)"><span>喜用神</span><strong>{{ yong(m.chart) }}</strong></div>
                  <div class="kv" v-if="m.chart.current && m.chart.current.yearGanzhi">
                    <span>当前流年</span><strong>{{ m.chart.current.yearGanzhi }}</strong>
                  </div>
                  <div class="kv" v-if="m.chart.current && m.chart.current.dayunGanzhi">
                    <span>当前大运</span><strong>{{ m.chart.current.dayunGanzhi }}</strong>
                  </div>
                </div>
              </div>

              <div v-if="m.citations && m.citations.length" class="cite-box">
                <div class="cite-head">引用来源（{{ m.citations.length }}）</div>
                <ol class="cite-list">
                  <li v-for="c in m.citations" :key="c.id" class="cite-item">
                    <span class="cite-mod" :class="'mod-' + (c.module || '').toLowerCase()">{{ c.module || '—' }}</span>
                    <span class="cite-title">{{ c.title }}</span>
                    <span class="cite-meta">{{ c.cite }} ｜ {{ c.license }}</span>
                  </li>
                </ol>
              </div>
            </div>
          </div>

          <div v-if="loading" class="msg assistant">
            <div class="msg-role">Mini</div>
            <div class="bubble"><p class="msg-text thinking">思考中…</p></div>
          </div>
        </div>

        <div v-if="err" class="error">{{ err }}</div>

        <div class="suggest" v-if="!messages.length">
          <button v-for="s in suggestions" :key="s" class="chip ghost" @click="ask(s)">{{ s }}</button>
        </div>

        <form class="composer" @submit.prevent="send">
          <textarea v-model="input" rows="2" placeholder="问问 Mini：今年适合换工作吗？财运怎么样？"
            @keydown.enter.exact.prevent="send"></textarea>
          <button class="btn primary" type="submit" :disabled="loading || !input.trim()">
            {{ loading ? '生成中…' : '发送' }}
          </button>
        </form>
      </section>
    </div>

    <p class="disclaimer">
      本站内容来自程序排盘与本地知识库检索，命理仅为倾向性判断，不构成医疗 / 法律 / 投资建议。涉及重大选择请以专业机构与原始出处为准。
    </p>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted, nextTick, watch } from 'vue'
import { api, postApi } from '../api.js'

const messages = ref([])
const input = ref('')
const loading = ref(false)
const err = ref('')
const status = ref(null)
const tools = ref([])
const showProfile = ref(false)
const scrollEl = ref(null)

const profile = reactive({ birth: '', gender: 'male', longitude: null, city: '' })

const suggestions = [
  '今年适合换工作吗',
  '财运怎么样',
  '感情一直不顺怎么办',
  '该不该买房',
  '被裁员了怎么办',
]

const statusClass = computed(() => {
  if (!status.value) return 'unknown'
  return status.value.available ? 'ok' : 'down'
})
const statusText = computed(() => {
  const s = status.value
  if (!s) return ''
  if (s.available) return '本地模型就绪 · ' + (s.model || '')
  return '离线：' + (s.detail || s.status)
})

function yong(chart) {
  const y = chart && chart.yongshen
  if (!y) return ''
  if (typeof y === 'string') return y
  if (Array.isArray(y)) return y.join('、')
  if (y.yong) return Array.isArray(y.yong) ? y.yong.join('、') : String(y.yong)
  return ''
}

function buildHistory() {
  // 把已完成的对话（不含当前待发）按最近 12 条发给后端
  const tail = messages.value.slice(-12)
  return tail.map(m => ({ role: m.role, content: m.content }))
}

function scrollToBottom() {
  nextTick(() => {
    if (scrollEl.value) scrollEl.value.scrollTop = scrollEl.value.scrollHeight
  })
}

async function send() {
  const text = input.value.trim()
  if (!text || loading.value) return
  err.value = ''
  // 先取历史（不含本轮），再 push 用户消息，避免问题被重复送入上下文
  const history = buildHistory()
  messages.value.push({ role: 'user', content: text })
  input.value = ''
  scrollToBottom()

  loading.value = true
  try {
    const body = { message: text, history }
    if (profile.birth && profile.birth.trim()) {
      body.profile = {
        birth: profile.birth.trim(),
        gender: profile.gender,
        longitude: profile.longitude || undefined,
        city: profile.city || undefined,
      }
    }
    const data = await postApi('/api/htlb/mini/chat', body)
    messages.value.push({
      role: 'assistant',
      content: data.content || '',
      chart: data.chart || null,
      citations: data.citations || [],
    })
  } catch (x) {
    err.value = 'Mini 调用失败：' + (x.message || x)
    // 出错时把刚发的用户消息也撤掉，避免脏历史
    if (messages.value.length && messages.value[messages.value.length - 1].role === 'user') {
      messages.value.pop()
    }
  } finally {
    loading.value = false
    scrollToBottom()
  }
}

function ask(s) {
  input.value = s
  send()
}

async function loadStatus() {
  try {
    status.value = await api('/api/hlb/mini/status')
  } catch (x) {
    status.value = { available: false, status: 'offline', detail: '状态接口不可用' }
  }
}

async function loadTools() {
  try {
    tools.value = (await api('/api/htlb/mini/tools')) || []
  } catch (x) {
    tools.value = []
  }
}

watch(messages, scrollToBottom)
onMounted(() => { loadStatus(); loadTools() })
</script>

<style scoped>
.mini-wrap { max-width: 1100px; margin: 0 auto; }
.page-head {
  display: flex; align-items: flex-start; justify-content: space-between;
  gap: 16px; margin-bottom: 18px;
}
.page-head h1 { font-size: 22px; margin: 0 0 6px; }
.page-head p { margin: 0; color: #6b7280; font-size: 13px; max-width: 640px; }

.status-pill {
  flex: none; display: inline-flex; align-items: center; gap: 8px;
  padding: 6px 12px; border-radius: 999px; font-size: 12px;
  border: 1px solid #e5e7eb; background: #f9fafb; color: #374151;
}
.status-pill .dot { width: 8px; height: 8px; border-radius: 50%; background: #9ca3af; }
.status-pill.ok { border-color: #bbf7d0; background: #f0fdf4; color: #166534; }
.status-pill.ok .dot { background: #22c55e; }
.status-pill.down { border-color: #fde68a; background: #fffbeb; color: #92400e; }
.status-pill.down .dot { background: #f59e0b; }

.mini-layout { display: grid; grid-template-columns: 280px 1fr; gap: 16px; align-items: start; }
.panel {
  background: #fff; border: 1px solid #eceef1; border-radius: 14px;
  padding: 16px; box-shadow: 0 1px 2px rgba(16,24,40,.04);
}
.side-head {
  display: flex; align-items: center; justify-content: space-between;
  cursor: default; margin-bottom: 8px;
}
.side-head h2 { font-size: 14px; margin: 0; }
.chev { transition: transform .15s; color: #9ca3af; }
.chev.open { transform: rotate(90deg); }
.muted { color: #9ca3af; font-size: 12px; margin: 4px 0 10px; }
.hint { color: #9ca3af; font-size: 12px; margin: 8px 0 0; }

.form { display: flex; flex-direction: column; gap: 12px; }
.field-label { display: flex; flex-direction: column; gap: 5px; font-size: 12px; color: #4b5563; }
.field-label input, .field-label select {
  border: 1px solid #d8dce3; border-radius: 9px; padding: 8px 10px;
  font-size: 14px; background: #fff; color: #111827;
}
.field-label input:focus, .field-label select:focus { outline: none; border-color: #6366f1; }

.chips { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 8px; }
.chip {
  font-size: 12px; padding: 5px 10px; border-radius: 999px;
  background: #eef2ff; color: #4338ca; border: 1px solid #e0e7ff;
}
.chip.off { background: #f3f4f6; color: #9ca3af; border-color: #e5e7eb; }
.chip em { font-style: normal; opacity: .8; }
.chip.ghost { background: #f9fafb; color: #4b5563; border-color: #e5e7eb; cursor: pointer; }
.chip.ghost:hover { border-color: #6366f1; color: #4338ca; }

.chat { display: flex; flex-direction: column; min-height: 520px; }
.chat-scroll { flex: 1; overflow-y: auto; padding: 6px 4px 12px; max-height: 560px; }
.empty { color: #9ca3af; font-size: 13px; padding: 24px 8px; line-height: 1.7; }

.msg { display: flex; gap: 10px; margin-bottom: 14px; }
.msg-role { flex: none; width: 34px; height: 34px; border-radius: 9px; display: grid; place-items: center;
  font-size: 12px; font-weight: 600; }
.msg.user .msg-role { background: #eef2ff; color: #4338ca; }
.msg.assistant .msg-role { background: #ecfdf5; color: #047857; }
.bubble { background: #f8fafc; border: 1px solid #eef1f4; border-radius: 12px; padding: 10px 13px; max-width: 100%; flex: 1; }
.msg.user .bubble { background: #eef2ff; border-color: #e0e7ff; }
.msg-text { margin: 0; white-space: pre-wrap; line-height: 1.75; font-size: 14px; color: #1f2937; }
.thinking { color: #9ca3af; }

.chart-card { margin-top: 10px; border: 1px dashed #c7d2fe; border-radius: 10px; padding: 10px 12px; background: #f5f7ff; }
.chart-head { font-size: 12px; font-weight: 600; color: #4338ca; margin-bottom: 8px; }
.kv-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 6px 14px; }
.kv { display: flex; justify-content: space-between; font-size: 12px; }
.kv span { color: #6b7280; }
.kv strong { color: #1f2937; }

.cite-box { margin-top: 10px; border-top: 1px solid #eef1f4; padding-top: 8px; }
.cite-head { font-size: 12px; color: #6b7280; margin-bottom: 6px; }
.cite-list { margin: 0; padding-left: 18px; display: flex; flex-direction: column; gap: 5px; }
.cite-item { font-size: 12px; line-height: 1.5; }
.cite-mod { display: inline-block; font-size: 10px; padding: 1px 6px; border-radius: 6px; margin-right: 6px; color: #fff; }
.mod-a { background: #6366f1; }
.mod-b { background: #0ea5e9; }
.mod-c { background: #f59e0b; }
.cite-title { font-weight: 600; color: #374151; }
.cite-meta { color: #9ca3af; margin-left: 6px; }

.error { color: #b91c1c; background: #fef2f2; border: 1px solid #fecaca; border-radius: 9px; padding: 8px 10px; font-size: 13px; margin: 8px 0; }
.suggest { display: flex; flex-wrap: wrap; gap: 8px; margin: 6px 0 12px; }

.composer { display: flex; gap: 10px; align-items: flex-end; border-top: 1px solid #eef1f4; padding-top: 12px; }
.composer textarea {
  flex: 1; resize: none; border: 1px solid #d8dce3; border-radius: 10px; padding: 10px 12px;
  font-size: 14px; font-family: inherit; color: #111827;
}
.composer textarea:focus { outline: none; border-color: #6366f1; }

.btn { border: none; border-radius: 10px; padding: 10px 18px; font-size: 14px; cursor: pointer; }
.btn.primary { background: #4f46e5; color: #fff; }
.btn.primary:disabled { background: #c7c9f0; cursor: not-allowed; }

.disclaimer { color: #9ca3af; font-size: 12px; margin: 16px 2px 0; line-height: 1.7; }

@media (max-width: 760px) {
  .mini-layout { grid-template-columns: 1fr; }
}
</style>
