import { APP_CONFIG } from '../config/env.js'
import { apiClient } from './apiClient.js'

/**
 * PC1 Backend Contract — Feature #12: Security and Authentication Interface
 *
 * Expected live endpoints:
 *   POST /auth/login
 *   POST /auth/logout
 *   GET  /auth/me
 */

export async function loginRequest({ username, password, rememberMe }) {
  if (!APP_CONFIG.isLiveApiConfigured) {
    if (!username?.trim() || !password?.trim()) {
      throw new Error('Please enter both username and password.')
    }
    return {
      mode: 'simulated',
      token: 'simulated-demo-token',
      rememberMe: Boolean(rememberMe),
      user: {
        id: 'INV-001',
        username: username.trim(),
        displayName: username.trim() === 'admin' ? 'Lead Investigator' : username.trim(),
        role: 'Lead Forensic Investigator',
        email: `${username.trim().toLowerCase().replace(/\s+/g, '.')}@forensiq.local`,
        department: 'Digital Forensics Unit',
        mfaEnabled: true,
      },
      issuedAt: new Date().toISOString(),
    }
  }

  const data = await apiClient.post('/auth/login', { username, password, rememberMe })
  return { ...data, mode: 'live' }
}

export async function logoutRequest() {
  if (!APP_CONFIG.isLiveApiConfigured) {
    return { ok: true, mode: 'simulated' }
  }
  return apiClient.post('/auth/logout')
}

export async function fetchCurrentUser() {
  if (!APP_CONFIG.isLiveApiConfigured) {
    return null
  }
  return apiClient.get('/auth/me')
}
