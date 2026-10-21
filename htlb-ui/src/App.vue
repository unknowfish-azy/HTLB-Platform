<template>
  <div :class="['shell', route.meta.dark ? 'shell-dark' : '']">
    <header class="topbar">
      <router-link to="/" class="brand">
        <span class="brand-mark">HTLB</span>
        <span class="brand-sub">高性价比人生指南 · 平台</span>
      </router-link>
      <nav class="topnav">
        <router-link to="/decisions">决策记录</router-link>
        <router-link to="/calc">算账</router-link>
        <router-link to="/radar">时效雷达</router-link>
        <router-link to="/mini">Mini</router-link>
        <router-link to="/qimen">奇门</router-link>
        <router-link to="/rag">RAG 检索</router-link>
        <router-link to="/wuxing">五行人格</router-link>
        <a href="https://github.com/eternity4719/HowToLiveBetter" target="_blank" rel="noreferrer">上游仓库 ↗</a>
        <span class="sync-tag" v-if="stats">{{ stats.sections }} 节 · {{ stats.entries }} 条 · 同步 {{ syncDate }}</span>
      </nav>
    </header>
    <main class="content">
      <router-view />
    </main>
    <footer class="foot">
      内容来源
      <a href="https://github.com/eternity4719/HowToLiveBetter" target="_blank" rel="noreferrer">《高性价比人生指南》</a>
      (CC BY 4.0),快照 commit
      <code>{{ stats ? stats.commitHash?.slice(0, 10) : '—' }}</code>,同步于 {{ syncDate }}。
      数字与法条以原文及官方来源为准;本站为检索工具,不构成医疗/法律/投资建议。
    </footer>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { api } from './api.js'

const route = useRoute()

const stats = ref(null)
const syncDate = computed(() => (stats.value ? (stats.value.syncedAt || '').slice(0, 16) : ''))

async function loadStats() {
  try {
    stats.value = await api('/api/htlb/stats')
  } catch (e) {
    console.warn('stats 加载失败', e)
  }
}

onMounted(loadStats)
</script>
