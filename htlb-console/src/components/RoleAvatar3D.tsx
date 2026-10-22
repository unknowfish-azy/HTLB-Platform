// -*- coding: utf-8 -*-
/**
 * RoleAvatar3D —— 聊天角色的 3D 数字人立绘
 * ==========================================
 * 素材：public/characters3d/{advisor,calc,radar,qimen}.jpg
 * 由原 Q 版头像经视觉模型「扫描重绘」为全身 3D 手办质感的数字人。
 *
 * 呈现上做成伪 3D 舞台：
 *   stage(透视) → tilt(跟随鼠标 rotateX/rotateY) → float(呼吸/打招呼/说话) → img
 * 三层层层解耦，所以倾斜、浮动、换角色淡入互不打架。
 * 切换角色时 src 变化 → 图片淡出放大再淡入，形象跟着角色走。
 */
import { useEffect, useRef, useState, type MouseEvent } from 'react'
import { cn } from '../lib/utils'

type Mood = 'idle' | 'wave' | 'talk'

type Props = {
  src: string
  name: string
  size?: number
  mood?: Mood
  className?: string
}

const CSS = `
.ra-stage{position:relative;display:flex;align-items:center;justify-content:center;perspective:700px;user-select:none}
.ra-glow{position:absolute;inset:4%;border-radius:9999px;background:radial-gradient(circle at 50% 45%,rgba(255,255,255,.95) 0%,rgba(255,255,255,0) 68%);filter:blur(4px);pointer-events:none}
.ra-tilt{position:relative;width:100%;height:100%;transform-style:preserve-3d;transition:transform .28s cubic-bezier(.22,1,.36,1);display:flex;align-items:center;justify-content:center}
.ra-float{display:flex;align-items:center;justify-content:center;width:100%;height:100%}
.ra-img{width:100%;height:100%;object-fit:contain;mix-blend-mode:multiply;
  opacity:0;transform:translateY(12px) scale(.9) rotateY(-14deg);
  transition:opacity .42s ease,transform .42s cubic-bezier(.22,1,.36,1)}
.ra-img.ra-in{opacity:1;transform:translateY(0) scale(1) rotateY(0)}
.ra-shadow{position:absolute;bottom:3%;left:50%;width:44%;height:6%;transform:translateX(-50%);
  border-radius:9999px;background:radial-gradient(ellipse,rgba(15,23,42,.20),rgba(15,23,42,0) 72%);filter:blur(2px);pointer-events:none}
@keyframes ra-breathe{0%,100%{transform:translateY(0)}50%{transform:translateY(-4px)}}
@keyframes ra-wave{0%,100%{transform:rotate(-5deg) translateY(-3px)}50%{transform:rotate(5deg) translateY(-6px)}}
@keyframes ra-talk{0%,100%{transform:translateY(0) scale(1)}50%{transform:translateY(-3px) scale(1.02)}}
.ra-breathe{animation:ra-breathe 3.4s ease-in-out infinite}
.ra-wave{animation:ra-wave .62s ease-in-out infinite}
.ra-talk{animation:ra-talk .55s ease-in-out infinite}
@media (prefers-reduced-motion: reduce){.ra-breathe,.ra-wave,.ra-talk{animation:none}}
`

export default function RoleAvatar3D({ src, name, size = 120, mood = 'idle', className }: Props) {
  const ref = useRef<HTMLDivElement>(null)
  const [tilt, setTilt] = useState({ x: 0, y: 0 })
  const [entered, setEntered] = useState(false)

  // 换角色：先退出再淡入，让「形象跟着角色切换」有明确的视觉交代
  useEffect(() => {
    setEntered(false)
    const t = window.setTimeout(() => setEntered(true), 40)
    return () => window.clearTimeout(t)
  }, [src])

  const handleMove = (e: MouseEvent<HTMLDivElement>) => {
    const el = ref.current
    if (!el) return
    const r = el.getBoundingClientRect()
    const px = (e.clientX - r.left) / r.width - 0.5
    const py = (e.clientY - r.top) / r.height - 0.5
    setTilt({ x: px * 20, y: -py * 14 })
  }

  return (
    <div
      ref={ref}
      className={cn('ra-stage', className)}
      style={{ width: size, height: size }}
      onMouseMove={handleMove}
      onMouseLeave={() => setTilt({ x: 0, y: 0 })}
    >
      <style>{CSS}</style>
      <div className="ra-glow" />
      <div className="ra-tilt" style={{ transform: `rotateY(${tilt.x}deg) rotateX(${tilt.y}deg)` }}>
        <div className={cn('ra-float', mood === 'idle' && 'ra-breathe', mood === 'wave' && 'ra-wave', mood === 'talk' && 'ra-talk')}>
          <img src={src} alt={name} draggable={false} className={cn('ra-img', entered && 'ra-in')} />
        </div>
      </div>
      <div className="ra-shadow" />
    </div>
  )
}
