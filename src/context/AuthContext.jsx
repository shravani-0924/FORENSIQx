import { useCallback, useEffect, useMemo, useState } from 'react'
import { APP_CONFIG } from '../config/env.js'
import { setUnauthorizedHandler } from '../services/apiClient.js'
import { fetchCurrentUser, loginRequest, logoutRequest } from '../services/authService.js'
import { AuthContext } from './contextObjects.js'

function readStoredSession() {
  for (const storage of [window.localStorage, window.sessionStorage]) {
    try {
      const raw = storage.getItem(APP_CONFIG.authStorageKey)
      if (raw) return JSON.parse(raw)
    } catch {
      // Ignore storage access errors
    }
  }
  return null
}

function clearStoredSession() {
  for (const storage of [window.localStorage, window.sessionStorage]) {
    try {
      storage.removeItem(APP_CONFIG.authStorageKey)
    } catch {
      // Ignore storage access errors
    }
  }
}

function persistSession(session, rememberMe) {
  clearStoredSession()
  const target = rememberMe ? window.localStorage : window.sessionStorage
  try {
    target.setItem(APP_CONFIG.authStorageKey, JSON.stringify(session))
  } catch {
    // Ignore storage access errors
  }
}

export function AuthProvider({ children }) {
  const [session, setSession] = useState(() => readStoredSession())
  const [isLoading, setIsLoading] = useState(false)
  const [authError, setAuthError] = useState(null)

  const clearLocalSession = useCallback(() => {
    setSession(null)
    setAuthError(null)
    clearStoredSession()
  }, [])

  useEffect(() => {
    setUnauthorizedHandler(() => {
      clearLocalSession()
    })
    return () => setUnauthorizedHandler(null)
  }, [clearLocalSession])

  useEffect(() => {
    if (!APP_CONFIG.isLiveApiConfigured || !session?.token) return
    let active = true
    fetchCurrentUser()
      .then((user) => {
        if (active && user) {
          setSession((prev) => (prev ? { ...prev, user } : prev))
        }
      })
      .catch(() => {
        // 401 expiry is handled via apiClient unauthorizedHandler
      })
    return () => {
      active = false
    }
  }, [session?.token])

  const login = useCallback(async (credentials) => {
    setIsLoading(true)
    setAuthError(null)
    try {
      const result = await loginRequest(credentials)
      setSession(result)
      persistSession(result, Boolean(credentials?.rememberMe))
      return result
    } catch (error) {
      setAuthError(error.message || 'Authentication failed.')
      throw error
    } finally {
      setIsLoading(false)
    }
  }, [])

  const logout = useCallback(async () => {
    try {
      await logoutRequest()
    } catch {
      // Clear local session regardless of remote response
    }
    clearLocalSession()
  }, [clearLocalSession])

  const value = useMemo(
    () => ({
      session,
      user: session?.user ?? null,
      isAuthenticated: Boolean(session?.token),
      isSimulatedAuth: session?.mode !== 'live',
      isLoading,
      authError,
      clearAuthError: () => setAuthError(null),
      login,
      logout,
    }),
    [session, isLoading, authError, login, logout],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
