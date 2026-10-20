<template>
  <div>
    <div class="page-head">
      <div>
        <h1>RAG 检索</h1>
        <p>本地 FTS5 + BGE 向量索引，2502 条 chunk，覆盖 A 人生指南 / B 人格测试 / C 八字 / D 五行卦象 / E 奇门 / F 星座 / G 日历。</p>
      </div>
      <span :class="['sync-tag', online ? 'on' : 'off']">{{ online ? 'RAG 服务在线' : 'RAG 服务离线' }}</span>
      <span v-if="vectorInfo" :class="['sync-tag', vectorReady ? 'on' : 'off']"
            :title="vectorReady ? '词面 + 语义双通道可用' : '向量索引缺失，检索自动降级为纯关键词'">
        {{ vectorReady ? '向量通道就绪' : '向量通道降级' }}
      </span>
    </div>

    <div class="panel">
      <div class="panel-head">
        <h2>检索</h2>
        <span class="hint">留空模块表示全部</span>
      </div>
      <div class="rag-form">
        <input v-model="query" class="rag-input" placeholder="输入查询，如：乾卦 / 跳槽 / 喜用神 / 贵人" @keyup.enter="run" />
        <select v-model="module">
          <option value="">默认（A+C 人生命题）</option>
          <option value="A,B,C,D,E,F,G,H,I,J,K">全库 A–K</option>
          <option value="A">A 人生指南</option>
          <option value="B">B 人格测试</option>
          <option value="C">C 八字</option>
          <option value="D">D 五行卦象</option>
          <option value="E">E 奇门遁甲</option>
          <option value="F">F 星座</option>
          <option value="G">G 日历</option>
          <option value="H">H 易经</option>
          <option value="I">I 道德经</option>
          <option value="J">J 孙子兵法</option>
          <option value="K">K 战国策</option>
        </select>
        <select v-model="mode" title="检索通道">
          <option value="hybrid">混合（词面 + 向量）</option>
          <option value="keyword">关键词（FTS5）</option>
          <option value="vector">向量（语义）</option>
        </select>
        <select v-model="kind">
          <option value="">全部类型</option>
          <option value="entry">条目</option>
          <option value="personality_type">人格类型</option>
          <option value="const_table">常量表</option>
          <option value="duanyu">断语</option>
          <option value="hexagram">六十四卦</option>
          <option value="wuxing_star">十四主星</option>
          <option value="palace">十二宫位</option>
        </select>
        <button class="btn primary" :disabled="loading || !query.trim()" @click="run">
          {{ loading ? '检索中…' : '检索' }}
        </button>
      </div>
      <div v-if="!online" class="notice">
        RAG 本地服务未运行。需要先启动：<code>python tools/rag_server.py</code>
      </div>
      <div v-if="err" class="error">{{ err }}</div>
    </div>

    <div v-if="result" class="panel">
      <div class="panel-head">
        <h2>命中 {{ result.count }} 条</h2>
        <span class="hint" v-if="result.expanded !== result.query">
          查询已扩展：<code>{{ result.expanded }}</code>
        </span>
      </div>

      <div v-if="!result.hits || !result.hits.length" class="empty">
        没有命中条目——如实告知用户没查到，不要编造。
      </div>

      <div v-if="result.degraded" class="notice">
        向量索引未就绪（{{ result.vector ? result.vector.vectors + '/' + result.vector.chunks : '索引缺失' }}），
        本次结果仅来自关键词通道，语义检索暂不可用。重跑 <code>tools/embed_build.py</code> 可恢复。
      </div>

      <div v-for="h in (result.hits || [])" :key="h.chunk_id" class="rag-hit">
        <div class="rag-hit-head">
          <span class="rag-rank">#{{ h.rank }}</span>
          <span class="rag-title">{{ h.title }}</span>
          <span :class="['rag-mod', 'mod-' + h.module]">{{ h.module }}/{{ h.kind }}</span>
          <span class="rag-score">{{ h.rrf != null ? 'RRF ' + h.rrf : 'score ' + h.score }}</span>
        </div>
        <p class="rag-body">{{ h.body }}</p>
        <div class="rag-meta">
          <span>来源：{{ h.source }}（{{ h.license }}）</span>
          <span v-if="h.meta && h.meta.cite">引用：{{ h.meta.cite }}</span>
          <span>{{ h.chunk_id }}</span>
        </div>
      </div>
    </div>

    <details v-if="result && result.context" class="panel rag-context">
      <summary>可直接喂 LLM 的上下文块（{{ result.context.length }} 字）</summary>
      <pre>{{ result.context }}</pre>
    </details>

    <p class="hint disclaimer">
      检索结果来自开源数据集的快照，可溯源到具体条目；回答时须保留出处署名，
      不得把检索片段改写成无出处的断言。
    </p>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { api } from '../api.js'

