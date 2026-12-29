import {
  Bell,
  CheckCircle2,
  Eye,
  EyeOff,
  FileSearch,
  Fingerprint,
  Lock,
  LogIn,
  Mail,
  Shield,
  ShieldCheck,
} from 'lucide-react'
import { useState } from 'react'
import { Button, ErrorBanner, ModeBanner } from '../../components/ui/index.js'
import { APP_CONFIG } from '../../config/env.js'
import { ROUTES } from '../../config/navigation.js'
import { useAuth } from '../../hooks/useAuth.js'
import { useNavigation } from '../../hooks/useNavigation.js'
import './LoginPage.css'

const ORBIT_NODES = [
  { icon: Shield, style: { top: '8%', left: '46%' }, label: 'Privacy' },
  { icon: Fingerprint, style: { top: '28%', right: '14%' }, label: 'DNA' },
  { icon: Bell, style: { bottom: '28%', right: '16%' }, label: 'Alerts' },
  { icon: FileSearch, style: { bottom: '8%', left: '44%' }, label: 'Audit' },
  { icon: Lock, style: { bottom: '28%', left: '15%' }, label: 'Auth' },
]

export function LoginPage() {
  const { login, isLoading, authError, clearAuthError } = useAuth()
  const { navigate } = useNavigation()

  const [username, setUsername] = useState('admin')
  const [password, setPassword] = useState('forensiq-demo')
  const [rememberMe, setRememberMe] = useState(true)
  const [showPassword, setShowPassword] = useState(false)
  const [localError, setLocalError] = useState('')
  const [forgotMessage, setForgotMessage] = useState('')

  const handleSubmit = async (event) => {
    event.preventDefault()
    setLocalError('')
    setForgotMessage('')
    clearAuthError()

    if (!username.trim() || !password.trim()) {
      setLocalError('Please enter both your username and password.')
      return
    }

    try {
      await login({ username, password, rememberMe })
      navigate(ROUTES.DASHBOARD)
    } catch (error) {
      setLocalError(error?.message || 'Unable to sign in. Please verify your credentials.')
    }
  }

  return (
    <div className="fq-login-page">
      <div className="fq-login-shell">
        {/* Left Auth Form */}
        <section className="fq-login-left" aria-label="Sign in form">
          <div className="fq-login-brand">
            <span className="fq-login-brand-mark" aria-hidden="true">
              <ShieldCheck size={20} />
            </span>
            <span className="fq-login-brand-name">{APP_CONFIG.appName}</span>
          </div>

          <h1 className="fq-login-heading">Sign In To Your Account</h1>
          <p className="fq-login-subheading">
            {APP_CONFIG.appSubtitle} · Security and Authentication Interface
          </p>

          <form className="fq-login-form" onSubmit={handleSubmit} noValidate>
            {(localError || authError) && <ErrorBanner message={localError || authError} />}

            <div className="fq-field">
              <label className="fq-label" htmlFor="login-username">
                Username
              </label>
              <div className="fq-input-icon-wrap">
                <Mail size={16} className="fq-input-icon-left" aria-hidden="true" />
                <input
                  id="login-username"
                  type="text"
                  className="fq-input"
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  placeholder="Enter investigator username"
                  autoComplete="username"
                />
              </div>
            </div>

            <div className="fq-field">
              <label className="fq-label" htmlFor="login-password">
                Password
              </label>
              <div className="fq-input-icon-wrap">
                <Lock size={16} className="fq-input-icon-left" aria-hidden="true" />
                <input
                  id="login-password"
                  type={showPassword ? 'text' : 'password'}
                  className="fq-input"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Enter password"
                  autoComplete="current-password"
                />
                <button
                  type="button"
                  className="fq-pw-toggle"
                  onClick={() => setShowPassword((prev) => !prev)}
                  aria-label={showPassword ? 'Hide password' : 'Show password'}
                >
                  {showPassword ? <EyeOff size={16} /> : <Eye size={16} />}
                </button>
              </div>
            </div>

            <div className="fq-login-options">
              <label className="fq-checkbox-label">
                <input
                  type="checkbox"
                  checked={rememberMe}
                  onChange={(e) => setRememberMe(e.target.checked)}
                />
                <span>Remember For 30 Days</span>
              </label>

              <button
                type="button"
                className="fq-link-btn"
                onClick={() =>
                  setForgotMessage(
                    'Password reset requests are handled by the PC1 authentication service once connected.',
                  )
                }
              >
                Forgot Password
              </button>
            </div>

            {forgotMessage && (
              <div className="fq-banner fq-banner-mode-sim" role="status">
                <span>{forgotMessage}</span>
              </div>
            )}

            <Button type="submit" variant="primary" size="lg" fullWidth disabled={isLoading}>
              <span>{isLoading ? 'Signing In...' : 'Sign In'}</span>
              <LogIn size={16} />
            </Button>

            <ModeBanner
              message={
                APP_CONFIG.isLiveApiConfigured
                  ? `Authenticating against PC1 API (${APP_CONFIG.apiBaseUrl}).`
                  : 'Demo authentication active. Any non-empty credentials enter the simulated workspace.'
              }
            />
          </form>

          <p className="fq-login-hint">
            Protected forensic workspace · Session persisted via{' '}
            {rememberMe ? 'localStorage' : 'sessionStorage'}
          </p>
        </section>

        {/* Right Security Overview Visual */}
        <aside className="fq-login-visual" aria-label="Security capabilities overview">
          <div className="fq-radar-wrap" aria-hidden="true">
            <div className="fq-radar-ring fq-radar-ring-3" />
            <div className="fq-radar-ring fq-radar-ring-2" />
            <div className="fq-radar-ring fq-radar-ring-1" />
            {ORBIT_NODES.map((node) => {
              const Icon = node.icon
              return (
                <div key={node.label} className="fq-orbit-node" style={node.style}>
                  <Icon size={15} />
                </div>
              )
            })}
            <div className="fq-radar-core">
              <ShieldCheck size={34} />
            </div>
          </div>

          <div className="fq-stack" style={{ gap: 12 }}>
            <div className="fq-login-checks">
              <div className="fq-login-check-pill">
                <CheckCircle2 size={15} />
                <span>Real-Time Contradiction Checks</span>
              </div>
              <div className="fq-login-check-pill">
                <CheckCircle2 size={15} />
                <span>Cryptographic Evidence DNA</span>
              </div>
              <div className="fq-login-check-pill">
                <CheckCircle2 size={15} />
                <span>Privacy-Aware Redaction</span>
              </div>
              <div className="fq-login-check-pill">
                <CheckCircle2 size={15} />
                <span>Source-Grounded Verification</span>
              </div>
            </div>

            <div className="fq-login-trust-row">
              <div className="fq-trust-tile">
                <div className="fq-trust-title">Seamless</div>
                <div className="fq-trust-sub">Investigation Flow</div>
              </div>
              <div className="fq-trust-tile">
                <div className="fq-trust-title">Verifiable</div>
                <div className="fq-trust-sub">Hash Chain Audit</div>
              </div>
              <div className="fq-trust-tile">
                <div className="fq-trust-title">Secure</div>
                <div className="fq-trust-sub">By Design</div>
              </div>
            </div>
          </div>
        </aside>
      </div>
    </div>
  )
}
