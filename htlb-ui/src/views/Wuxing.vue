<template>
  <div>
    <div class="page-head">
      <div>
        <h1>五行人格</h1>
        <p>出生 → 四柱 → 日主 → 五行 → 十四主星。确定性推导，非心理测评。</p>
      </div>
      <span :class="['sync-tag', online ? 'on' : 'off']">{{ online ? '服务在线' : '服务离线' }}</span>
    </div>

    <div class="panel">
      <div class="panel-head">
        <h2>起算</h2>
        <span class="hint">留空取当前时间</span>
      </div>
      <div class="wx-form">
        <label>
          出生时间
          <input v-model="birth" type="datetime-local" step="60" />
        </label>
        <label>
          性别
          <select v-model="gender">
            <option value="male">男</option>
            <option value="female">女</option>
          </select>
        </label>
        <label>
          城市（可选）
          <input v-model="city" placeholder="如：北京" />
        </label>
        <button class="btn primary" :disabled="loading" @click="run">
          {{ loading ? '推导中…' : '推导' }}
        </button>
      </div>
      <div v-if="!online" class="notice">
        五行人格本地服务未运行。需要先启动：<code>python tools/wuxing_server.py</code>
      </div>
      <div v-if="err" class="error">{{ err }}</div>
    </div>

    <div v-if="p" class="split wx-layout">
      <section class="panel">
        <div class="panel-head">
          <h2>命盘与五行</h2>
        </div>
        <dl class="wx-meta">
          <dt>四柱</dt>
          <dd>{{ pillars }}</dd>
          <dt>日主</dt>
          <dd><strong>{{ p.day_master }}</strong>（五行：{{ p.day_master_wuxing }}）</dd>
          <dt>日主强弱</dt>
          <dd>{{ p.strength_label }}</dd>
          <dt>五行分布</dt>
          <dd>
            <span v-for="w in ['木','火','土','金','水']" :key="w" class="wx-dot" :class="'wx-' + w">
              {{ w }}{{ p.wuxing_count[w] }}
            </span>
          </dd>
          <dt v-if="p.missing_wuxing.length">缺行</dt>
          <dd v-if="p.missing_wuxing.length">{{ p.missing_wuxing.join('、') }}（文化意象，非事实）</dd>
          <dt>生克</dt>
          <dd>{{ p.day_master_wuxing }} 生 {{ p.sheng }}；{{ p.day_master_wuxing }} 克 {{ p.ke }}</dd>
          <dt>喜用神</dt>
          <dd>用 {{ p.yongshen.yong }}　喜 {{ p.yongshen.xi }}　忌 {{ p.yongshen.ji }}</dd>
        </dl>
      </section>

      <section class="panel">
        <div class="panel-head">
          <h2>对应主星（{{ p.matched_stars.length }} 颗）</h2>
          <span class="hint">五行属 {{ p.day_master_wuxing }}</span>
        </div>
        <div v-for="s in p.matched_stars" :key="s.name" class="wx-star">
          <div class="wx-star-head">
            <strong>{{ s.name }}</strong>
            <span class="wx-tag">{{ s.wuxing }}</span>
          </div>
          <p class="wx-star-feature">{{ s.feature }}</p>
        </div>

        <div class="panel-head">
          <h2>意象与建议</h2>
        </div>
        <p class="wx-image">{{ p.image }}</p>
        <p class="wx-hint">{{ p.hint }}</p>
      </section>
    </div>

    <p class="hint disclaimer">
      ⚠ {{ p ? p.caveat : '五行人格为传统术数的文化参照，非客观心理测评，不可作诊断依据。' }}
    </p>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { api } from '../api.js'

const birth = ref('')
const gender = ref('male')
const city = ref('')
const p = ref(null)
const loading = ref(false)
const err = ref('')
const online = ref(true)

const pillars = computed(() => {
  if (!p.value || !p.value.si_zhu) return ''
  const s = p.value.si_zhu
  return `${s.year} ${s.month} ${s.day} ${s.hour}`
})

function fmtLocal(d) {
  const pad = (n) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`
}

async function run() {
  loading.value = true
  err.value = ''
  try {
    const b = birth.value ? birth.value : fmtLocal(new Date())
    p.value = await api('/api/htlb/wuxing/persona', {
      birth: b, gender: gender.value, city: city.value,
    })
  } catch (e) {
    err.value = e.message || '推导失败'
    p.value = null
  } finally {
    loading.value = false
  }
}

onMounted(async () => {
  try {
    const s = await api('/api/htlb/wuxing/status')
    online.value = s === 'online'
  } catch (e) {
    online.value = false
  }
  if (online.value) run()
})
</script>

<style scoped>
.wx-form {
  display: flex;
  gap: 16px;
  align-items: flex-end;
  flex-wrap: wrap;
}
.wx-form label {
  display: flex;
  flex-direction: column;
  gap: 4px;
  font-size: 13px;
  color: var(--muted, #666);
}
.wx-layout {
  margin-top: 16px;
}
.wx-meta {
  display: grid;
  grid-template-columns: 84px 1fr;
  gap: 8px 12px;
  margin: 0;
  font-size: 13px;
}
.wx-meta dt {
  color: var(--muted, #666);
}
.wx-meta dd {
  margin: 0;
}
.wx-dot {
  display: inline-block;
  margin-right: 10px;
  font-size: 12px;
}
.wx-木 { color: #2e7d32; }
.wx-火 { color: #c62828; }
.wx-土 { color: #8d6e63; }
.wx-金 { color: #b8860b; }
.wx-水 { color: #1565c0; }
.wx-star {
  border: 1px solid var(--line, #e3e6eb);
  border-radius: 6px;
  padding: 8px 12px;
  margin-bottom: 8px;
}
.wx-star-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.wx-tag {
  font-size: 11px;
  padding: 1px 6px;
  border-radius: 3px;
  background: var(--muted-bg, #f2f4f7);
  color: var(--muted, #555);
}
.wx-star-feature {
  margin: 4px 0 0;
  font-size: 13px;
  color: var(--muted, #444);
}
.wx-image,
.wx-hint {
  font-size: 13px;
  line-height: 1.7;
  margin: 4px 0;
}
.disclaimer {
  margin-top: 16px;
}
</style>
