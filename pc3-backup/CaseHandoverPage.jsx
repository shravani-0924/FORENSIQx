import { CheckCircle2, Mail, Share2, User } from 'lucide-react'
import { useEffect, useState } from 'react'
import {
  Badge,
  Button,
  Card,
  ErrorBanner,
  LoadingState,
  Modal,
  ProgressBar,
  StatusPill,
} from '../../components/ui/index.js'
import { useNavigation } from '../../hooks/useNavigation.js'
import { FeatureWorkspaceLayout } from '../../layouts/FeatureWorkspaceLayout.jsx'
import { executeCaseHandover, fetchHandoverPackage } from '../../services/featuresService.js'
import './Features.css'

export function CaseHandoverPage() {
  const { selectedCaseId } = useNavigation()
  const [data, setData] = useState(null)
  const [mode, setMode] = useState('simulated')
  const [recipient, setRecipient] = useState('')
  const [handoverResult, setHandoverResult] = useState(null)
  const [executing, setExecuting] = useState(false)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    fetchHandoverPackage({ caseId: selectedCaseId })
      .then((res) => {
        if (!active) return
        setData(res.data)
        setMode(res.mode)
        setRecipient(res.data.stakeholders[0]?.name || '')
      })
      .catch((err) => active && setError(err?.message || 'Unable to load handover data.'))
      .finally(() => active && setLoading(false))
    return () => {
      active = false
    }
  }, [selectedCaseId])

  const handleExecuteHandover = async () => {
    setExecuting(true)
    setError('')
    try {
      const res = await executeCaseHandover({ caseId: selectedCaseId, recipient })
      setHandoverResult(res.data)
    } catch (err) {
      setError(err?.message || 'Handover execution failed.')
    } finally {
      setExecuting(false)
    }
  }

  return (
    <FeatureWorkspaceLayout
      featureNumber={9}
      dataMode={mode}
      description="One-click case transfer bundle, stakeholder roster, and readiness overview"
      actions={
        <Button
          variant="primary"
          size="sm"
          disabled={executing || !data}
          onClick={handleExecuteHandover}
        >
          <Share2 size={14} />
          {executing ? 'Preparing Bundle...' : 'One-Click Case Handover'}
        </Button>
      }
    >
      {error && <ErrorBanner message={error} />}
      {loading || !data ? (
        <LoadingState label="Assembling case handover bundle..." />
      ) : (
        <div className="fq-handover-grid">
          {/* Left: Summary & Stakeholders (matches CaseDesk reference screenshot) */}
          <div className="fq-stack">
            <Card title="Case Summary" subtitle={selectedCaseId}>
              <p className="fq-text-xs fq-secondary">{data.summary}</p>
            </Card>
            <Card title="Stakeholders" subtitle="Authorized handover recipients">
              <div className="fq-stack" style={{ gap: 10 }}>
                {data.stakeholders.map((person) => (
                  <div key={person.channel} className="fq-row-between">
                    <div className="fq-row" style={{ gap: 8 }}>
                      <span className="fq-ev-thumb" style={{ width: 28, height: 28 }}>
                        <User size={13} />
                      </span>
                      <div>
                        <div style={{ fontSize: 'var(--text-xs)', fontWeight: 600 }}>
                          {person.name}
                        </div>
                        <div className="fq-text-xs fq-muted">{person.role}</div>
                      </div>
                    </div>
                    <Mail size={13} className="fq-muted" />
                  </div>
                ))}
              </div>
            </Card>
          </div>

          {/* Center: Pipeline Handover Items */}
          <Card title="Handover Pipeline" subtitle="Pending transfer checks across stages">
            <div className="fq-stack" style={{ gap: 10 }}>
              {data.pipeline.map((item) => (
                <div key={item.stage} className="fq-source-box">
                  <div className="fq-row-between" style={{ marginBottom: 6 }}>
                    <StatusPill status={item.stage} />
                    <Badge tone="teal">{item.tag}</Badge>
                  </div>
                  <div style={{ fontWeight: 600, fontSize: 'var(--text-sm)' }}>{item.title}</div>
                  <div className="fq-text-xs fq-muted">Owner: {item.owner}</div>
                </div>
              ))}
            </div>
          </Card>

          {/* Right: Readiness & Recipient Selector */}
          <div className="fq-stack">
            <Card title="Completion Status" subtitle="Case handover readiness">
              <div className="fq-stack" style={{ gap: 10 }}>
                <div className="fq-score-big" style={{ color: 'var(--accent-teal-hover)' }}>
                  {data.completionPercent}%
                </div>
                <ProgressBar value={data.completionPercent} tone="teal" />
                <div className="fq-stack" style={{ gap: 6, marginTop: 4 }}>
                  {data.checklist.map((entry) => (
                    <div key={entry} className="fq-row fq-text-xs fq-secondary" style={{ gap: 7, flexWrap: 'nowrap' }}>
                      <CheckCircle2 size={13} style={{ color: 'var(--status-success)', flexShrink: 0 }} />
                      <span>{entry}</span>
                    </div>
                  ))}
                </div>
              </div>
            </Card>

            <Card title="Recipient Selection">
              <div className="fq-field">
                <label className="fq-label" htmlFor="handover-recipient">
                  Transfer To
                </label>
                <select
                  id="handover-recipient"
                  className="fq-select"
                  value={recipient}
                  onChange={(e) => setRecipient(e.target.value)}
                >
                  {data.stakeholders.map((p) => (
                    <option key={p.name} value={p.name}>
                      {p.name} ({p.role})
                    </option>
                  ))}
                </select>
              </div>
            </Card>
          </div>
        </div>
      )}

      <Modal
        isOpen={Boolean(handoverResult)}
        title="Handover Package Ready"
        subtitle={`Package ID: ${handoverResult?.packageId || ''}`}
        onClose={() => setHandoverResult(null)}
        footer={
          <Button variant="primary" onClick={() => setHandoverResult(null)}>
            Done
          </Button>
        }
      >
        {handoverResult && (
          <div className="fq-stack">
            <Badge tone="success">
              {mode === 'live' ? 'Confirmed by PC1 API' : 'Simulated Handover Bundle Generated'}
            </Badge>
            <div className="fq-ev-hash-box">
              {JSON.stringify(handoverResult, null, 2)}
            </div>
          </div>
        )}
      </Modal>
    </FeatureWorkspaceLayout>
  )
}
