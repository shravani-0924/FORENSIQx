import { FolderOpen, Lock, Menu } from 'lucide-react'
import { APP_CONFIG, getDataModeLabel } from '../../config/env.js'
import { getRouteMeta, ROUTES } from '../../config/navigation.js'
import { useNavigation } from '../../hooks/useNavigation.js'
import { Badge, Button } from '../ui/index.js'
import './Header.css'

export function Header({ cases = [], headerActions }) {
  const { activePath, selectedCaseId, setSelectedCaseId, toggleMobileSidebar, navigate } =
    useNavigation()
  const meta = getRouteMeta(activePath)
  const isLive = APP_CONFIG.isLiveApiConfigured

  const caseOptions = cases.length
    ? cases
    : [{ id: selectedCaseId, name: selectedCaseId }]

  return (
    <header className="fq-header">
      <div className="fq-header-left">
        <button
          type="button"
          className="fq-mobile-menu-btn"
          onClick={toggleMobileSidebar}
          aria-label="Open navigation menu"
        >
          <Menu size={18} />
        </button>

        <div className="fq-header-titles">
          <h1 className="fq-header-title">{meta.label}</h1>
          {meta.subtitle && <p className="fq-header-subtitle">{meta.subtitle}</p>}
        </div>
      </div>

      <div className="fq-header-right">
        <label className="fq-case-switcher" title="Active case context shared across pages">
          <FolderOpen size={13} />
          <span>Case</span>
          <select
            value={selectedCaseId}
            onChange={(event) => setSelectedCaseId(event.target.value)}
            aria-label="Select active case"
          >
            {caseOptions.map((item) => (
              <option key={item.id} value={item.id}>
                {item.id}
              </option>
            ))}
          </select>
        </label>

        <Badge tone={isLive ? 'success' : 'warning'} dot>
          {getDataModeLabel()}
        </Badge>

        {headerActions}

        <Button
          variant="ghost"
          size="sm"
          onClick={() => navigate(ROUTES.SECURITY_SETTINGS)}
          title="Security and Authentication Interface"
          aria-label="Open Security and Authentication settings"
        >
          <Lock size={15} />
        </Button>
      </div>
    </header>
  )
}
