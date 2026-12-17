// REST client for the backend. Handles the auth session: the access token lives in
// memory, the refresh token in localStorage so a reload keeps the user logged in.
//
// The backend treats a reused (already rotated) refresh token as stolen and revokes
// every session of that user, so only one refresh may run at a time: in-flight
// refreshes are shared within a tab, and a Web Lock serializes them across tabs.

const API_URL = import.meta.env.VITE_API_URL
const REFRESH_TOKEN_KEY = 'bringit.refreshToken'
const REFRESH_LOCK_NAME = 'bringit-auth-refresh'

export class ApiError extends Error {
  readonly status: number

  constructor(status: number, message: string) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

export type TokenPair = {
  access_token: string
  refresh_token: string
  token_type: 'bearer'
  expires_in: number
}

type Method = 'GET' | 'POST'

type RequestOptions = {
  method?: Method
  body?: unknown
  /** Send the access token, refreshing the session when it has expired. */
  auth?: boolean
}

let accessToken: string | null = null
let refreshInFlight: Promise<void> | null = null
let onSessionEnd: (() => void) | null = null

export function getStoredRefreshToken(): string | null {
  return localStorage.getItem(REFRESH_TOKEN_KEY)
}

export function setSession(pair: TokenPair): void {
  accessToken = pair.access_token
  localStorage.setItem(REFRESH_TOKEN_KEY, pair.refresh_token)
}

export function clearSession(): void {
  accessToken = null
  localStorage.removeItem(REFRESH_TOKEN_KEY)
}

/** Called when the session ends on its own (the refresh token was rejected). */
export function setSessionEndHandler(handler: (() => void) | null): void {
  onSessionEnd = handler
}

export function refreshSession(): Promise<void> {
  refreshInFlight ??= withRefreshLock(refreshWithStoredToken).finally(() => {
    refreshInFlight = null
  })
  return refreshInFlight
}

export async function apiRequest<T>(
  path: string,
  { method = 'GET', body, auth = false }: RequestOptions = {},
): Promise<T> {
  if (!auth) return send<T>(path, method, body)

  if (!accessToken) await refreshSession()
  const usedToken = accessToken
  try {
    return await send<T>(path, method, body, usedToken)
  } catch (error) {
    if (!(error instanceof ApiError) || error.status !== 401) throw error
    // Another request may already have refreshed while this one was in flight.
    if (accessToken === usedToken) await refreshSession()
    return send<T>(path, method, body, accessToken)
  }
}

async function refreshWithStoredToken(): Promise<void> {
  // Read inside the lock: another tab may have rotated the token while we waited.
  const refreshToken = getStoredRefreshToken()
  if (!refreshToken) {
    endSession()
    throw new ApiError(401, 'Your session has expired. Please log in again.')
  }
  try {
    setSession(await send<TokenPair>('/auth/refresh', 'POST', { refresh_token: refreshToken }))
  } catch (error) {
    // Keep the session on network errors; only a rejected token ends it.
    if (error instanceof ApiError && error.status === 401) endSession()
    throw error
  }
}

function endSession(): void {
  clearSession()
  onSessionEnd?.()
}

function withRefreshLock(task: () => Promise<void>): Promise<void> {
  if (typeof navigator !== 'undefined' && navigator.locks) {
    return navigator.locks.request(REFRESH_LOCK_NAME, task)
  }
  return task()
}

async function send<T>(
  path: string,
  method: Method,
  body?: unknown,
  token?: string | null,
): Promise<T> {
  const headers: Record<string, string> = {}
  if (body !== undefined) headers['Content-Type'] = 'application/json'
  if (token) headers.Authorization = `Bearer ${token}`

  let response: Response
  try {
    response = await fetch(`${API_URL}${path}`, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
    })
  } catch {
    throw new ApiError(0, 'Cannot reach the server. Check your connection and try again.')
  }

  if (!response.ok) throw new ApiError(response.status, await readErrorMessage(response))
  if (response.status === 204) return undefined as T
  return (await response.json()) as T
}

// The backend sends {"detail": "message"}, or a list of errors for malformed requests.
async function readErrorMessage(response: Response): Promise<string> {
  try {
    const data: unknown = await response.json()
    if (data && typeof data === 'object' && 'detail' in data) {
      const { detail } = data
      if (typeof detail === 'string') return detail
      if (Array.isArray(detail) && typeof detail[0]?.msg === 'string') return detail[0].msg
    }
  } catch {
    // Not JSON; fall through to the generic message.
  }
  return 'Something went wrong. Please try again.'
}
