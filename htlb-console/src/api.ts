// HTLB Console —— 复用后端 /api 接口的 REST 封装（对应 htlb-ui/src/api.js）
async function parseResponse(res: Response) {
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
  const text = await res.text()
  if (!text) return null
  const body = JSON.parse(text)
  if (body.code !== undefined && body.code !== 0 && body.code !== 200) {
    throw new Error(body.msg || '接口错误')
  }
  return body.data ?? body
}

function buildUrl(path: string, params: Record<string, unknown> = {}) {
  const qs = new URLSearchParams()
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== '') qs.set(k, String(v))
  })
  const s = qs.toString()
  return s ? `${path}?${s}` : path
}

export async function api(path: string, params: Record<string, unknown> = {}) {
  const res = await fetch(buildUrl(path, params))
  return parseResponse(res)
}

export async function requestApi(
  path: string,
  { method = 'GET', params = {}, body, headers = {} }: {
    method?: string
    params?: Record<string, unknown>
    body?: unknown
    headers?: Record<string, string>
  } = {},
) {
  const options: RequestInit = { method, headers: { ...headers } }
  if (body !== undefined) {
    options.headers = { ...options.headers, 'Content-Type': 'application/json' }
    options.body = JSON.stringify(body)
  }
  const res = await fetch(buildUrl(path, params), options)
  return parseResponse(res)
}

export function postApi(path: string, body?: unknown, headers: Record<string, string> = {}) {
  return requestApi(path, { method: 'POST', body, headers })
}

export function deleteApi(path: string, headers: Record<string, string> = {}) {
  return requestApi(path, { method: 'DELETE', headers })
}

export async function pageApi(path: string, params: Record<string, unknown> = {}) {
  const res = await fetch(buildUrl(path, params))
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
  const body = await res.json()
  if (body.code !== undefined && body.code !== 0 && body.code !== 200) throw new Error(body.msg || '接口错误')
  return { total: body.total, rows: body.rows || [] }
}

const ANON_KEY = 'htlb_anon_id'

export function getAnonId(): string {
  let id = localStorage.getItem(ANON_KEY)
  if (!id) {
    const rand =
      (crypto.randomUUID && crypto.randomUUID()) ||
      `${Date.now()}-${Math.random().toString(16).slice(2)}-${Math.random().toString(16).slice(2)}`
    id = `anon-${rand}`.replace(/[^A-Za-z0-9_-]/g, '').slice(0, 64)
    localStorage.setItem(ANON_KEY, id)
  }
  return id
}

export function anonHeaders(): Record<string, string> {
  return { 'X-Anon-Id': getAnonId() }
}
