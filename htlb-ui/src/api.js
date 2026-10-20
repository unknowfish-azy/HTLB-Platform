// 简易 REST 封装
async function parseResponse(res) {
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
  const text = await res.text()
  if (!text) return null
  const body = JSON.parse(text)
  if (body.code !== undefined && body.code !== 0 && body.code !== 200) {
    throw new Error(body.msg || '接口错误')
  }
  return body.data ?? body
}

function buildUrl(path, params = {}) {
  const qs = new URLSearchParams()
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && v !== '') qs.set(k, v)
  })
  return qs.toString() ? `${path}?${qs}` : path
}

export async function api(path, params = {}) {
  const res = await fetch(buildUrl(path, params))
  return parseResponse(res)
}

export async function requestApi(path, { method = 'GET', params = {}, body, headers = {} } = {}) {
  const options = { method, headers: { ...headers } }
  if (body !== undefined) {
    options.headers['Content-Type'] = 'application/json'
    options.body = JSON.stringify(body)
  }
  const res = await fetch(buildUrl(path, params), options)
  return parseResponse(res)
}

export async function postApi(path, body, headers = {}) {
  return requestApi(path, { method: 'POST', body, headers })
}

export async function deleteApi(path, headers = {}) {
  return requestApi(path, { method: 'DELETE', headers })
}

export async function pageApi(path, params = {}) {
  const res = await fetch(buildUrl(path, params))
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
  const body = await res.json()
  if (body.code !== undefined && body.code !== 0 && body.code !== 200) throw new Error(body.msg || '接口错误')
  return { total: body.total, rows: body.rows || [] }
}

const ANON_KEY = 'htlb_anon_id'

export function getAnonId() {
  let id = localStorage.getItem(ANON_KEY)
  if (!id) {
    const rand = (crypto.randomUUID && crypto.randomUUID()) ||
      `${Date.now()}-${Math.random().toString(16).slice(2)}-${Math.random().toString(16).slice(2)}`
    id = `anon-${rand}`.replace(/[^A-Za-z0-9_-]/g, '').slice(0, 64)
    localStorage.setItem(ANON_KEY, id)
  }
  return id
}

export function anonHeaders() {
  return { 'X-Anon-Id': getAnonId() }
}
