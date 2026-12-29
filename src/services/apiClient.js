import { APP_CONFIG } from '../config/env.js'

let unauthorizedHandler = null

export function setUnauthorizedHandler(handler) {
  unauthorizedHandler = typeof handler === 'function' ? handler : null
}

export class ApiError extends Error {
  constructor(message, { status = 0, code = 'API_ERROR', details = null } = {}) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
    this.details = details
  }
}

function readStoredToken() {
  for (const storage of [window.localStorage, window.sessionStorage]) {
    try {
      const raw = storage.getItem(APP_CONFIG.authStorageKey)
      if (!raw) continue
      const parsed = JSON.parse(raw)
      if (parsed?.token) return parsed.token
    } catch {
      // Ignore storage access errors
    }
  }
  return null
}

/**
 * Lightweight native-fetch client shared by all PC1 backend services.
 * Handles base URL resolution, Bearer auth header, timeout, 204 responses,
 * AbortSignal cleanup, 401 expiry callback, and error normalization.
 */
export async function apiRequest(endpoint, options = {}) {
  if (!APP_CONFIG.isLiveApiConfigured) {
    throw new ApiError('Live API base URL is not configured (VITE_API_BASE_URL).', {
      code: 'MOCK_MODE',
    })
  }

  const {
    method = 'GET',
    body,
    headers = {},
    timeoutMs = APP_CONFIG.requestTimeoutMs,
    signal,
  } = options

  const controller = new AbortController()
  const timeoutId = window.setTimeout(() => controller.abort(), timeoutMs)
  const onExternalAbort = () => controller.abort()

  if (signal) {
    if (signal.aborted) {
      controller.abort()
    } else {
      signal.addEventListener('abort', onExternalAbort, { once: true })
    }
  }

  const token = readStoredToken()
  const isFormData = body instanceof FormData

  const requestHeaders = {
    Accept: 'application/json',
    ...(!isFormData && body !== undefined ? { 'Content-Type': 'application/json' } : {}),
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...headers,
  }

  try {
    const response = await fetch(`${APP_CONFIG.apiBaseUrl}${endpoint}`, {
      method,
      headers: requestHeaders,
      body: isFormData ? body : body !== undefined ? JSON.stringify(body) : undefined,
      signal: controller.signal,
    })

    if (response.status === 204) {
      return null
    }

    const contentType = response.headers.get('content-type') || ''
    const payload = contentType.includes('application/json')
      ? await response.json()
      : await response.text()

    if (!response.ok) {
      if (response.status === 401 && unauthorizedHandler) {
        unauthorizedHandler()
      }
      throw new ApiError(
        (typeof payload === 'object' && payload?.message) ||
          `Request failed with status ${response.status}`,
        {
          status: response.status,
          code: (typeof payload === 'object' && payload?.code) || 'HTTP_ERROR',
          details: payload,
        },
      )
    }

    return payload
  } catch (error) {
    if (error instanceof ApiError) {
      throw error
    }
    if (error?.name === 'AbortError') {
      throw new ApiError('Request timed out or was cancelled.', { code: 'TIMEOUT' })
    }
    throw new ApiError(error?.message || 'Network error while contacting PC1 API.', {
      code: 'NETWORK_ERROR',
    })
  } finally {
    window.clearTimeout(timeoutId)
    if (signal) {
      signal.removeEventListener('abort', onExternalAbort)
    }
  }
}

export const apiClient = {
  get: (endpoint, options) => apiRequest(endpoint, { ...options, method: 'GET' }),
  post: (endpoint, body, options) => apiRequest(endpoint, { ...options, method: 'POST', body }),
  put: (endpoint, body, options) => apiRequest(endpoint, { ...options, method: 'PUT', body }),
  delete: (endpoint, options) => apiRequest(endpoint, { ...options, method: 'DELETE' }),
}
