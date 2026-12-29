import { ArrowLeftRight, FileDiff } from 'lucide-react'
import { useEffect, useMemo, useState } from 'react'
import { Badge, Card, ErrorBanner, LoadingState } from '../../components/ui/index.js'
import { useNavigation } from '../../hooks/useNavigation.js'
import { FeatureWorkspaceLayout } from '../../layouts/FeatureWorkspaceLayout.jsx'
import { fetchReportDiff } from '../../services/featuresService.js'
import './Features.css'

export function ReportDiffPage() {
  const { selectedCaseId } = useNavigation()
  const [data, setData] = useState(null)
  const [mode, setMode] = useState('simulated')
  const [viewMode, setViewMode] = useState('side-by-side')
  const [filterType, setFilterType] = useState('all')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    fetchReportDiff({ caseId: selectedCaseId })
      .then((res) => {
        if (!active) return
        setData(res.data)
        setMode(res.mode)
      })
      .catch((err) => active && setError(err?.message || 'Unable to load report comparison.'))
      .finally(() => active && setLoading(false))
    return () => {
      active = false
    }
  }, [selectedCaseId])

  const counts = useMemo(() => {
    if (!data) return { added: 0, deleted: 0, modified: 0 }
    return data.lines.reduce(
      (acc, line) => {
        if (line.type === 'added') acc.added += 1
        if (line.type === 'deleted') acc.deleted += 1
        if (line.type === 'modified') acc.modified += 1
        return acc
      },
      { added: 0, deleted: 0, modified: 0 },
    )
  }, [data])

  const visibleLines = useMemo(() => {
    if (!data) return []
    if (filterType === 'all') return data.lines
    return data.lines.filter((line) => line.type === filterType)
  }, [data, filterType])

  return (
    <FeatureWorkspaceLayout
      featureNumber={10}
      dataMode={mode}
      description="Compare draft and revised forensic reports across three diff views"
      actions={
        <div className="fq-tabs">
          {[
            { id: 'side-by-side', label: 'Side by Side' },
            { id: 'unified', label: 'Unified' },
            { id: 'summary', label: 'Summary' },
          ].map((tab) => (
            <button
              key={tab.id}
              type="button"
              className={`fq-tab ${viewMode === tab.id ? 'active' : ''}`}
              onClick={() => setViewMode(tab.id)}
            >
              {tab.label}
            </button>
          ))}
        </div>
      }
    >
      {error && <ErrorBanner message={error} />}
      {loading || !data ? (
        <LoadingState label="Computing forensic report diff..." />
      ) : viewMode === 'summary' ? (
        <div className="fq-grid-3">
          <div className="fq-kpi-card">
            <span className="fq-kpi-value" style={{ color: '#4ade80' }}>{counts.added}</span>
            <span className="fq-kpi-label">Added Lines</span>
          </div>
          <div className="fq-kpi-card">
            <span className="fq-kpi-value" style={{ color: '#f87171' }}>{counts.deleted}</span>
            <span className="fq-kpi-label">Deleted Lines</span>
          </div>
          <div className="fq-kpi-card">
            <span className="fq-kpi-value" style={{ color: '#fbbf24' }}>{counts.modified}</span>
            <span className="fq-kpi-label">Modified Lines</span>
          </div>
        </div>
      ) : (
        <div className={viewMode === 'side-by-side' ? 'fq-diff-grid' : 'fq-grid-2'} style={viewMode === 'unified' ? { gridTemplateColumns: 'minmax(0, 1fr) 280px' } : undefined}>
          {viewMode === 'side-by-side' ? (
            <>
              <Card
                title={data.originalTitle}
                subtitle={data.originalMeta}
                action={<Badge tone="info">Original</Badge>}
                flush
              >
                {visibleLines.map((line) => (
                  <div
                    key={`l-${line.num}`}
                    className={`fq-diff-line ${line.type === 'deleted' || line.type === 'modified' ? line.type : ''}`}
                  >
                    <span className="mono fq-muted">{line.num}</span>
                    <span>{line.left || '—'}</span>
                  </div>
                ))}
              </Card>

              <Card
                title={data.revisedTitle}
                subtitle={data.revisedMeta}
                action={<Badge tone="warning">Revised</Badge>}
                flush
              >
                {visibleLines.map((line) => (
                  <div
                    key={`r-${line.num}`}
                    className={`fq-diff-line ${line.type === 'added' || line.type === 'modified' ? line.type : ''}`}
                  >
                    <span className="mono fq-muted">{line.num}</span>
                    <span>{line.right || '—'}</span>
                  </div>
                ))}
              </Card>
            </>
          ) : (
            <Card title="Unified Report Diff" subtitle="Inline additions, deletions, and edits" action={<FileDiff size={16} />} flush>
              {visibleLines.map((line) => (
                <div key={`u-${line.num}`}>
                  {line.left && line.type !== 'added' && (
                    <div className={`fq-diff-line ${line.type === 'deleted' || line.type === 'modified' ? 'deleted' : ''}`}>
                      <span className="mono">-</span>
                      <span>{line.left}</span>
                    </div>
                  )}
                  {line.right && line.type !== 'unchanged' && (
                    <div className="fq-diff-line added">
                      <span className="mono">+</span>
                      <span>{line.right}</span>
                    </div>
                  )}
                </div>
              ))}
            </Card>
          )}

          {/* Right Changes Overview */}
          <Card
            title="Changes Overview"
            subtitle="Filter diff highlights"
            action={<ArrowLeftRight size={15} className="fq-muted" />}
          >
            <div className="fq-stack" style={{ gap: 12 }}>
              <div className="fq-grid-3" style={{ gap: 8 }}>
                <div className="fq-kpi-card" style={{ padding: 10 }}>
                  <span className="fq-kpi-value" style={{ fontSize: '1.15rem', color: '#4ade80' }}>
                    {counts.added}
                  </span>
                  <span className="fq-kpi-label">Added</span>
                </div>
                <div className="fq-kpi-card" style={{ padding: 10 }}>
                  <span className="fq-kpi-value" style={{ fontSize: '1.15rem', color: '#f87171' }}>
                    {counts.deleted}
                  </span>
                  <span className="fq-kpi-label">Del</span>
                </div>
                <div className="fq-kpi-card" style={{ padding: 10 }}>
                  <span className="fq-kpi-value" style={{ fontSize: '1.15rem', color: '#fbbf24' }}>
                    {counts.modified}
                  </span>
                  <span className="fq-kpi-label">Mod</span>
                </div>
              </div>

              <div className="fq-row" style={{ gap: 6 }}>
                {[
                  { id: 'all', label: 'All' },
                  { id: 'added', label: '+ Added' },
                  { id: 'deleted', label: '- Deleted' },
                  { id: 'modified', label: '~ Modified' },
                ].map((chip) => (
                  <button
                    key={chip.id}
                    type="button"
                    className={`fq-tab ${filterType === chip.id ? 'active' : ''}`}
                    onClick={() => setFilterType(chip.id)}
                  >
                    {chip.label}
                  </button>
                ))}
              </div>
            </div>
          </Card>
        </div>
      )}
    </FeatureWorkspaceLayout>
  )
}
