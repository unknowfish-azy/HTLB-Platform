import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import AppLayout from './App'
import Home from './pages/Home'
import EntryDetail from './pages/EntryDetail'
import Decisions from './pages/Decisions'
import DecisionDetail from './pages/DecisionDetail'
import Calculators from './pages/Calculators'
import Radar from './pages/Radar'
import Qimen from './pages/Qimen'
import ChatPage from './pages/Chat'
import QiminBook from './pages/QiminBook'
import Yaoshu from './pages/Yaoshu'
import Classics from './pages/Classics'
import Rag from './pages/Rag'
import Personality from './pages/Personality'
import Divination from './pages/Divination'
import Bazi from './pages/Bazi'
import Zodiac from './pages/Zodiac'
import Wuxing from './pages/Wuxing'
import StockWatch from './pages/StockWatch'
import StockTech from './pages/StockTech'
import StockAI from './pages/StockAI'
import StockNews from './pages/StockNews'
import StockData from './pages/StockData'
import StockAgent from './pages/StockAgent'
import Calendar from './pages/Calendar'
import { ChatRoleProvider } from './context/ChatRoleContext'
import { IS_DIVINATION_SCOPE, DIVINATION_ENTRY } from './console-scope'
import './index.css'

// 与 vite base 对齐：dev 为 '/'，构建产物由后端托管在 '/console' 下
const routerBase = (import.meta.env.BASE_URL || '/').replace(/\/+$/, '') || '/'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <ChatRoleProvider>
      <BrowserRouter basename={routerBase}>
        <Routes>
          <Route element={<AppLayout />}>
            {/* 8080 精简构建：只有排盘三件套，其余路径一律回落到奇门 */}
            {IS_DIVINATION_SCOPE ? (
              <>
                <Route path="/qimen" element={<Qimen />} />
                <Route path="/bazi" element={<Bazi />} />
                <Route path="/wuxing" element={<Wuxing />} />
                <Route path="/divination" element={<Divination />} />
                <Route path="*" element={<Navigate to={DIVINATION_ENTRY} replace />} />
              </>
            ) : (
              <>
            <Route path="/" element={<Home />} />
            <Route path="/entry/:key" element={<EntryDetail />} />
            <Route path="/decisions" element={<Decisions />} />
            <Route path="/decisions/:id" element={<DecisionDetail />} />
            <Route path="/calc" element={<Calculators />} />
            <Route path="/radar" element={<Radar />} />
            <Route path="/qimen" element={<Qimen />} />
            <Route path="/chat" element={<ChatPage />} />
            <Route path="/book" element={<QiminBook />} />
            <Route path="/yaoshu" element={<Yaoshu />} />
            <Route path="/classics" element={<Classics />} />
            <Route path="/rag" element={<Rag />} />
            <Route path="/bazi" element={<Bazi />} />
            <Route path="/personality" element={<Personality />} />
            <Route path="/divination" element={<Divination />} />
            <Route path="/zodiac" element={<Zodiac />} />
            <Route path="/wuxing" element={<Wuxing />} />
            <Route path="/stock/watch" element={<StockWatch />} />
            <Route path="/stock/tech" element={<StockTech />} />
            <Route path="/stock/ai" element={<StockAI />} />
            <Route path="/stock/news" element={<StockNews />} />
            <Route path="/stock/data" element={<StockData />} />
            <Route path="/stock/agent" element={<StockAgent />} />
            <Route path="/calendar" element={<Calendar />} />
            <Route path="*" element={<Home />} />
              </>
            )}
          </Route>
        </Routes>
      </BrowserRouter>
    </ChatRoleProvider>
  </StrictMode>,
)
