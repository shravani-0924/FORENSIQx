import { AlertCircle, CheckCircle2, ChevronLeft, ChevronRight, Save } from 'lucide-react'
import { useEffect, useState } from 'react'
import {
  Badge,
  Button,
  Card,
  ErrorBanner,
  LoadingState,
  ProgressBar,
  StatusPill,
} from '../../components/ui/index.js'
import { useNavigation } from '../../hooks/useNavigation.js'
import { FeatureWorkspaceLayout } from '../../layouts/FeatureWorkspaceLayout.jsx'
import { fetchMissingEvidence } from '../../services/featuresService.js'
import './Features.css'

export function MissingEvidencePage() {
  const { selectedCaseId } = useNavigation()
  const [data, setData] = useState(null)
  const [mode, setMode] = useState('simulated')
  const [activeIndex, setActiveIndex] = useState(1)
  const [selectedArtifacts, setSelectedArtifacts] = useState({})
  const [savedNotice, setSavedNotice] = useState(false)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    fetchMissingEvidence({ caseId: selectedCaseId })
      .then((res) => {
        if (!active) return
        setData(res.data)
        setMode(res.mode)
      })
      .catch((err) => active && setError(err?.message || 'Unable to load missing evidence report.'))
      .finally(() => active && setLoading(false))
    return () => {
      active = false
    }
  }, [selectedCaseId])

  const activeSection = data?.sections?.[activeIndex]
  const completeCount = data
    ? data.sections.filter((s) => s.status === 'COMPLETE').length
    : 0
  const readinessPct = data
    ? Math.round((data.filledEvidenceSlots / data.totalEvidenceSlots) * 100)
    : 0

  return (
    <FeatureWorkspaceLayout
      featureNumber={2}
      dataMode={mode}
      description="Structure-only readiness checklist identifying missing forensic artifacts"
    >
      {error && <ErrorBanner message={error} />}
      {loading || !data ? (
        <LoadingState label="Auditing case evidence completeness..." />
      ) : (
        <div className="fq-missing-grid">
          {/* Left Required Sections Stepper */}
          <Card title="Required Sections" subtitle="6 forensic report gates">
            <div className="fq-stack" style={{ gap: 8 }}>
              {data.sections.map((section, idx) => (
                <button
                  key={section.id}
                  type="button"
                  className={`fq-step-btn ${idx === activeIndex ? 'active' : ''}`}
                  onClick={() => {
                    setActiveIndex(idx)
                    setSavedNotice(false)
                  }}
                >
                  <div>
                    <div className="fq-step-code">{section.code}</div>
                    <div style={{ fontSize: 'var(--text-xs)', fontWeight: 600 }}>
                      {section.title}
                    </div>
                  </div>
                  <StatusPill status={section.status} dot={false} />
                </button>
              ))}
            </div>
          </Card>

          {/* Center Section Review Form */}
          {activeSection && (
            <Card
              title={`${activeSection.code}. ${activeSection.title}`}
              subtitle={`${activeSection.filled}/${activeSection.required} required evidence slots filled`}
              action={<StatusPill status={activeSection.status} />}
              footer={
                <>
                  <Button
                    variant="secondary"
                    size="sm"
                    onClick={() => setSavedNotice(true)}
                  >
                    <Save size={14} />
                    Save Draft
                  </Button>
                  <div className="fq-row">
                    <Button
                      variant="outline"
                      size="sm"
                      disabled={activeIndex === 0}
                      onClick={() => setActiveIndex((i) => Math.max(0, i - 1))}
                    >
                      <ChevronLeft size={14} />
                      Previous
                    </Button>
                    <Button
                      variant="primary"
                      size="sm"
                      disabled={activeIndex === data.sections.length - 1}
                      onClick={() =>
                        setActiveIndex((i) => Math.min(data.sections.length - 1, i + 1))
                      }
                    >
                      Next
                      <ChevronRight size={14} />
                    </Button>
                  </div>
                </>
              }
            >
              <div className="fq-stack">
                <p className="fq-text-sm fq-secondary">{activeSection.prompt}</p>

                {activeSection.missingItems.length > 0 ? (
                  <div className="fq-source-box" style={{ borderColor: 'var(--status-warning-border)' }}>
                    <div className="fq-row" style={{ marginBottom: 6, color: '#fbbf24' }}>
                      <AlertCircle size={15} />
                      <strong className="fq-text-xs">Missing Evidence Detected</strong>
                    </div>
                    <ul style={{ margin: 0, paddingLeft: 18 }} className="fq-text-xs fq-secondary">
                      {activeSection.missingItems.map((item) => (
                        <li key={item} style={{ marginBottom: 4 }}>
                          {item}
                        </li>
                      ))}
                    </ul>
                  </div>
                ) : (
                  <div className="fq-resolution-bar">
                    <span className="fq-row" style={{ color: '#4ade80', fontSize: 'var(--text-xs)' }}>
                      <CheckCircle2 size={15} />
                      All required evidence references for this section are present.
                    </span>
                  </div>
                )}

                <div className="fq-field">
                  <label className="fq-label" htmlFor="missing-ev-select">
                    Map Evidence Artifact
                  </label>
                  <select
                    id="missing-ev-select"
                    className="fq-select"
                    value={selectedArtifacts[activeSection.id] || ''}
                    onChange={(e) =>
                      setSelectedArtifacts((prev) => ({
                        ...prev,
                        [activeSection.id]: e.target.value,
                      }))
                    }
                  >
                    <option value="">Select artifact reference...</option>
                    {activeSection.options.map((opt) => (
                      <option key={opt} value={opt}>
                        {opt}
                      </option>
                    ))}
                  </select>
                </div>

                {savedNotice && (
                  <Badge tone="success">Draft mapping saved locally (simulated).</Badge>
                )}
              </div>
            </Card>
          )}

          {/* Right Report Readiness Panel */}
          <Card title="Report Readiness" subtitle="Structure completeness only">
            <div className="fq-stack">
              <div>
                <div className="fq-row-between fq-text-xs" style={{ marginBottom: 6 }}>
                  <span className="fq-secondary">Sections Complete</span>
                  <strong className="mono">
                    {completeCount}/{data.sections.length}
                  </strong>
                </div>
                <ProgressBar value={readinessPct} tone={readinessPct >= 80 ? 'success' : 'warning'} />
                <div className="fq-text-xs fq-muted" style={{ marginTop: 6 }}>
                  {data.filledEvidenceSlots}/{data.totalEvidenceSlots} evidence slots filled ({readinessPct}%)
                </div>
              </div>

              <div className="fq-divider" />

              <div className="fq-stack" style={{ gap: 8 }}>
                {data.sections.map((section) => (
                  <div key={section.id} className="fq-row-between fq-text-xs">
                    <span className="fq-secondary">{section.title}</span>
                    <StatusPill status={section.status} dot={false} />
                  </div>
                ))}
              </div>
            </div>
          </Card>
        </div>
      )}
    </FeatureWorkspaceLayout>
  )
}
