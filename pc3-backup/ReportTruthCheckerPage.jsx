import { CheckCheck, FileText, Send } from 'lucide-react'
import { useEffect, useState } from 'react'
import {
  Badge,
  Button,
  Card,
  ErrorBanner,
  LoadingState,
  Modal,
  StatusPill,
} from '../../components/ui/index.js'
import { useNavigation } from '../../hooks/useNavigation.js'
import { FeatureWorkspaceLayout } from '../../layouts/FeatureWorkspaceLayout.jsx'
import { fetchTruthCheckerResult, runTruthCheckQuery } from '../../services/featuresService.js'
import './Features.css'

export function ReportTruthCheckerPage() {
  const { selectedCaseId } = useNavigation()
  const [data, setData] = useState(null)
  const [mode, setMode] = useState('simulated')
  const [claimInput, setClaimInput] = useState('')
  const [activeSource, setActiveSource] = useState(null)
  const [checking, setChecking] = useState(false)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    fetchTruthCheckerResult({ caseId: selectedCaseId })
      .then((res) => {
        if (!active) return
        setData(res.data)
        setClaimInput(res.data.query)
        setMode(res.mode)
      })
      .catch((err) => active && setError(err?.message || 'Unable to load verification results.'))
      .finally(() => active && setLoading(false))
    return () => {
      active = false
    }
  }, [selectedCaseId])

  const handleVerifyClaim = async (event) => {
    event.preventDefault()
    if (!claimInput.trim()) return
    setChecking(true)
    setError('')
    try {
      const res = await runTruthCheckQuery({ caseId: selectedCaseId, query: claimInput.trim() })
      setData(res.data)
      setMode(res.mode)
    } catch (err) {
      setError(err?.message || 'Claim verification failed.')
    } finally {
      setChecking(false)
    }
  }

  return (
    <FeatureWorkspaceLayout
      featureNumber={6}
      dataMode={mode}
      description="Source-grounded claim verification with inline citation confidence"
    >
      {error && <ErrorBanner message={error} />}
      {loading || !data ? (
        <LoadingState label="Retrieving source-grounded citations..." />
      ) : (
        <div className="fq-stack">
          <Card title="Claim to Verify" subtitle="Enter a statement from a draft forensic report">
            <form className="fq-row" onSubmit={handleVerifyClaim}>
              <input
                type="text"
                className="fq-input"
                style={{ flex: 1 }}
                value={claimInput}
                onChange={(e) => setClaimInput(e.target.value)}
                placeholder="Enter a factual claim to verify against indexed evidence..."
              />
              <Button type="submit" variant="indigo" disabled={checking}>
                <Send size={14} />
                {checking ? 'Verifying...' : 'Verify Claim'}
              </Button>
            </form>
          </Card>

          <Card
            title="Verification Assessment"
            subtitle="AI-generated — verify against primary evidence before citing in court"
            action={
              <Badge tone="warning">Avg. Confidence {data.averageConfidence}%</Badge>
            }
          >
            <div className="fq-stack" style={{ gap: 14 }}>
              <div className="fq-source-box">
                <div className="fq-row" style={{ gap: 6, marginBottom: 6, color: '#7ee0e0' }}>
                  <CheckCheck size={16} />
                  <strong className="fq-text-xs">Grounded Response</strong>
                </div>
                <p className="fq-text-sm" style={{ color: 'var(--text-primary)', lineHeight: 1.7 }}>
                  {data.answer}
                </p>
              </div>

              <div className="fq-divider" />

              <div className="fq-stack" style={{ gap: 10 }}>
                <div className="fq-label">Cited Sources ({data.sources.length})</div>
                {data.sources.map((src) => (
                  <div key={src.id} className="fq-source-box">
                    <div className="fq-row-between" style={{ marginBottom: 6 }}>
                      <div className="fq-row" style={{ gap: 8 }}>
                        <FileText size={14} className="fq-muted" />
                        <strong className="fq-text-sm">{src.document}</strong>
                        <StatusPill status={src.status} dot={false} />
                      </div>
                      <Badge
                        tone={
                          src.confidence >= 75
                            ? 'success'
                            : src.confidence >= 55
                              ? 'warning'
                              : 'danger'
                        }
                      >
                        {src.confidence}% match
                      </Badge>
                    </div>
                    <p className="fq-text-xs fq-secondary" style={{ marginBottom: 8 }}>
                      &ldquo;{src.excerpt}&rdquo;
                    </p>
                    <Button variant="outline" size="sm" onClick={() => setActiveSource(src)}>
                      View Document Excerpt
                    </Button>
                  </div>
                ))}
              </div>
            </div>
          </Card>
        </div>
      )}

      <Modal
        isOpen={Boolean(activeSource)}
        title={activeSource?.document || ''}
        subtitle={activeSource ? `Citation ${activeSource.id} · ${activeSource.confidence}% match` : ''}
        onClose={() => setActiveSource(null)}
        footer={
          <Button variant="secondary" onClick={() => setActiveSource(null)}>
            Close
          </Button>
        }
      >
        {activeSource && <p className="fq-text-sm fq-secondary">{activeSource.excerpt}</p>}
      </Modal>
    </FeatureWorkspaceLayout>
  )
}
