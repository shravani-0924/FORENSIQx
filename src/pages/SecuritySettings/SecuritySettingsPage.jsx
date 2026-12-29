import { CheckCircle2, Lock, LogOut, ShieldCheck } from 'lucide-react'
import { Badge, Button, Card, ModeBanner } from '../../components/ui/index.js'
import { APP_CONFIG } from '../../config/env.js'
import { ROUTES } from '../../config/navigation.js'
import { useAuth } from '../../hooks/useAuth.js'
import { useNavigation } from '../../hooks/useNavigation.js'

export function SecuritySettingsPage() {
  const { user, session, isSimulatedAuth, logout } = useAuth()
  const { navigate } = useNavigation()

  const handleLogout = async () => {
    await logout()
    navigate(ROUTES.LOGIN)
  }

  return (
    <div className="fq-stack">
      <ModeBanner
        mode={isSimulatedAuth ? 'simulated' : 'live'}
        message={
          isSimulatedAuth
            ? 'Feature #12 (Security and Authentication Interface) — active session is simulated locally.'
            : `Authenticated against live PC1 backend (${APP_CONFIG.apiBaseUrl}).`
        }
      />

      <div className="fq-grid-2">
        <Card
          title="Authenticated Investigator Session"
          subtitle="Current session profile and role details"
          action={<Badge tone={isSimulatedAuth ? 'warning' : 'success'} dot>{isSimulatedAuth ? 'Simulated' : 'Live'}</Badge>}
        >
          <div className="fq-stack" style={{ gap: 10 }}>
            <div className="fq-row-between fq-text-sm">
              <span className="fq-muted">Display Name</span>
              <strong>{user?.displayName || 'Lead Investigator'}</strong>
            </div>
            <div className="fq-row-between fq-text-sm">
              <span className="fq-muted">Username</span>
              <span className="mono">{user?.username || 'admin'}</span>
            </div>
            <div className="fq-row-between fq-text-sm">
              <span className="fq-muted">Role</span>
              <span>{user?.role || 'Lead Forensic Investigator'}</span>
            </div>
            <div className="fq-row-between fq-text-sm">
              <span className="fq-muted">Email</span>
              <span className="mono fq-text-xs">{user?.email || 'lead@forensiq.local'}</span>
            </div>
            <div className="fq-row-between fq-text-sm">
              <span className="fq-muted">Persistence</span>
              <span>{session?.rememberMe ? 'localStorage (Remember 30 days)' : 'sessionStorage (Browser tab)'}</span>
            </div>

            <div className="fq-divider" />

            <Button variant="danger" size="sm" onClick={handleLogout}>
              <LogOut size={14} />
              Sign Out of FORENSIQ
            </Button>
          </div>
        </Card>

        <Card
          title="PC1 Authentication Integration Status"
          subtitle="Security controls ready for backend wiring"
          action={<ShieldCheck size={18} style={{ color: 'var(--accent-teal-hover)' }} />}
        >
          <div className="fq-stack" style={{ gap: 10 }}>
            {[
              { label: 'Bearer Token Injection (apiClient.js)', ok: true },
              { label: '401 Session Expiry Callback Handler', ok: true },
              { label: 'Protected Route Guarding in App.jsx', ok: true },
              { label: 'Live PC1 API Base URL Configured', ok: APP_CONFIG.isLiveApiConfigured },
            ].map((item) => (
              <div key={item.label} className="fq-row-between fq-text-xs">
                <span className="fq-secondary">{item.label}</span>
                {item.ok ? (
                  <CheckCircle2 size={15} style={{ color: 'var(--status-success)' }} />
                ) : (
                  <Badge tone="warning">
                    <Lock size={10} />
                    Pending VITE_API_BASE_URL
                  </Badge>
                )}
              </div>
            ))}
          </div>
        </Card>
      </div>
    </div>
  )
}
