import { Compass, Database } from 'lucide-react'

export default function Placeholder({
  title,
  desc,
}: {
  title: string
  desc?: string
}) {
  const Icon = title.includes('八字') ? Compass : Database
  return (
    <div className="max-w-3xl mx-auto px-5 md:px-8 py-16">
      <div className="ht-card p-10 text-center">
        <div className="w-14 h-14 mx-auto rounded-2xl bg-primary/10 text-primary flex items-center justify-center mb-4">
          <Icon className="w-7 h-7" strokeWidth={1.5} />
        </div>
        <h1 className="text-xl font-semibold tracking-tight">{title}</h1>
        <p className="ht-muted mt-2 max-w-md mx-auto">{desc || '该模块正在建设中。'}</p>
        <div className="ht-muted mt-6 text-[12px]">
          导航已就绪，接入对应后端接口后即可在此渲染内容。
        </div>
      </div>
    </div>
  )
}
