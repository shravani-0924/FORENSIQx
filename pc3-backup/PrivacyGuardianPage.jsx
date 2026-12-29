import { CheckCircle2, Shield } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Badge, Button, Card, ErrorBanner, LoadingState } from '../../components/ui/index.js'
import { useNavigation } from '../../hooks/useNavigation.js'
import { FeatureWorkspaceLayout } from '../../layouts/FeatureWorkspaceLayout.jsx'
import { applyPrivacyRedactions, fetchPrivacyScan } from '../../services/featuresService.js'
import './Features.css'

export function PrivacyGuardianPage() {
  const { selectedCaseId } = useNavigation()
  const [data, setData] = useState(null)
  const [mode, setMode] = useState('simulated')
  const [enabledMap, setEnabledMap] = useState({})
  const [previewRedacted, setPreviewRedacted] = useState(true)
  const [appliedNotice, setAppliedNotice] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    fetchPrivacyScan({ caseId: selectedCaseId })
      .then((res) => {
        if (!active) return
        setData(res.data)
        setMode(res.mode)
        const defaults = {}
        res.data.categories.forEach((c) => {
          defaults[c.key] = c.enabled
        })
        setEnabledMap(defaults)
      })
      .catch((err) => active && setError(err?.message || 'Unable to run privacy scan.'))
      .finally(() => active && setLoading(false))
    return () => {
      active = false
    }
  }, [selectedCaseId])

  const handleApply = async () => {
    const enabledCategories = Object.entries(enabledMap)
      .filter(([, on]) => on)
      .map(([key]) => key)
    try {
      await applyPrivacyRedactions({ caseId: selectedCaseId, enabledCategories })
      setAppliedNotice(
        `Applied ${enabledCategories.length} redaction rule group(s) (${mode === 'live' ? 'PC1 API' : 'local simulated preview'}).`,
      )
    } catch (err) {
      setError(err?.message || 'Unable to apply redactions.')
    }
  }

  return (
    <FeatureWorkspaceLayout
      featureNumber={7}
      dataMode={mode}
      description="Sensitive entity detection and reversible redaction controls"
      actions={
        data && (
          <div className="fq-row">
            {data.complianceBadges.map((lbl) => (
              <Badge key={lbl} tone="success">
                <Shield size={11} />
                {lbl}
              </Badge>
            ))}
          </div>
        )
      }
    >
      {error && <ErrorBanner message={error} />}
      {loading || !data ? (
        <LoadingState label="Scanning document for sensitive PII..." />
      ) : (
        <div className="fq-privacy-grid">
          <Card
            title="Document Preview"
            subtitle="Highlighted sensitive tokens update live with controls on the right"
          >
            <div className="fq-doc-text">
              {data.segments.map((seg, idx) => {
                if (!seg.category) {
                  return <span key={idx}>{seg.text}</span>
                }
                const cat = data.categories.find((c) => c.key === seg.category)
                const isRedacted = previewRedacted && Boolean(enabledMap[seg.category])
                return (
                  <span
                    key={idx}
                    className="fq-entity-token"
                    style={{
                      color: cat?.color || '#fbbf24',
                      backgroundColor: isRedacted ? 'rgba(15, 23, 42, 0.9)' : 'rgba(245, 158, 11, 0.14)',
                    }}
                    title={`${cat?.label || seg.category}: ${seg.token}`}
                  >
                    {isRedacted ? seg.token : seg.text}
                  </span>
                )
              })}
            </div>
          </Card>

          <Card
            title="Redaction Controls"
            subtitle="Toggle entity categories to mask"
            footer={
              <Button variant="indigo" fullWidth onClick={handleApply}>
                Apply Redactions
              </Button>
            }
          >
            <div className="fq-stack" style={{ gap: 12 }}>
              {data.categories.map((cat) => (
                <label key={cat.key} className="fq-row-between" style={{ cursor: 'pointer' }}>
                  <div className="fq-row" style={{ gap: 10 }}>
                    <span className="fq-toggle">
                      <input
                        type="checkbox"
                        checked={Boolean(enabledMap[cat.key])}
                        onChange={() => {
                          setAppliedNotice('')
                          setEnabledMap((prev) => ({ ...prev, [cat.key]: !prev[cat.key] }))
                        }}
                      />
                      <span className="fq-toggle-slider" />
                    </span>
                    <div>
                      <div style={{ fontSize: 'var(--text-sm)', fontWeight: 500 }}>{cat.label}</div>
                      <div className="fq-text-xs fq-muted">{cat.count} detections</div>
                    </div>
                  </div>
                  <CheckCircle2
                    size={15}
                    style={{ color: enabledMap[cat.key] ? 'var(--status-success)' : 'var(--text-muted)' }}
                  />
                </label>
              ))}

              <div className="fq-divider" />

              <label className="fq-row-between" style={{ cursor: 'pointer' }}>
                <span style={{ fontSize: 'var(--text-xs)', fontWeight: 600 }}>Redaction Preview</span>
                <span className="fq-toggle">
                  <input
                    type="checkbox"
                    checked={previewRedacted}
                    onChange={(e) => setPreviewRedacted(e.target.checked)}
                  />
                  <span className="fq-toggle-slider" />
                </span>
              </label>

              {appliedNotice && <Badge tone="success">{appliedNotice}</Badge>}
            </div>
          </Card>
        </div>
      )}
    </FeatureWorkspaceLayout>
  )
}
