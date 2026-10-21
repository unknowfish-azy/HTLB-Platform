import { createRouter, createWebHistory } from 'vue-router'
import Home from './views/Home.vue'
import EntryDetail from './views/EntryDetail.vue'
import Decisions from './views/Decisions.vue'
import DecisionDetail from './views/DecisionDetail.vue'
import Calculators from './views/Calculators.vue'
import Radar from './views/Radar.vue'
import Mini from './views/Mini.vue'
import Qimen from './views/Qimen.vue'
import Rag from './views/Rag.vue'
import Wuxing from './views/Wuxing.vue'

export default createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', name: 'home', component: Home },
    { path: '/entry/:key', name: 'entry', component: EntryDetail },
    { path: '/decisions', name: 'decisions', component: Decisions },
    { path: '/decisions/:id', name: 'decision', component: DecisionDetail },
    { path: '/calc', name: 'calc', component: Calculators, meta: { dark: true } },
    { path: '/radar', name: 'radar', component: Radar },
    { path: '/mini', name: 'mini', component: Mini },
    { path: '/qimen', name: 'qimen', component: Qimen },
    { path: '/rag', name: 'rag', component: Rag },
    { path: '/wuxing', name: 'wuxing', component: Wuxing },
  ],
})
