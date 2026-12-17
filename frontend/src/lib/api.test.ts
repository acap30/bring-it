import { afterEach, expect, test, vi } from 'vitest'
import { apiRequest, clearSession, getStoredRefreshToken, setSession } from './api'

function jsonResponse(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { 'Content-Type': 'application/json' },
  })
}

afterEach(() => {
  vi.unstubAllGlobals()
  clearSession()
})

// The backend revokes every session of a user when a rotated refresh token is reused,
// so parallel 401s must never trigger more than one refresh.
test('parallel requests that get 401 share a single token refresh', async () => {
  setSession({
    access_token: 'expired-access',
    refresh_token: 'refresh-1',
    token_type: 'bearer',
    expires_in: 900,
  })

  const fetchMock = vi.fn(async (url: string, init?: RequestInit) => {
    if (url.endsWith('/auth/refresh')) {
      // Hold the refresh so every 401 arrives while it is still in flight.
      await new Promise((resolve) => setTimeout(resolve, 20))
      return jsonResponse(200, {
        access_token: 'fresh-access',
        refresh_token: 'refresh-2',
        token_type: 'bearer',
        expires_in: 900,
      })
    }
    const authorization = new Headers(init?.headers).get('Authorization')
    return authorization === 'Bearer fresh-access'
      ? jsonResponse(200, { ok: true })
      : jsonResponse(401, { detail: 'Token expired.' })
  })
  vi.stubGlobal('fetch', fetchMock)

  const results = await Promise.all([
    apiRequest('/users/me', { auth: true }),
    apiRequest('/users/me', { auth: true }),
    apiRequest('/users/me', { auth: true }),
  ])

  expect(results).toEqual([{ ok: true }, { ok: true }, { ok: true }])
  const refreshCalls = fetchMock.mock.calls.filter(([url]) => url.endsWith('/auth/refresh'))
  expect(refreshCalls).toHaveLength(1)
  expect(JSON.parse(refreshCalls[0][1]?.body as string)).toEqual({ refresh_token: 'refresh-1' })
  expect(getStoredRefreshToken()).toBe('refresh-2')
})
