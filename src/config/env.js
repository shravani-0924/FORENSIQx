/**
 * Runtime environment configuration for FORENSIQ frontend.
 *
 * PC1 integration:
 *   Set VITE_API_BASE_URL in a local `.env` file (e.g. http://localhost:8000/api)
 *   to switch services from simulated demo data to live backend requests.
 */

const rawBaseUrl = import.meta.env.VITE_API_BASE_URL ?? ''
const normalizedBaseUrl = rawBaseUrl.trim().replace(/\/+$/, '')

const explicitMockFlag = String(import.meta.env.VITE_USE_MOCK_DATA ?? '').toLowerCase()

export const APP_CONFIG = {
  appName: 'FORENSIQ',
  appSubtitle: 'Forensic Report Assistant',
  apiBaseUrl: normalizedBaseUrl,
  isLiveApiConfigured: normalizedBaseUrl.length > 0 && explicitMockFlag !== 'true',
  requestTimeoutMs: 15000,
  authStorageKey: 'forensiq_auth_session',
}

export function getDataModeLabel() {
  return APP_CONFIG.isLiveApiConfigured ? 'Live API' : 'Simulated Demo'
}
