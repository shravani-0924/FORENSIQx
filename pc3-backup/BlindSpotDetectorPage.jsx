import { useEffect, useState } from 'react'
import {
  Card,
  DataTable,
  ErrorBanner,
  LoadingState,
  StatusPill,
} from '../../components/ui/index.js'
import { useNavigation } from '../../hooks/useNavigation.js'
import { FeatureWorkspaceLayout } from '../../layouts/FeatureWorkspaceLayout.jsx'
import { fetchBlindSpotAnalysis } from '../../services/featuresService.js'
import './Features.css'

function MiniBarChart({ bars, color = '#f59e0b' }) {
  const maxVal = Math.max(100, ...bars.map((b) => b.value))
  return (
    <div style={{ display: 'flex', alignItems: 'flex-end', justifyContent: 'space-around', height: 150, gap: 12, paddingTop: 12 }}>
      {bars.map((bar) => (
        <div
          key={bar.label}
          style={{
            flex: 1,
            display: 'flex',
            flexDirection: 'column',
            alignItems: 'center',
            gap: 6,
            height: '100%',
            justifyContent: 'flex-end',
          }}
        >
          <span className="fq-text-xs fq-secondary mono">
            {bar.delta || `${bar.value}%`}
          </span>
          <div
            style={{
              width: '100%',
              maxWidth: 48,
              height: `${Math.round((bar.value / maxVal) * 100)}%`,
              background: `linear-gradient(to top, ${color}, rgba(245, 158, 11, 0.55))`,
              borderRadius: '6px 6px 2px 2px',
            }}
          />
          <span className="fq-text-xs fq-muted">{bar.label}</span>
        </div>
      ))}
    </div>
  )
}

function RiskGauge({ value }) {
  const radius = 56
  const circ = 2 * Math.PI * radius
  const len = (Math.min(100, value) / 100) * circ
  return (
    <div style={{ display: 'flex', justifyContent: 'center', padding: '10px 0' }}>
      <svg width="150" height="150" viewBox="0 0 150 150" aria-label={`Risk classification ${value}%`}>
        <circle cx="75" cy="75" r={radius} fill="none" stroke="rgba(148,163,184,0.14)" strokeWidth="14" />
        <circle
          cx="75"
          cy="75"
          r={radius}
          fill="none"
          stroke="#f59e0b"
          strokeWidth="14"
          strokeLinecap="round"
          strokeDasharray={`${len} ${circ - len}`}
          transform="rotate(-90 75 75)"
        />
        <text x="75" y="72" textAnchor="middle" fill="#eef2f8" fontSize="22" fontWeight="700">
          {value}%
        </text>
        <text x="75" y="92" textAnchor="middle" fill="#a7b4c9" fontSize="11">
          Blind Spot Risk
        </text>
      </svg>
    </div>
  )
}

export function BlindSpotDetectorPage() {
  const { selectedCaseId } = useNavigation()
  const [data, setData] = useState(null)
  const [mode, setMode] = useState('simulated')
  const [scenario, setScenario] = useState('All Active Reviews')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    fetchBlindSpotAnalysis({ caseId: selectedCaseId })
      .then((res) => {
        if (!active) return
        setData(res.data)
        setMode(res.mode)
        setScenario(res.data.scenarios[0])
      })
      .catch((err) => active && setError(err?.message || 'Unable to load blind spot metrics.'))
      .finally(() => active && setLoading(false))
    return () => {
      active = false
    }
  }, [selectedCaseId])

  const columns = [
    { key: 'metric', label: 'Metric', render: (r) => <strong style={{ color: 'var(--text-primary)' }}>{r.metric}</strong> },
    { key: 'status', label: 'Result', render: (r) => <StatusPill status={r.status} dot={false} /> },
    { key: 'sample', label: 'Checked' },
    { key: 'flagged', label: 'Flagged' },
    { key: 'score', label: 'Score' },
    { key: 'variance', label: 'Variance' },
  ]

  return (
    <FeatureWorkspaceLayout
      featureNumber={8}
      dataMode={mode}
      description="Bias, fairness, and investigative oversight diagnostics"
      actions={
        data && (
          <select
            className="fq-select"
            style={{ width: 210 }}
            value={scenario}
            onChange={(e) => setScenario(e.target.value)}
            aria-label="Select analysis scenario"
          >
            {data.scenarios.map((s) => (
              <option key={s} value={s}>
                {s}
              </option>
            ))}
          </select>
        )
      }
    >
      {error && <ErrorBanner message={error} />}
      {loading || !data ? (
        <LoadingState label="Running investigator blind spot checks..." />
      ) : (
        <div className="fq-stack">
          <div className="fq-grid-2" style={{ gridTemplateColumns: 'minmax(0, 1.5fr) minmax(260px, 0.9fr)' }}>
            <Card title="Test Results" subtitle={`Scenario: ${scenario}`} flush>
              <DataTable columns={columns} rows={data.resultsTable} rowKey="metric" />
            </Card>
            <Card title="Source Parity" subtitle="Coverage balance across review groups">
              <MiniBarChart bars={data.parityBars} color="#f59e0b" />
            </Card>
          </div>

          <div className="fq-grid-3">
            <Card title="Bias Metrics" subtitle="Weighted indicator distribution">
              <MiniBarChart bars={data.biasBars} color="#d97706" />
            </Card>
            <Card title="Stage Consistency" subtitle="Review parity across pipeline stages">
              <MiniBarChart bars={data.equalizedBars} color="#f59e0b" />
            </Card>
            <Card title="Risk Classification" subtitle="Composite blind spot exposure">
              <RiskGauge value={data.riskScore} />
            </Card>
          </div>
        </div>
      )}
    </FeatureWorkspaceLayout>
  )
}
