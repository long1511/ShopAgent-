import { afterEach, describe, expect, it, vi } from 'vitest'
import { ApiError, errorMessage, request, tokenStore } from './api'

afterEach(() => {
  vi.unstubAllGlobals()
  tokenStore.set(null)
})

describe('errorMessage', () => {
  it('reads business and validation errors from FastAPI', () => {
    expect(errorMessage({ detail: 'Không đủ hàng' }, 422)).toBe('Không đủ hàng')
    expect(errorMessage({ detail: [{ msg: 'field required' }] }, 422)).toBe('field required')
    expect(errorMessage(null, 500)).toBe('Lỗi 500')
  })
})

describe('request', () => {
  it('sends the bearer token and JSON body', async () => {
    tokenStore.set('abc')
    const fetchMock = vi.fn().mockResolvedValue(new Response(JSON.stringify({ ok: 1 }), { status: 200 }))
    vi.stubGlobal('fetch', fetchMock)
    await request('/api/x', { method: 'POST', body: '{}' })
    const headers = fetchMock.mock.calls[0][1].headers as Headers
    expect(headers.get('Authorization')).toBe('Bearer abc')
    expect(headers.get('Content-Type')).toBe('application/json')
  })

  it('throws ApiError and drops the token on 401', async () => {
    tokenStore.set('expired')
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(JSON.stringify({ detail: 'Chưa đăng nhập' }), { status: 401 })))
    await expect(request('/api/auth/me')).rejects.toEqual(new ApiError(401, 'Chưa đăng nhập'))
    expect(tokenStore.get()).toBeNull()
  })
})
