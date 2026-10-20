import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, Routes, Route } from 'react-router-dom'
import AppLayout from './App'
import Home from './pages/Home'
import EntryDetail from './pages/EntryDetail'
import Decisions from './pages/Decisions'
import DecisionDetail from './pages/DecisionDetail'
import Calculators from './pages/Calculators'
import Radar from './pages/Radar'
import Placeholder from './pages/Placeholder'
import './index.css'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <BrowserRouter>
      <Routes>
        <Route element={<AppLayout />}>
          <Route path="/" element={<Home />} />
          <Route path="/entry/:key" element={<EntryDetail />} />
          <Route path="/decisions" element={<Decisions />} />
          <Route path="/decisions/:id" element={<DecisionDetail />} />
          <Route path="/calc" element={<Calculators />} />
          <Route path="/radar" element={<Radar />} />
          <Route path="/bazi" element={<Placeholder title="八字排盘" desc="基于生辰八字的命理与运势排盘模块，建设中。" />} />
          <Route path="/rag" element={<Placeholder title="RAG 检索" desc="面向证据条目的向量检索与问答模块，建设中。" />} />
          <Route path="*" element={<Home />} />
        </Route>
      </Routes>
    </BrowserRouter>
  </StrictMode>,
)