const query = ref('')
const module = ref('')
const kind = ref('')
const mode = ref('hybrid')
const result = ref(null)
const loading = ref(false)
const err = ref('')
const online = ref(true)
const vectorInfo = ref(null)
const vectorReady = ref(true)

async function run() {
  if (!query.value.trim()) return
  loading.value = true
  err.value = ''
  try {
    result.value = await api('/api/htlb/rag/search', {
      q: query.value.trim(),
      module: module.value,
      kind: kind.value,
      mode: mode.value,
      topK: 8,
      context: true,
    })
  } catch (e) {
    err.value = e.message || '检索失败'
    result.value = null
  } finally {
    loading.value = false
  }
}

onMounted(async () => {
  try {
    const s = await api('/api/htlb/rag/status')
    online.value = s === 'online'
  } catch (e) {
    online.value = false
  }
  if (!online.value) return
  try {
    const h = await api('/api/htlb/rag/health')
    vectorInfo.value = (h && h.vector) || null
    vectorReady.value = !!(h && h.vector && h.vector.ready)
  } catch (e) {
    vectorInfo.value = null
    vectorReady.value = false
  }
})
</script>

<style scoped>
.rag-form {
  display: flex;
  gap: 12px;
  align-items: center;
  flex-wrap: wrap;
}
.rag-input {
  flex: 1 1 320px;
  padding: 8px 10px;
  border: 1px solid var(--line, #e3e6eb);
  border-radius: 6px;
  font-size: 14px;
}
.rag-hit {
  border: 1px solid var(--line, #e3e6eb);
  border-radius: 6px;
  padding: 10px 12px;
  margin-bottom: 10px;
}
.rag-hit-head {
  display: flex;
  gap: 8px;
  align-items: baseline;
}
.rag-rank {
  color: var(--muted, #666);
  font-size: 12px;
}
.rag-title {
  font-weight: 600;
  flex: 1;
}
.rag-mod {
  font-size: 11px;
  padding: 1px 6px;
  border-radius: 3px;
  background: var(--muted-bg, #f2f4f7);
  color: var(--muted, #555);
  white-space: nowrap;
}
.mod-A { background: #e8f4ea; }
.mod-B { background: #e8eefb; }
.mod-C { background: #f6efe6; }
.mod-D { background: #f3e8f7; }
.rag-score {
  font-size: 12px;
  color: var(--muted, #888);
}
.rag-body {
  margin: 6px 0;
  font-size: 13px;
  line-height: 1.6;
}
.rag-meta {
  display: flex;
  gap: 14px;
  font-size: 12px;
  color: var(--muted, #777);
  flex-wrap: wrap;
}
.rag-context pre {
  white-space: pre-wrap;
  word-break: break-word;
  font-size: 12px;
  line-height: 1.6;
  background: var(--muted-bg, #f7f8fa);
  padding: 10px;
  border-radius: 6px;
}
.disclaimer {
  margin-top: 16px;
}
</style>
