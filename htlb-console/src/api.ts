// HTLB Console —— 复用后端 /api 接口的 REST 封装（对应 htlb-ui/src/api.js）
async function parseResponse(res: Response) {
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
  const text = await res.text()
  if (!text) return null
  let body: any
  try {
    body = JSON.parse(text)
  } catch {
    // 会话过期时后端把请求 302 到登录页，返回的是 HTML 而非 JSON
    localStorage.removeItem('htlb_auth_v1')
    throw new Error('登录已失效，请重新登录')
  }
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

/**
 * 读取各类薄代理的在线状态，返回 'online' / 'offline' 之类的原始字符串。
 *
 * 后端约定不统一：`stock` / `mini` 的 status 走 `success(Object)`，结果在 `data`；
 * 而 `rag` / `bazi` / `wuxing` 走 `success(String)`，结果只放在 `msg`、`data` 为空。
 * 直接用 `api()` 取到的是 `data ?? body`，后者情况下拿到的是整个响应对象，
 * `s === 'online'` 恒为 false —— 页面会误判离线，八字/五行页也因此不自动起算。
 * 这里两种约定都认。
 */
export async function statusApi(path: string): Promise<string> {
  const r = await api(path)
  if (typeof r === 'string') return r
  const msg = (r as { msg?: unknown } | null)?.msg
  return typeof msg === 'string' ? msg : ''
}
