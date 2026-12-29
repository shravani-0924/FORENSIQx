import { LogOut, PanelLeftClose, PanelLeftOpen, ShieldCheck } from 'lucide-react'
import { APP_CONFIG } from '../../config/env.js'
import { ACCOUNT_NAV_ITEMS, ROUTES, SIDEBAR_SECTIONS } from '../../config/navigation.js'
import { useAuth } from '../../hooks/useAuth.js'
import { useNavigation } from '../../hooks/useNavigation.js'
import './Sidebar.css'

export function Sidebar() {
  const { user, logout } = useAuth()
  const {
    activePath,
    navigate,
    isSidebarCollapsed,
    toggleSidebarCollapse,
    isMobileSidebarOpen,
    setMobileSidebarOpen,
  } = useNavigation()

  const initials = (user?.displayName || 'LI')
    .split(' ')
    .map((part) => part[0])
    .join('')
    .slice(0, 2)
    .toUpperCase()

  const handleSignOut = async () => {
    await logout()
    navigate(ROUTES.LOGIN)
  }

  return (
    <>
      <div
        className={`fq-sidebar-backdrop ${isMobileSidebarOpen ? 'mobile-open' : ''}`}
        onClick={() => setMobileSidebarOpen(false)}
        aria-hidden="true"
      />
      <aside
        className={`fq-sidebar ${isSidebarCollapsed ? 'collapsed' : ''} ${
          isMobileSidebarOpen ? 'mobile-open' : ''
        }`}
        aria-label="Primary navigation"
      >
        <div className="fq-sidebar-brand">
          <button
            type="button"
            className="fq-brand-link"
            onClick={() => navigate(ROUTES.DASHBOARD)}
            title={APP_CONFIG.appName}
          >
            <span className="fq-brand-mark" aria-hidden="true">
              <ShieldCheck size={18} />
            </span>
            {!isSidebarCollapsed && (
              <span className="fq-brand-text">
                <div className="fq-brand-name">{APP_CONFIG.appName}</div>
                <div className="fq-brand-sub">{APP_CONFIG.appSubtitle}</div>
              </span>
            )}
          </button>

          {!isSidebarCollapsed && (
            <button
              type="button"
              className="fq-collapse-btn"
              onClick={toggleSidebarCollapse}
              title="Collapse sidebar"
              aria-label="Collapse sidebar"
            >
              <PanelLeftClose size={16} />
            </button>
          )}
        </div>

        {isSidebarCollapsed && (
          <div style={{ display: 'flex', justifyContent: 'center', paddingTop: 8 }}>
            <button
              type="button"
              className="fq-collapse-btn"
              onClick={toggleSidebarCollapse}
              title="Expand sidebar"
              aria-label="Expand sidebar"
            >
              <PanelLeftOpen size={16} />
            </button>
          </div>
        )}

        <nav className="fq-sidebar-nav">
          {SIDEBAR_SECTIONS.map((section) => (
            <div key={section.id} className="fq-nav-section">
              {!isSidebarCollapsed && (
                <div className="fq-nav-section-label">{section.label}</div>
              )}
              {section.items.map((item) => {
                const Icon = item.icon
                const isActive = activePath === item.path
                return (
                  <button
                    key={item.path}
                    type="button"
                    className={`fq-nav-item ${isActive ? 'active' : ''}`}
                    onClick={() => navigate(item.path)}
                    title={isSidebarCollapsed ? item.label : undefined}
                    aria-current={isActive ? 'page' : undefined}
                  >
                    <Icon size={17} className="fq-nav-icon" />
                    {!isSidebarCollapsed && <span className="fq-nav-label">{item.label}</span>}
                  </button>
                )
              })}
            </div>
          ))}
        </nav>

        <div className="fq-sidebar-footer">
          {ACCOUNT_NAV_ITEMS.map((item) => {
            const Icon = item.icon
            const isActive = activePath === item.path
            return (
              <button
                key={item.path}
                type="button"
                className={`fq-nav-item ${isActive ? 'active' : ''}`}
                onClick={() => navigate(item.path)}
                title={isSidebarCollapsed ? item.label : undefined}
                aria-current={isActive ? 'page' : undefined}
              >
                <Icon size={17} className="fq-nav-icon" />
                {!isSidebarCollapsed && <span className="fq-nav-label">{item.label}</span>}
              </button>
            )
          })}

          {!isSidebarCollapsed && (
            <div className="fq-user-card">
              <div className="fq-user-avatar">
                {initials}
                <span className="fq-online-dot" aria-hidden="true" />
              </div>
              <div className="fq-user-info">
                <div className="fq-user-name">{user?.displayName || 'Lead Investigator'}</div>
                <div className="fq-user-role">{user?.role || 'Digital Forensics Unit'}</div>
              </div>
            </div>
          )}

          <button
            type="button"
            className="fq-nav-item"
            onClick={handleSignOut}
            title={isSidebarCollapsed ? 'Sign Out' : undefined}
          >
            <LogOut size={17} className="fq-nav-icon" />
            {!isSidebarCollapsed && <span className="fq-nav-label">Sign Out</span>}
          </button>
        </div>
      </aside>
    </>
  )
}
