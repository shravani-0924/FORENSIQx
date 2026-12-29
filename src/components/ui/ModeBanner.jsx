import { Database, Radio } from 'lucide-react'
import { APP_CONFIG } from '../../config/env.js'

/**
 * Clearly distinguishes simulated demo data from real PC1 backend API responses.
 */
export function ModeBanner({ mode, message }) {
  const isLive = mode ? mode === 'live' : APP_CONFIG.isLiveApiConfigured

  return (
    <div
      className={`fq-banner ${isLive ? 'fq-banner-mode-live' : 'fq-banner-mode-sim'}`}
      role="status"
    >
      <div className="fq-banner-left">
        {isLive ? <Radio size={14} /> : <Database size={14} />}
        <span>
          <strong>{isLive ? 'Live API Mode' : 'Simulated Demo Mode'}</strong>
          {' — '}
          {message ||
            (isLive
              ? `Connected to PC1 backend (${APP_CONFIG.apiBaseUrl}).`
              : 'Showing local mock data until PC1 backend (VITE_API_BASE_URL) is connected.')}
        </span>
      </div>
    </div>
  )
}
