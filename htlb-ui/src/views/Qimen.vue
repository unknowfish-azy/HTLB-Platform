<template>
  <div>
    <div class="page-head">
      <div>
        <h1>奇门遁甲排盘</h1>
        <p>时家 / 日家 / 月家 / 年家转盘排法。算法来源 qfdk/qimen（MIT），本地计算，遁局与九宫盘面可复现。</p>
      </div>
    </div>

    <div class="panel">
      <div class="panel-head">
        <h2>起局</h2>
        <span class="hint">留空取当前时间</span>
      </div>
      <div class="qimen-form">
        <label>
          时间
          <input v-model="when" type="datetime-local" step="60" />
        </label>
        <label>
          方法
          <select v-model="method">
            <option value="时家">时家</option>
            <option value="日家">日家</option>
            <option value="月家">月家</option>
            <option value="年家">年家</option>
          </select>
        </label>
        <button class="btn primary" :disabled="loading" @click="pan">
          {{ loading ? '排盘中…' : '排盘' }}
        </button>
      </div>
      <div v-if="err" class="error">{{ err }}</div>
      <div v-if="!online" class="notice">
        奇门本地服务未运行。排盘需要先启动：<code>python tools/qimen_server.py</code>
      </div>
    </div>

    <div v-if="panData" class="split qimen-layout">
      <section class="panel">
        <div class="panel-head">
          <h2>九宫盘面</h2>
          <span class="hint">巽离坤 / 震中兑 / 艮坎乾</span>
        </div>
        <div class="qimen-grid">
          <div v-for="g in gongGrid" :key="g.gong" class="gong-cell">
            <div class="gong-top">
              <span class="gong-name">{{ g.gong_name }} ({{ g.gong }})</span>
              <span class="gong-shen">{{ g.shen || '·' }}</span>
            </div>
            <div class="gong-middle">
              <span class="gong-men">{{ g.men || '·' }}</span>
              <span class="gong-xing">{{ g.xing || '·' }}</span>
            </div>
            <div class="gong-bottom">
              <span class="gong-gan">天 {{ g.tian_gan || '·' }}</span>
              <span class="gong-gan">地 {{ g.di_gan || '·' }}</span>
            </div>
          </div>
        </div>
      </section>

      <section class="panel">
        <div class="panel-head">
          <h2>盘面信息</h2>
        </div>
        <dl class="qimen-meta">
          <dt>四柱</dt>
          <dd>{{ pillars }}</dd>
          <dt>农历</dt>
          <dd>{{ panData.lunar_date }}</dd>
          <dt>节气</dt>
          <dd>{{ panData.jie_qi }}</dd>
          <dt>遁局</dt>
          <dd><strong>{{ panData.ju_full }}</strong></dd>
          <dt>旬首</dt>
          <dd>{{ panData.xun }}（{{ panData.xun_shou }}）</dd>
          <dt>旬空</dt>
          <dd>{{ (panData.kong_wang || []).join('') || '无' }}</dd>
          <dt>驿马</dt>
          <dd>{{ panData.ma_zhi || '无' }}</dd>
          <dt>值符</dt>
          <dd>{{ panData.zhi_fu_xing }}（原宫 {{ panData.zhi_fu_gong }} → 落宫 {{ panData.zhi_fu_luo_gong }}）</dd>
          <dt>值使</dt>
          <dd>{{ panData.zhi_shi_men }}（落宫 {{ panData.zhi_shi_gong }}）</dd>
        </dl>

        <div class="panel-head">
          <h2>天地盘三奇六仪</h2>
        </div>
        <div class="qimen-gan-table">
          <div v-for="g in gongGrid" :key="'gan-' + g.gong" class="gan-row">
            <span class="gan-gong">{{ g.gong_name }}</span>
            <span class="gan-val">天 {{ g.tian_gan || '·' }}</span>
            <span class="gan-val">地 {{ g.di_gan || '·' }}</span>
          </div>
        </div>
      </section>
    </div>

    <p class="hint disclaimer">
      奇门遁甲属传统术数，仅供文化研究与自我参照，不构成任何决策依据；
      排盘结果由确定性算法生成，但「格局吉凶」的解读属主观推断。
    </p>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { api } from '../api.js'

const when = ref('')
const method = ref('时家')
const panData = ref(null)
const loading = ref(false)
const err = ref('')
const online = ref(true)

const gongGrid = computed(() => {
  if (!panData.value || !panData.value.gongs) return []
  // 后端按洛书方位顺序给出 9 宫，前端按 3x3 布局取
  return panData.value.gongs
})

const pillars = computed(() => {
  if (!panData.value || !panData.value.si_zhu) return ''
  const s = panData.value.si_zhu
  return `${s.year} ${s.month} ${s.day} ${s.time}`
})

function fmtLocal(d) {
  const p = (n) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}T${p(d.getHours())}:${p(d.getMinutes())}`
}

async function pan() {
  loading.value = true
  err.value = ''
  try {
    const t = when.value ? when.value : fmtLocal(new Date())
    panData.value = await api('/api/htlb/qimen/pan', { when: t, method: method.value })
  } catch (e) {
    err.value = e.message || '排盘失败'
    panData.value = null
  } finally {
    loading.value = false
  }
}

onMounted(async () => {
  try {
    const s = await api('/api/htlb/qimen/status')
    online.value = s === 'online'
  } catch (e) {
    online.value = false
  }
  if (online.value) pan()
})
</script>

<style scoped>
.qimen-form {
  display: flex;
  gap: 16px;
  align-items: flex-end;
  flex-wrap: wrap;
}
.qimen-form label {
  display: flex;
  flex-direction: column;
  gap: 4px;
  font-size: 13px;
  color: var(--muted, #666);
}
.qimen-layout {
  margin-top: 16px;
}
.qimen-grid {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 8px;
}
.gong-cell {
  border: 1px solid var(--line, #e3e6eb);
  border-radius: 6px;
  padding: 8px 10px;
  min-height: 92px;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
}
.gong-top,
.gong-bottom {
  display: flex;
  justify-content: space-between;
  font-size: 12px;
  color: var(--muted, #666);
}
.gong-middle {
  display: flex;
  justify-content: space-around;
  align-items: baseline;
  margin: 4px 0;
}
.gong-men {
  font-size: 16px;
  font-weight: 600;
}
.gong-xing {
  font-size: 13px;
  color: var(--muted, #666);
}
.qimen-meta {
  display: grid;
  grid-template-columns: 72px 1fr;
  gap: 6px 12px;
  margin: 0 0 16px;
  font-size: 13px;
}
.qimen-meta dt {
  color: var(--muted, #666);
}
.qimen-meta dd {
  margin: 0;
}
.qimen-gan-table {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 4px 12px;
  font-size: 13px;
}
.gan-row {
  display: flex;
  justify-content: space-between;
}
.gan-gong {
  color: var(--muted, #666);
}
.disclaimer {
  margin-top: 16px;
}
</style>
