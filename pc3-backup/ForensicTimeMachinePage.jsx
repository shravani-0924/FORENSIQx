import { Bookmark, Columns2, History, Play, Pause, Search } from 'lucide-react'
import { useEffect, useMemo, useState } from 'react'
import { Badge, Button, Card, ErrorBanner, LoadingState } from '../../components/ui/index.js'
import { useNavigation } from '../../hooks/useNavigation.js'
import { FeatureWorkspaceLayout } from '../../layouts/FeatureWorkspaceLayout.jsx'
import { fetchTimeMachineEvents } from '../../services/featuresService.js'
import './Features.css'

export function ForensicTimeMachinePage() {
  const { selectedCaseId } = useNavigation()
  const [data, setData] = useState(null)
  const [mode, setMode] = useState('simulated')
  const [viewMode, setViewMode] = useState('swimlane')
  const [query, setQuery] = useState('')
  const [playhead, setPlayhead] = useState(78)
  const [isPlaying, setIsPlaying] = useState(false)
  const [selectedId, setSelectedId] = useState('EVT-5')
  const [bookmarked, setBookmarked] = useState(['EVT-5'])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    fetchTimeMachineEvents({ caseId: selectedCaseId })
      .then((res) => {
        if (!active) return
        setData(res.data)
        setMode(res.mode)
      })
      .catch((err) => active && setError(err?.message || 'Unable to load timeline events.'))
      .finally(() => active && setLoading(false))
    return () => {
      active = false
    }
  }, [selectedCaseId])

  useEffect(() => {
    if (!isPlaying) return undefined
    const timer = window.setInterval(() => {
      setPlayhead((prev) => {
        if (prev >= 100) {
          setIsPlaying(false)
          return 100
        }
        return prev + 2
      })
    }, 180)
    return () => window.clearInterval(timer)
  }, [isPlaying])

  const filteredEvents = useMemo(() => {
    if (!data) return []
    const q = query.trim().toLowerCase()
    if (!q) return data.events
    return data.events.filter(
      (ev) => ev.title.toLowerCase().includes(q) || ev.detail.toLowerCase().includes(q),
    )
  }, [data, query])

  const selectedEvent =
    filteredEvents.find((ev) => ev.id === selectedId) || filteredEvents[0] || null

  const toggleBookmark = (id) => {
    setBookmarked((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]))
  }

  return (
    <FeatureWorkspaceLayout
      featureNumber={5}
      dataMode={mode}
      description="Chronological swimlane reconstruction and dual-date forensic event diff"
      actions={
        <div className="fq-tabs">
          <button
            type="button"
            className={`fq-tab ${viewMode === 'swimlane' ? 'active' : ''}`}
            onClick={() => setViewMode('swimlane')}
          >
            <History size={13} />
            Swimlane Timeline
          </button>
          <button
            type="button"
            className={`fq-tab ${viewMode === 'dual' ? 'active' : ''}`}
            onClick={() => setViewMode('dual')}
          >
            <Columns2 size={13} />
            Dual-Date Compare
          </button>
        </div>
      }
    >
      {error && <ErrorBanner message={error} />}
      {loading || !data ? (
        <LoadingState label="Reconstructing chronological evidence lanes..." />
      ) : viewMode === 'swimlane' ? (
        <div className="fq-tm-grid">
          <Card
            title="Investigation Timeline"
            subtitle="Select any plotted event node to inspect metadata and hashes"
            action={
              <div className="fq-row">
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => {
                    if (playhead >= 100) setPlayhead(0)
                    setIsPlaying((p) => !p)
                  }}
                >
                  {isPlaying ? <Pause size={13} /> : <Play size={13} />}
                  {isPlaying ? 'Pause' : 'Replay'}
                </Button>
              </div>
            }
          >
            <div className="fq-stack" style={{ gap: 12 }}>
              <div className="fq-search-box">
                <Search size={15} />
                <input
                  type="search"
                  className="fq-input"
                  placeholder="Search actions, URLs, notes, files..."
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                />
              </div>

              <div className="fq-swimlane-wrap">
                {data.lanes.map((lane) => {
                  const laneEvents = filteredEvents.filter((ev) => ev.lane === lane.id)
                  return (
                    <div key={lane.id} className="fq-lane-row">
                      <div className="fq-lane-label">
                        <span className="fq-legend-dot" style={{ backgroundColor: lane.color }} />
                        <span>{lane.label}</span>
                      </div>
                      <div className="fq-lane-track">
                        <div className="fq-playhead" style={{ left: `${playhead}%` }} />
                        {laneEvents.map((ev) => (
                          <button
                            key={ev.id}
                            type="button"
                            className={`fq-lane-dot-btn ${selectedEvent?.id === ev.id ? 'selected' : ''}`}
                            style={{ left: `${ev.position}%`, backgroundColor: lane.color }}
                            title={`${ev.time} — ${ev.title}`}
                            onClick={() => {
                              setSelectedId(ev.id)
                              setPlayhead(ev.position)
                            }}
                          />
                        ))}
                      </div>
                    </div>
                  )
                })}
              </div>

              <div className="fq-row">
                <input
                  type="range"
                  min={0}
                  max={100}
                  value={playhead}
                  onChange={(e) => setPlayhead(Number(e.target.value))}
                  style={{ flex: 1 }}
                  aria-label="Timeline playback scrubber"
                />
                <span className="mono fq-text-xs fq-muted">{playhead}%</span>
              </div>
            </div>
          </Card>

          {/* Right Selected Event Inspector */}
          <Card title="Selected Event" subtitle={selectedEvent?.id || 'None'}>
            {selectedEvent ? (
              <div className="fq-stack" style={{ gap: 12 }}>
                <div>
                  <div style={{ fontWeight: 600, fontSize: 'var(--text-sm)' }}>
                    {selectedEvent.title}
                  </div>
                  <div className="fq-text-xs fq-muted mono">
                    {selectedEvent.date} · {selectedEvent.time} UTC
                  </div>
                </div>
                <p className="fq-text-xs fq-secondary">{selectedEvent.detail}</p>
                <div className="fq-ev-hash-box">{selectedEvent.hash}</div>
                <div className="fq-row" style={{ gap: 6 }}>
                  {selectedEvent.tags.map((tag) => (
                    <Badge key={tag} tone="teal">
                      #{tag}
                    </Badge>
                  ))}
                </div>
                <div className="fq-source-box">
                  <div className="fq-text-xs fq-muted" style={{ marginBottom: 4 }}>
                    Investigator Note
                  </div>
                  <p className="fq-text-xs fq-secondary">{selectedEvent.notes}</p>
                </div>
                <Button
                  variant={bookmarked.includes(selectedEvent.id) ? 'indigo' : 'outline'}
                  size="sm"
                  onClick={() => toggleBookmark(selectedEvent.id)}
                >
                  <Bookmark size={14} />
                  {bookmarked.includes(selectedEvent.id) ? 'Bookmarked' : 'Bookmark Event'}
                </Button>
              </div>
            ) : (
              <p className="fq-text-xs fq-muted">No matching events.</p>
            )}
          </Card>
        </div>
      ) : (
        <div className="fq-grid-2">
          <Card title={data.comparisonDates.leftDate} subtitle="Day 1 Event Stream">
            <div className="fq-stack" style={{ gap: 10 }}>
              {data.comparisonDates.leftEvents.map((ev) => (
                <div key={ev.time} className="fq-source-box">
                  <div className="fq-row-between" style={{ marginBottom: 4 }}>
                    <Badge tone="info">{ev.type}</Badge>
                    <span className="mono fq-text-xs fq-muted">{ev.time}</span>
                  </div>
                  <div className="fq-text-sm">{ev.detail}</div>
                  <div className="fq-text-xs fq-muted">{ev.meta}</div>
                </div>
              ))}
            </div>
          </Card>

          <Card title={data.comparisonDates.rightDate} subtitle="Day 2 Event Stream">
            <div className="fq-stack" style={{ gap: 10 }}>
              {data.comparisonDates.rightEvents.map((ev) => (
                <div key={ev.time} className="fq-source-box">
                  <div className="fq-row-between" style={{ marginBottom: 4 }}>
                    <Badge tone="teal">{ev.type}</Badge>
                    <span className="mono fq-text-xs fq-muted">{ev.time}</span>
                  </div>
                  <div className="fq-text-sm">{ev.detail}</div>
                  <div className="fq-text-xs fq-muted">{ev.meta}</div>
                </div>
              ))}
            </div>
          </Card>
        </div>
      )}
    </FeatureWorkspaceLayout>
  )
}
