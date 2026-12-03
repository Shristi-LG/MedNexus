// Small fetch wrapper for the MedNexus API (/api/v1).
//
// - Sends the access token and, when it has expired, refreshes it once (a single
//   refresh is shared by concurrent requests) and retries the request.
// - Turns error responses into ApiError, with the server's code, message and
//   per-field validation details.
// - Calls the session-expired handler when the session cannot be recovered.

const BASE = import.meta.env.VITE_API_BASE || '/api/v1'
const ACCESS = 'access_token'
const REFRESH = 'refresh_token'

export class ApiError extends Error {
  constructor(status, code, message, details = {}) {
    super(message)
    this.status = status
    this.code = code
    this.details = details || {}
  }
}

export const session = {
  get accessToken() {
    return localStorage.getItem(ACCESS)
  },
  get refreshToken() {
    return localStorage.getItem(REFRESH)
  },
  save({ access_token, refresh_token }) {
    if (access_token) localStorage.setItem(ACCESS, access_token)
    if (refresh_token) localStorage.setItem(REFRESH, refresh_token)
  },
  clear() {
    localStorage.removeItem(ACCESS)
    localStorage.removeItem(REFRESH)
    // Tokens stored by the v1 frontend.
    localStorage.removeItem('token')
  },
}

let onSessionExpired = () => {}
export function setSessionExpiredHandler(handler) {
  onSessionExpired = handler
}

function buildUrl(path, query) {
  const params = new URLSearchParams()
  for (const [key, value] of Object.entries(query || {})) {
    if (value !== undefined && value !== null && value !== '') params.set(key, value)
  }
  const qs = params.toString()
  return `${BASE}${path}${qs ? `?${qs}` : ''}`
}

async function parseError(response) {
  const body = await response.json().catch(() => null)
  const error = body && body.error
  if (error) return new ApiError(response.status, error.code, error.message, error.details)
  return new ApiError(response.status, 'http_error', `Request failed (${response.status}).`)
}

let refreshing = null
function refreshSession() {
  if (!refreshing) {
    refreshing = (async () => {
      const response = await fetch(`${BASE}/auth/refresh`, {
        method: 'POST',
        headers: { Authorization: `Bearer ${session.refreshToken}` },
      })
      if (!response.ok) throw await parseError(response)
      session.save(await response.json())
    })().finally(() => {
      refreshing = null
    })
  }
  return refreshing
}

/**
 * request('/appointments', { method: 'POST', body: {...} })
 * Options: method, body (JSON), query (object), raw (return the Response), auth (default true).
 */
export async function request(path, { method = 'GET', body, query, raw = false, auth = true } = {}, retried = false) {
  const headers = {}
  if (body !== undefined) headers['Content-Type'] = 'application/json'
  if (auth && session.accessToken) headers.Authorization = `Bearer ${session.accessToken}`

  const response = await fetch(buildUrl(path, query), {
    method,
    headers,
    body: body === undefined ? undefined : JSON.stringify(body),
  })

  if (response.ok) {
    if (raw) return response
    if (response.status === 204) return null
    return response.json()
  }

  const error = await parseError(response)
  if (auth && response.status === 401) {
    if (error.code === 'token_expired' && session.refreshToken && !retried) {
      try {
        await refreshSession()
      } catch {
        session.clear()
        onSessionExpired(error)
        throw error
      }
      return request(path, { method, body, query, raw, auth }, true)
    }
    session.clear()
    onSessionExpired(error)
  }
  throw error
}

export const api = {
  get: (path, query) => request(path, { query }),
  post: (path, body) => request(path, { method: 'POST', body: body ?? {} }),
  put: (path, body) => request(path, { method: 'PUT', body }),
  patch: (path, body) => request(path, { method: 'PATCH', body }),
  delete: (path) => request(path, { method: 'DELETE' }),
}

/** Download a file from an API path (e.g. an export's download_url) and save it. */
export async function downloadFile(path, fallbackName = 'download') {
  const relative = path.startsWith(BASE) ? path.slice(BASE.length) : path
  const response = await request(relative, { raw: true })
  const disposition = response.headers.get('Content-Disposition') || ''
  const match = disposition.match(/filename="?([^"]+)"?/)
  const blob = await response.blob()
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = match ? match[1] : fallbackName
  document.body.appendChild(link)
  link.click()
  link.remove()
  URL.revokeObjectURL(url)
}

/** A readable message for an error, including the first validation detail. */
export function errorMessage(error) {
  if (!(error instanceof ApiError)) return error?.message || 'Something went wrong.'
  const entries = Object.entries(error.details || {})
  if (error.code === 'validation_failed' && entries.length) {
    return entries
      .map(([field, messages]) => `${field.replace(/_/g, ' ')}: ${flatten(messages).join(' ')}`)
      .join(' · ')
  }
  return error.message
}

function flatten(messages) {
  if (Array.isArray(messages)) return messages.flatMap(flatten)
  if (messages && typeof messages === 'object') return Object.values(messages).flatMap(flatten)
  return [String(messages)]
}
