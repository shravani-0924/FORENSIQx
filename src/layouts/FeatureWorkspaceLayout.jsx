import { ArrowLeft } from 'lucide-react'
import { Badge, Button, ModeBanner } from '../components/ui/index.js'
import { ROUTES } from '../config/navigation.js'
import { useNavigation } from '../hooks/useNavigation.js'

/**
 * Shared layout shell for all 11 dedicated forensic/AI feature pages.
 * PC3 feature modules mount cleanly inside `children` without editing MainLayout or Sidebar.
 */
export function FeatureWorkspaceLayout({
  featureNumber,
  description,
  dataMode,
  modeMessage,
  actions,
  children,
}) {
  const { selectedCaseId, navigate } = useNavigation()

  return (
    <div className="fq-feature-workspace">
      <div className="fq-feature-bar">
        <div className="fq-feature-meta">
          <Button
            variant="ghost"
            size="sm"
            onClick={() => navigate(ROUTES.DASHBOARD)}
          >
            <ArrowLeft size={14} />
            Dashboard
          </Button>
          {featureNumber && (
            <Badge tone="indigo">Feature #{featureNumber}</Badge>
          )}
          <Badge tone="teal">
            <span className="mono">{selectedCaseId}</span>
          </Badge>
          {description && <span className="fq-feature-desc">{description}</span>}
        </div>
        {actions && <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>{actions}</div>}
      </div>

      <ModeBanner mode={dataMode} message={modeMessage} />

      {children}
    </div>
  )
}
