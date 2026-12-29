import { ArrowRight, RefreshCw } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import {
  Badge,
  Button,
  Card,
  DataTable,
  ErrorBanner,
  LoadingState,
  ModeBanner,
  StatusPill,
} from '../../components/ui/index.js'
import { ROUTES } from '../../config/navigation.js'
import { useAuth } from '../../hooks/useAuth.js'
import { useNavigation } from '../../hooks/useNavigation.js'
import { fetchDashboardSummary } from '../../services/casesService.js'
import './DashboardPage.css'

function CaseLoadDonut({ segments }) {
  const total = segments.reduce((sum, s) => sum + s.value, 0) || 1
  const radius = 64
  const circumference = 2 * Math.PI * radius
  const slices = segments.reduce((acc, seg) => {
    const startOffset = acc.length ? acc[acc.length - 1].endOffset : 0
    const len = (seg.value / total) * circumference
    acc.push({ ...seg, len, startOffset, endOffset: startOffset + len })
    return acc
  }, [])

  return (
    <div className="fq-donut-layout">
      <svg width="168" height="168" viewBox="0 0 168 168" aria-label="Case load distribution chart">
        <circle
          cx="84"
          cy="84"
          r={radius}
          fill="none"
          stroke="rgba(148,163,184,0.12)"
          strokeWidth="18"
        />
        {slices.map((seg) => (
          <circle
            key={seg.label}
            cx="84"
            cy="84"
            r={radius}
            fill="none"
            stroke={seg.color}
            strokeWidth="18"
            strokeDasharray={`${seg.len} ${circumference - seg.len}`}
            strokeDashoffset={-seg.startOffset}
            transform="rotate(-90 84 84)"
          />
        ))}
        <text
          x="84"
          y="80"
          textAnchor="middle"
          fill="#eef2f8"
          fontSize="24"
          fontWeight="700"
        >
          {total}
        </text>
        <text
          x="84"
          y="99"
          textAnchor="middle"
          fill="#72819b"
          fontSize="11"
        >
          Total Load
        </text>
      </svg>

      <div className="fq-donut-legend">
        {segments.map((seg) => (
          <div key={seg.label} className="fq-legend-item">
            <span className="fq-legend-dot" style={{ backgroundColor: seg.color }} />
            <span>{seg.label}</span>
            <strong style={{ color: 'var(--text-primary)', marginLeft: 4 }}>
              {Math.round((seg.value / total) * 100)}%
            </strong>
          </div>
        ))}
      </div>
    </div>
  )
}

function TrendLineChart({ trend }) {
  const width = 560
  const height = 186
  const padX = 32
  const padY = 18
  const maxVal = Math.max(
    1,
    ...trend.series.flatMap((s) => s.values),
  )

  const xAt = (idx) =>
    padX + (idx / Math.max(1, trend.labels.length - 1)) * (width - padX * 2)
  const yAt = (val) => height - padY - (val / maxVal) * (height - padY * 2)

  return (
    <div>
      <svg
        viewBox={`0 0 ${width} ${height}`}
        style={{ width: '100%', height: 'auto', display: 'block' }}
        aria-label="Cases and evidence trend over last 12 months"
      >
        {[0, 0.25, 0.5, 0.75, 1].map((tick) => {
          const y = height - padY - tick * (height - padY * 2)
          return (
            <g key={tick}>
              <line
                x1={padX}
                x2={width - padX}
                y1={y}
                y2={y}
                stroke="rgba(148,163,184,0.1)"
                strokeDasharray="3 4"
              />
              <text x={padX - 8} y={y + 4} textAnchor="end" fill="#72819b" fontSize="10">
                {Math.round(tick * maxVal)}
              </text>
            </g>
          )
        })}

        {trend.labels.map((lbl, idx) => (
          <text
            key={lbl}
            x={xAt(idx)}
            y={height - 2}
            textAnchor="middle"
            fill="#72819b"
            fontSize="10"
          >
            {lbl}
          </text>
        ))}

        {trend.series.map((s) => {
          const points = s.values.map((v, idx) => `${xAt(idx)},${yAt(v)}`).join(' ')
          return (
            <g key={s.name}>
              <polyline
                fill="none"
                stroke={s.color}
                strokeWidth="2.2"
                strokeLinecap="round"
                strokeLinejoin="round"
                points={points}
              />
              {s.values.map((v, idx) => (
                <circle key={idx} cx={xAt(idx)} cy={yAt(v)} r="2.8" fill={s.color} />
              ))}
            </g>
          )
        })}
      </svg>

      <div className="fq-line-chart-legend">
        {trend.series.map((s) => (
          <div key={s.name} className="fq-legend-item">
            <span className="fq-legend-dot" style={{ backgroundColor: s.color }} />
            <span>{s.name}</span>
          </div>
        ))}
      </div>
    </div>
  )
}

