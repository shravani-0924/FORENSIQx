import { AlertTriangle, CheckCircle2, ChevronDown, ChevronUp } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Badge, Button, Card, ErrorBanner, LoadingState, StatusPill } from '../../components/ui/index.js'
import { useNavigation } from '../../hooks/useNavigation.js'
import { FeatureWorkspaceLayout } from '../../layouts/FeatureWorkspaceLayout.jsx'
import { fetchContradictions, resolveContradiction } from '../../services/featuresService.js'
import './Features.css'

export function ContradictionDetectivePage() {
  const { selectedCaseId } = useNavigation()
  const [data, setData] = useState(null)
  const [mode, setMode] = useState('simulated')
  const [expandedId, setExpandedId] = useState('C-01')
  const [decisions, setDecisions] = useState({})
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    fetchContradictions({ caseId: selectedCaseId })
      .then((res) => {
        if (!active) return
        setData(res.data)
        setMode(res.mode)
      })
      .catch((err) => active && setError(err?.message || 'Unable to load contradictions.'))
      .finally(() => active && setLoading(false))
    return () => {
      active = false
    }
  }, [selectedCaseId])

  const handleDecision = async (id, decision) => {
    try {
      await resolveContradiction(id, decision)
      setDecisions((prev) => ({ ...prev, [id]: decision }))
    } catch (err) {
      setError(err?.message || 'Unable to save decision.')
    }
  }

  return (
    <FeatureWorkspaceLayout
      featureNumber={1}
      dataMode={mode}
      description="Cross-source contradiction detection and resolution review"
      actions={
        data && (
          <div className="fq-row">
            <Badge tone="teal">Quality Score: {data.qualityScore}/100</Badge>
            <Badge tone="danger">
              {data.items.filter((i) => (decisions[i.id] || i.status) === 'OPEN').length} Open
            </Badge>
            <Badge tone="success">
              {data.summary.resolvedCount +
                Object.values(decisions).filter((d) => d === 'ACCEPTED').length}{' '}
              Resolved
            </Badge>
          </div>
        )
      }
    >
      {error && <ErrorBanner message={error} />}
      {loading || !data ? (
        <LoadingState label="Scanning case sources for contradictions..." />
      ) : (
        <div className="fq-stack">
          <div className="fq-grid-4">
            <div className="fq-kpi-card">
              <span className="fq-kpi-value">{data.summary.documentsScanned}</span>
              <span className="fq-kpi-label">Documents Scanned</span>
            </div>
            <div className="fq-kpi-card">
              <span className="fq-kpi-value">{data.summary.entitiesMatched}</span>
              <span className="fq-kpi-label">Entities Cross-Checked</span>
            </div>
            <div className="fq-kpi-card">
              <span className="fq-kpi-value" style={{ color: '#f87171' }}>
                {data.items.length}
              </span>
              <span className="fq-kpi-label">Active Conflicts</span>
            </div>
            <div className="fq-kpi-card">
              <span className="fq-kpi-value" style={{ color: '#4ade80' }}>
                {data.summary.processingTime}
              </span>
              <span className="fq-kpi-label">Processing Time</span>
            </div>
          </div>

          <Card
            title="Conflict Intelligence Report"
            subtitle="Side-by-side conflicting excerpts with recommended investigative resolution"
          >
            <div className="fq-stack" style={{ gap: 12 }}>
              {data.items.map((item) => {
                const isOpen = expandedId === item.id
                const currentStatus = decisions[item.id] || item.status
                return (
                  <div key={item.id} className={`fq-conflict-card ${isOpen ? 'open' : ''}`}>
                    <button
                      type="button"
                      className="fq-conflict-head"
                      onClick={() => setExpandedId(isOpen ? '' : item.id)}
                    >
                      <div className="fq-row">
                        <AlertTriangle
                          size={16}
                          style={{
                            color:
                              item.severity === 'CRITICAL'
                                ? 'var(--status-danger)'
                                : item.severity === 'HIGH'
                                  ? 'var(--status-warning)'
                                  : 'var(--status-info)',
                          }}
                        />
                        <span className="mono fq-text-xs fq-muted">{item.id}</span>
                        <StatusPill status={item.severity} dot={false} />
                        <Badge>{item.category}</Badge>
                        <strong>{item.title}</strong>
                      </div>
                      <div className="fq-row">
                        <StatusPill status={currentStatus} />
                        {isOpen ? <ChevronUp size={16} /> : <ChevronDown size={16} />}
                      </div>
                    </button>

                    {isOpen && (
                      <div className="fq-conflict-body">
                        <p className="fq-text-sm fq-secondary">{item.description}</p>

                        <div className="fq-grid-2">
                          <div className="fq-source-box">
                            <div className="fq-source-label">{item.sourceA.label}</div>
                            <p className="fq-text-xs fq-secondary">{item.sourceA.excerpt}</p>
                          </div>
                          <div className="fq-source-box">
                            <div className="fq-source-label">{item.sourceB.label}</div>
                            <p className="fq-text-xs fq-secondary">{item.sourceB.excerpt}</p>
                          </div>
                        </div>

                        <div className="fq-row">
                          <span className="fq-text-xs fq-muted">Conflicting Parties:</span>
                          {item.parties.map((party) => (
                            <Badge key={party} tone="indigo">
                              {party}
                            </Badge>
                          ))}
                        </div>

                        <div className="fq-resolution-bar">
                          <div style={{ flex: 1, minWidth: 220 }}>
                            <div
                              className="fq-text-xs"
                              style={{ color: '#4ade80', fontWeight: 600, marginBottom: 4 }}
                            >
                              Proposed Resolution
                            </div>
                            <p className="fq-text-xs fq-secondary">{item.proposedResolution}</p>
                          </div>
                          <div className="fq-row">
                            <Button
                              variant="success"
                              size="sm"
                              onClick={() => handleDecision(item.id, 'ACCEPTED')}
                            >
                              <CheckCircle2 size={14} />
                              Accept Resolution
                            </Button>
                            <Button
                              variant="outline"
                              size="sm"
                              onClick={() => handleDecision(item.id, 'ESCALATED')}
                            >
                              Escalate
                            </Button>
                          </div>
                        </div>
                      </div>
                    )}
                  </div>
                )
              })}
            </div>
          </Card>
        </div>
      )}
    </FeatureWorkspaceLayout>
  )
}
