import { AlertTriangle, FileText, ShieldCheck } from 'lucide-react'
import { useEffect, useState } from 'react'
import {
  Badge,
  Card,
  ErrorBanner,
  LoadingState,
  ProgressBar,
} from '../../components/ui/index.js'
import { useNavigation } from '../../hooks/useNavigation.js'
import { FeatureWorkspaceLayout } from '../../layouts/FeatureWorkspaceLayout.jsx'
import { fetchAlternativeExplanations } from '../../services/featuresService.js'
import './Features.css'

const TONE_ICONS = {
  danger: AlertTriangle,
  warning: FileText,
  success: ShieldCheck,
}

export function AlternativeExplanationPage() {
  const { selectedCaseId } = useNavigation()
  const [data, setData] = useState(null)
  const [mode, setMode] = useState('simulated')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    fetchAlternativeExplanations({ caseId: selectedCaseId })
      .then((res) => {
        if (!active) return
        setData(res.data)
        setMode(res.mode)
      })
      .catch((err) => active && setError(err?.message || 'Unable to generate explanations.'))
      .finally(() => active && setLoading(false))
    return () => {
      active = false
    }
  }, [selectedCaseId])

  return (
    <FeatureWorkspaceLayout
      featureNumber={3}
      dataMode={mode}
      description="Side-by-side competing forensic hypotheses under the same evidence scenario"
    >
      {error && <ErrorBanner message={error} />}
      {loading || !data ? (
        <LoadingState label="Generating competing hypotheses..." />
      ) : (
        <div className="fq-stack">
          <Card title="Evaluated Scenario" subtitle="Active case evidence context">
            <p className="fq-text-sm" style={{ color: 'var(--text-primary)' }}>
              {data.scenario}
            </p>
          </Card>

          {/* 3 Side-by-Side Comparison Cards (matches Hermes reference screenshot) */}
          <div className="fq-grid-3">
            {data.hypotheses.map((h) => {
              const Icon = TONE_ICONS[h.tone] || FileText
              return (
                <div key={h.id} className={`fq-hypothesis-card tone-${h.tone}`}>
                  <div className={`fq-hypothesis-icon fq-tone-${h.tone}`}>
                    <Icon size={22} />
                  </div>
                  <h3 style={{ fontSize: '1.05rem', fontWeight: 600 }}>{h.title}</h3>
                  <Badge tone={h.tone}>{h.statusLabel}</Badge>
                  <div className="fq-score-big">
                    {h.score}
                    <span className="fq-text-sm fq-muted">/100</span>
                  </div>
                  <ProgressBar value={h.score} tone={h.tone} label={`${h.title} confidence`} />
                  <p className="fq-text-xs fq-secondary">{h.summary}</p>
                </div>
              )
            })}
          </div>

          <Card title="Decision Breakdown" subtitle="Evidence alignment summary across hypotheses">
            <div className="fq-grid-3">
              {data.hypotheses.map((h) => (
                <div key={h.id} className="fq-source-box">
                  <div style={{ fontWeight: 600, fontSize: 'var(--text-sm)', marginBottom: 6 }}>
                    {h.title}
                  </div>
                  <p className="fq-text-xs fq-secondary" style={{ marginBottom: 8 }}>
                    {h.breakdown}
                  </p>
                  <div className="fq-row" style={{ gap: 6 }}>
                    {h.supportingEvidence.map((ev) => (
                      <Badge key={ev}>{ev}</Badge>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          </Card>
        </div>
      )}
    </FeatureWorkspaceLayout>
  )
}