export function DashboardPage({ cases = [] }) {
  const { user } = useAuth()
  const { navigate } = useNavigation()
  const [summary, setSummary] = useState(null)
  const [dataMode, setDataMode] = useState('simulated')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  const loadDashboard = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const response = await fetchDashboardSummary()
      setSummary(response.data)
      setDataMode(response.mode)
    } catch (err) {
      setError(err?.message || 'Unable to load dashboard summary.')
    } finally {
      setLoading(false)
    }
  }, [])

  const [todayLabel] = useState(() =>
    new Date().toLocaleDateString('en-US', {
      weekday: 'long',
      month: 'long',
      day: 'numeric',
      year: 'numeric',
    }),
  )

  useEffect(() => {
    let active = true
    fetchDashboardSummary()
      .then((response) => {
        if (!active) return
        setSummary(response.data)
        setDataMode(response.mode)
      })
      .catch((err) => {
        if (active) setError(err?.message || 'Unable to load dashboard summary.')
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [])

  const caseColumns = [
    { key: 'relation', label: 'Relation' },
    {
      key: 'id',
      label: 'Case Number',
      render: (row) => <span className="mono" style={{ color: '#7dd3fc' }}>{row.id}</span>,
    },
    { key: 'openedDate', label: 'Case Open Date' },
    {
      key: 'status',
      label: 'Status',
      render: (row) => <StatusPill status={row.status} />,
    },
    { key: 'type', label: 'Type' },
    { key: 'client', label: 'Client Name' },
  ]

  return (
    <div className="fq-stack">
      <div className="fq-dash-greeting">
        <div className="fq-dash-date">{todayLabel}</div>
        <h2 className="fq-dash-title">
          Good day, {user?.displayName || 'Investigator'}. Here&apos;s what&apos;s happening with your cases today.
        </h2>
      </div>

      <ModeBanner mode={dataMode} />

      {error && <ErrorBanner message={error} onRetry={loadDashboard} />}

      {loading && !summary ? (
        <LoadingState label="Loading dashboard overview..." />
      ) : (
        summary && (
          <>
            <div className="fq-dash-top-grid">
              <Card
                title="Case Load Assignments"
                subtitle="Distribution across active investigation stages"
                action={
                  <Button variant="ghost" size="sm" onClick={loadDashboard} aria-label="Refresh">
                    <RefreshCw size={14} />
                  </Button>
                }
              >
                <CaseLoadDonut segments={summary.caseLoad} />
              </Card>

              <Card
                title="Cases & Evidence (last 12 months)"
                subtitle="Monthly intake and report activity"
                action={
                  <Button variant="ghost" size="sm" onClick={loadDashboard} aria-label="Refresh">
                    <RefreshCw size={14} />
                  </Button>
                }
              >
                <TrendLineChart trend={summary.monthlyTrend} />
              </Card>
            </div>

            <Card
              title="My Cases"
              subtitle="Click any case row to inspect metadata and linked evidence"
              flush
              action={
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => navigate(ROUTES.CASES)}
                >
                  View All Cases
                  <ArrowRight size={13} />
                </Button>
              }
            >
              <DataTable
                columns={caseColumns}
                rows={cases.slice(0, 5)}
                onRowClick={(row) => navigate(ROUTES.CASES, { caseId: row.id })}
              />
            </Card>

            <div className="fq-grid-2">
              <Card title="Upcoming Tasks" subtitle="Priority actions linked to active investigations">
                {summary.upcomingTasks.map((task) => (
                  <div key={task.id} className="fq-task-row">
                    <div>
                      <div className="fq-task-title">{task.title}</div>
                      <div className="fq-text-xs fq-muted">{task.dueLabel}</div>
                    </div>
                    <div className="fq-task-meta">
                      <Badge tone={task.badgeColor}>
                        <span className="mono">{task.caseId}</span>
                      </Badge>
                    </div>
                  </div>
                ))}
              </Card>

              <Card title="New Inquiries" subtitle="Recent intake and review requests">
                {summary.newInquiries.map((inq) => (
                  <div key={inq.id} className="fq-inquiry-row">
                    <div>
                      <div className="fq-task-title">{inq.source}</div>
                      <div className="fq-text-xs fq-secondary">{inq.detail}</div>
                    </div>
                    <span className="fq-text-xs fq-muted" style={{ whiteSpace: 'nowrap' }}>
                      {inq.time}
                    </span>
                  </div>
                ))}
              </Card>
            </div>
          </>
        )
      )}
    </div>
  )
}
