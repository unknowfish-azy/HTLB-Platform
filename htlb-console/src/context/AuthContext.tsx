import { createContext, useContext, useState, type ReactNode } from 'react'

/**
 * 登录态全局上下文（免登录模式）
 *
 * 后端 Shiro 已对 /api/htlb/** 匿名放行，Console 不再强制登录：
 * user 缺省即为 'anon'，路由守卫恒放行；账号登录（/api/login）保留，
 * 仅用于需要管理后台身份的场景。localStorage `htlb_auth_v1` 记住
 * 曾登录过的用户名用于展示，服务端会话过期不影响使用。
 */

const AUTH_KEY = 'htlb_auth_v1'

type AuthContextValue = {
  user: string | null
  login: (username: string, password: string, code: string, rememberMe: boolean) => Promise<void>
  logout: () => void
}

const AuthContext = createContext<AuthContextValue | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<string | null>(() => localStorage.getItem(AUTH_KEY) ?? 'anon')

  const login = async (username: string, password: string, code: string, rememberMe: boolean) => {
    // RuoYi 的 /login 是表单参数绑定（非 JSON body），必须用 urlencoded 提交；
    // 验证码参数名是 validateCode（ShiroConstants.CURRENT_VALIDATECODE）
    const body = new URLSearchParams({
      username,
      password,
      validateCode: code,
      rememberMe: String(rememberMe),
    })
    const res = await fetch('/api/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
      body,
    })
    const data = await res.json()
    if (data.code !== 0 && data.code !== 200) {
      throw new Error(data.msg || '登录失败')
    }
    localStorage.setItem(AUTH_KEY, username)
    setUser(username)
  }

  const logout = () => {
    // 服务端清 Shiro 会话（fire-and-forget，302 到登录页的响应忽略）；
    // 免登录模式下 user 回落到 'anon'，路由守卫依然放行
    fetch('/api/logout').catch(() => {})
    localStorage.removeItem(AUTH_KEY)
    setUser('anon')
  }

  return <AuthContext.Provider value={{ user, login, logout }}>{children}</AuthContext.Provider>
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth 必须在 AuthProvider 内使用')
  return ctx
}
