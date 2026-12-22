import type { Category, ChatReply, ChatTurn, Order, OrderStatus, Product, ProductContent, ProductPage, User } from './types'

const BASE = import.meta.env.VITE_API_URL ?? ''
const TOKEN_KEY = 'shopagent.token'

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message)
  }
}

export const tokenStore = {
  get: (): string | null => {
    try {
      return localStorage.getItem(TOKEN_KEY)
    } catch {
      return null
    }
  },
  set: (token: string | null) => {
    try {
      if (token) localStorage.setItem(TOKEN_KEY, token)
      else localStorage.removeItem(TOKEN_KEY)
    } catch {
      /* storage unavailable: session-only login */
    }
  },
}

/** FastAPI returns `detail` as a string for business errors and as a list for validation errors. */
export function errorMessage(body: unknown, status: number): string {
  const detail = (body as { detail?: unknown } | null)?.detail
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail) && detail[0]?.msg) return String(detail[0].msg)
  return `Lỗi ${status}`
}

export async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers)
  if (init.body && !headers.has('Content-Type')) headers.set('Content-Type', 'application/json')
  const token = tokenStore.get()
  if (token) headers.set('Authorization', `Bearer ${token}`)

  const res = await fetch(`${BASE}${path}`, { ...init, headers })
  if (res.status === 204) return undefined as T
  const body = await res.json().catch(() => null)
  if (!res.ok) {
    if (res.status === 401) tokenStore.set(null)
    throw new ApiError(res.status, errorMessage(body, res.status))
  }
  return body as T
}

const json = (data: unknown) => JSON.stringify(data)

export const api = {
  login: (email: string, password: string) =>
    request<{ access_token: string }>('/api/auth/login', { method: 'POST', body: json({ email, password }) }),
  me: () => request<User>('/api/auth/me'),
  categories: () => request<Category[]>('/api/categories'),
  products: (params: Record<string, string | number | boolean | undefined>) => {
    const qs = new URLSearchParams()
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== '' && v !== false) qs.set(k, String(v))
    })
    return request<ProductPage>(`/api/products?${qs}`)
  },
  placeOrder: (items: { product_id: number; quantity: number }[]) =>
    request<Order>('/api/orders', { method: 'POST', body: json({ items }) }),
  orders: () => request<Order[]>('/api/orders'),
  cancelOrder: (code: string) => request<Order>(`/api/orders/${code}/cancel`, { method: 'POST' }),
  setOrderStatus: (code: string, status: OrderStatus) =>
    request<Order>(`/api/admin/orders/${code}/status`, { method: 'PATCH', body: json({ status }) }),
  chat: (message: string, history: ChatTurn[]) =>
    request<ChatReply>('/api/ai/chat', { method: 'POST', body: json({ message, history }) }),
  updateProduct: (id: number, data: Partial<Product>) =>
    request<Product>(`/api/admin/products/${id}`, { method: 'PATCH', body: json(data) }),
  productContent: (id: number, apply: boolean) =>
    request<ProductContent>(`/api/admin/products/${id}/ai-content?apply=${apply}`, { method: 'POST' }),
}
