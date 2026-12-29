
import {
  AlertTriangle,
  Eye,
  Filter,
  FolderPlus,
  GitCompareArrows,
  History,
  Plus,
  Search,
  Share2,
  ShieldCheck,
  Trash2,
} from 'lucide-react'
import { useMemo, useState } from 'react'
import {
  Badge,
  Button,
  Card,
  DataTable,
  ErrorBanner,
  Modal,
  ModeBanner,
  StatusPill,
} from '../../components/ui/index.js'
import { APP_CONFIG } from '../../config/env.js'
import { ROUTES } from '../../config/navigation.js'
import { useNavigation } from '../../hooks/useNavigation.js'
import { createCase, deleteCase } from '../../services/casesService.js'
import './CasesPage.css'

const PRIORITIES = ['Critical', 'High', 'Medium', 'Low']
const STATUSES = ['All', 'Open', 'Active', 'Awaiting Action', 'Suspended']
const PAGE_SIZE = 25

function riskClass(score) {
  if (score >= 8) return 'fq-risk-high'
  if (score >= 5) return 'fq-risk-med'
  return 'fq-risk-low'
}

export function CasesPage({ cases = [], onCasesChange }) {
  const { navigate, setSelectedCaseId } = useNavigation()

  const [search, setSearch] = useState('')
  const [showArchived, setShowArchived] = useState(false)
  const [selectedPriorities, setSelectedPriorities] = useState([])
  const [statusFilter, setStatusFilter] = useState('All')
  const [error, setError] = useState('')
  const [isAddOpen, setIsAddOpen] = useState(false)
  const [activeCase, setActiveCase] = useState(null)
  const [submitting, setSubmitting] = useState(false)
  const [currentPage, setCurrentPage] = useState(1)

  const [formState, setFormState] = useState({
    name: '',
    type: 'Security Investigation',
    priority: 'High',
    status: 'Open',
    client: '',
    assignee: 'Lead Investigator',
    summary: '',
  })

  const kpis = useMemo(() => {
    const counts = {
      total: cases.length,
      open: 0,
      active: 0,
      awaiting: 0,
      suspended: 0,
    }

    cases.forEach((c) => {
      if (c.status === 'Open') counts.open += 1
      if (c.status === 'Active') counts.active += 1
      if (c.status === 'Awaiting Action') counts.awaiting += 1
      if (c.status === 'Suspended') counts.suspended += 1
    })

    return counts
  }, [cases])

  const priorityCounts = useMemo(() => {
    const map = { Critical: 0, High: 0, Medium: 0, Low: 0 }

    cases.forEach((c) => {
      if (map[c.priority] !== undefined) map[c.priority] += 1
    })

    return map
  }, [cases])

  const filteredCases = useMemo(() => {
    const q = search.trim().toLowerCase()

    return cases.filter((c) => {
      if (!showArchived && c.archived) return false
      if (statusFilter !== 'All' && c.status !== statusFilter) return false

      if (
        selectedPriorities.length &&
        !selectedPriorities.includes(c.priority)
      ) {
        return false
      }

      if (
        q &&
        !(c.name || '').toLowerCase().includes(q) &&
        !(c.id || '').toLowerCase().includes(q) &&
        !(c.client || '').toLowerCase().includes(q)
      ) {
        return false
      }

      return true
    })
  }, [cases, search, showArchived, statusFilter, selectedPriorities])

  const totalPages = Math.max(
    1,
    Math.ceil(filteredCases.length / PAGE_SIZE)
  )

  const safeCurrentPage = Math.min(currentPage, totalPages)

  const paginatedCases = filteredCases.slice(
    (safeCurrentPage - 1) * PAGE_SIZE,
    safeCurrentPage * PAGE_SIZE
  )

  const resetPage = () => setCurrentPage(1)

  const togglePriority = (priority) => {
    setSelectedPriorities((prev) =>
      prev.includes(priority)
        ? prev.filter((p) => p !== priority)
        : [...prev, priority]
    )
    resetPage()
  }

  const handleCreateCase = async (event) => {
    event.preventDefault()

    if (!formState.name.trim()) {
      setError('Case name is required.')
      return
    }

    setSubmitting(true)
    setError('')

    try {
      const response = await createCase(formState)
      const updated = [response.data, ...cases]

      onCasesChange?.(updated)
      setSelectedCaseId(response.data.id)
      setIsAddOpen(false)
      setCurrentPage(1)

      setFormState({
        name: '',
        type: 'Security Investigation',
        priority: 'High',
        status: 'Open',
        client: '',
        assignee: 'Lead Investigator',
        summary: '',
      })
    } catch (err) {
      setError(err?.message || 'Unable to create case.')
    } finally {
      setSubmitting(false)
    }
  }

  const handleDeleteCase = async (caseId) => {
    setError('')

    try {
      await deleteCase(caseId)

      const updated = cases.filter((item) => item.id !== caseId)
      onCasesChange?.(updated)

      if (activeCase?.id === caseId) {
        setActiveCase(null)
      }
    } catch (err) {
      setError(err?.message || 'Unable to delete case.')
    }
  }

  const columns = [
    {
      key: 'riskScore',
      label: 'Risk Score',
      render: (row) => (
        <span className={`fq-risk-pill ${riskClass(row.riskScore)}`}>
          {Number(row.riskScore || 0).toFixed(1)}
        </span>
      ),
    },
    {
      key: 'name',
      label: 'Name',
      render: (row) => (
        <div className="fq-row" style={{ gap: 8, flexWrap: 'nowrap' }}>
          <AlertTriangle
            size={14}
            style={{
              flexShrink: 0,
              color:
                row.priority === 'Critical' || row.priority === 'High'
                  ? 'var(--status-danger)'
                  : row.priority === 'Medium'
                    ? 'var(--status-warning)'
                    : 'var(--status-info)',
            }}
          />
          <span style={{ color: 'var(--text-primary)', fontWeight: 500 }}>
            {row.name}
          </span>
        </div>
      ),
    },
    {
      key: 'id',
      label: 'ID',
      render: (row) => <span className="mono">{row.id}</span>,
    },
    { key: 'type', label: 'Type' },
    {
      key: 'priority',
      label: 'Priority',
      render: (row) => <StatusPill status={row.priority} />,
    },
    {
      key: 'status',
      label: 'Status',
      render: (row) => <StatusPill status={row.status} />,
    },
    {
      key: 'actions',
      label: 'Actions',
      render: (row) => (
        <div
          className="fq-row"
          style={{ gap: 6 }}
          onClick={(e) => e.stopPropagation()}
        >
          <Button
            variant="ghost"
            size="sm"
            onClick={() => {
              setSelectedCaseId(row.id)
              setActiveCase(row)
            }}
            aria-label={`Inspect ${row.id}`}
          >
            <Eye size={14} />
          </Button>

          <Button
            variant="ghost"
            size="sm"
            onClick={() =>
              navigate(ROUTES.EVIDENCE_VERIFICATION, { caseId: row.id })
            }
            title="Open Evidence Verification Portal"
            aria-label={`Verify evidence for ${row.id}`}
          >
            <ShieldCheck size={14} />
          </Button>

          <Button
            variant="ghost"
            size="sm"
            onClick={() => handleDeleteCase(row.id)}
            title="Remove case"
            aria-label={`Remove ${row.id}`}
          >
            <Trash2 size={14} />
          </Button>
        </div>
      ),
    },
  ]

  return (
    <div className="fq-stack">
      <ModeBanner
        mode={APP_CONFIG.isLiveApiConfigured ? 'live' : 'simulated'}
        message={
          APP_CONFIG.isLiveApiConfigured
            ? 'Case records synced with PC1 backend API.'
            : 'Feature #14 (Case & Evidence Information Management) — in-session simulated case store.'
        }
      />

      {error && <ErrorBanner message={error} />}

      <div className="fq-grid-5">
        <div className="fq-kpi-card">
          <span className="fq-kpi-value" style={{ color: '#7dd3fc' }}>
            {kpis.total}
          </span>
          <span className="fq-kpi-label">Total</span>
        </div>

        <div className="fq-kpi-card">
          <span className="fq-kpi-value">{kpis.open}</span>
          <span className="fq-kpi-label">Open</span>
        </div>

        <div className="fq-kpi-card">
          <span className="fq-kpi-value" style={{ color: '#4ade80' }}>
            {kpis.active}
          </span>
          <span className="fq-kpi-label">Active</span>
        </div>

        <div className="fq-kpi-card">
          <span className="fq-kpi-value" style={{ color: '#fbbf24' }}>
            {kpis.awaiting}
          </span>
          <span className="fq-kpi-label">Awaiting Action</span>
        </div>

        <div className="fq-kpi-card">
          <span className="fq-kpi-value" style={{ color: '#f87171' }}>
            {kpis.suspended}
          </span>
          <span className="fq-kpi-label">Suspended</span>
        </div>
      </div>

      <div className="fq-cases-layout">
        <aside className="fq-filters-panel" aria-label="Case filters">
          <div className="fq-filters-head">
            <span className="fq-row" style={{ gap: 6 }}>
              <Filter size={13} />
              Filters
            </span>

            <button
              type="button"
              className="fq-link-btn"
              onClick={() => {
                setSearch('')
                setSelectedPriorities([])
                setStatusFilter('All')
                setShowArchived(false)
                resetPage()
              }}
            >
              Reset
            </button>
          </div>

          <div className="fq-filter-group">
            <span className="fq-filter-title">Case Options</span>

            <label className="fq-priority-option">
              <span>Show Archived</span>

              <span className="fq-toggle">
                <input
                  type="checkbox"
                  checked={showArchived}
                  onChange={(e) => {
                    setShowArchived(e.target.checked)
                    resetPage()
                  }}
                />
                <span className="fq-toggle-slider" />
              </span>
            </label>
          </div>

          <div className="fq-divider" />

          <div className="fq-filter-group">
            <span className="fq-filter-title">Priority</span>

            {PRIORITIES.map((priority) => (
              <label key={priority} className="fq-priority-option">
                <span className="fq-row" style={{ gap: 7 }}>
                  <input
                    type="checkbox"
                    checked={selectedPriorities.includes(priority)}
                    onChange={() => togglePriority(priority)}
                  />
                  <span>{priority}</span>
                </span>

                <span className="mono fq-muted">
                  ({priorityCounts[priority]})
                </span>
              </label>
            ))}
          </div>

          <div className="fq-divider" />

          <div className="fq-filter-group">
            <label className="fq-filter-title" htmlFor="cases-status-filter">
              Status
            </label>

            <select
              id="cases-status-filter"
              className="fq-select"
              value={statusFilter}
              onChange={(e) => {
                setStatusFilter(e.target.value)
                resetPage()
              }}
            >
              {STATUSES.map((status) => (
                <option key={status} value={status}>
                  {status}
                </option>
              ))}
            </select>
          </div>
        </aside>

        <Card flush>
          <div className="fq-cases-toolbar">
            <div className="fq-search-box">
              <Search size={15} />

              <input
                type="search"
                className="fq-input"
                placeholder="Search by case ID, name, or client..."
                value={search}
                onChange={(e) => {
                  setSearch(e.target.value)
                  resetPage()
                }}
              />
            </div>

            <div className="fq-row">
              <span className="fq-text-xs fq-muted">
                Showing {filteredCases.length} of {cases.length} filtered cases
              </span>

              <Button
                variant="indigo"
                size="sm"
                onClick={() => setIsAddOpen(true)}
              >
                <Plus size={14} />
                Add New
              </Button>
            </div>
          </div>

          <DataTable
            columns={columns}
            rows={paginatedCases}
            onRowClick={(row) => {
              setSelectedCaseId(row.id)
              setActiveCase(row)
            }}
            emptyTitle="No matching cases"
            emptyDescription="Adjust your filters or click Add New to create a case record."
          />

          <div className="fq-pagination">
            <span>
              Showing{' '}
              {filteredCases.length === 0
                ? 0
                : (safeCurrentPage - 1) * PAGE_SIZE + 1}
              {' - '}
              {Math.min(safeCurrentPage * PAGE_SIZE, filteredCases.length)}
              {' of '}
              {filteredCases.length}
            </span>

            <div className="fq-row">
              <Button
                variant="secondary"
                size="sm"
                disabled={safeCurrentPage === 1}
                onClick={() =>
                  setCurrentPage((page) => Math.max(1, page - 1))
                }
              >
                Previous
              </Button>

              <span className="mono">
                Page {safeCurrentPage} of {totalPages}
              </span>

              <Button
                variant="secondary"
                size="sm"
                disabled={safeCurrentPage >= totalPages}
                onClick={() =>
                  setCurrentPage((page) => Math.min(totalPages, page + 1))
                }
              >
                Next
              </Button>
            </div>
          </div>
        </Card>
      </div>

      <Modal
        isOpen={isAddOpen}
        title="Create New Forensic Case"
        subtitle="Add a case record to Case & Evidence Information Management"
        onClose={() => setIsAddOpen(false)}
        footer={
          <>
            <Button variant="ghost" onClick={() => setIsAddOpen(false)}>
              Cancel
            </Button>

            <Button
              variant="primary"
              onClick={handleCreateCase}
              disabled={submitting}
            >
              <FolderPlus size={15} />
              {submitting ? 'Creating...' : 'Create Case'}
            </Button>
          </>
        }
      >
        <form className="fq-stack" onSubmit={handleCreateCase}>
          <div className="fq-field">
            <label className="fq-label" htmlFor="new-case-name">
              Case Name
            </label>

            <input
              id="new-case-name"
              className="fq-input"
              value={formState.name}
              onChange={(e) =>
                setFormState((prev) => ({ ...prev, name: e.target.value }))
              }
              placeholder="e.g. Unauthorized Access Investigation"
            />
          </div>

          <div className="fq-form-grid">
            <div className="fq-field">
              <label className="fq-label" htmlFor="new-case-type">
                Investigation Type
              </label>

              <input
                id="new-case-type"
                className="fq-input"
                value={formState.type}
                onChange={(e) =>
                  setFormState((prev) => ({ ...prev, type: e.target.value }))
                }
              />
            </div>

            <div className="fq-field">
              <label className="fq-label" htmlFor="new-case-client">
                Client / Unit
              </label>

              <input
                id="new-case-client"
                className="fq-input"
                value={formState.client}
                onChange={(e) =>
                  setFormState((prev) => ({ ...prev, client: e.target.value }))
                }
                placeholder="e.g. Internal Security Ops"
              />
            </div>

            <div className="fq-field">
              <label className="fq-label" htmlFor="new-case-priority">
                Priority
              </label>

              <select
                id="new-case-priority"
                className="fq-select"
                value={formState.priority}
                onChange={(e) =>
                  setFormState((prev) => ({
                    ...prev,
                    priority: e.target.value,
                  }))
                }
              >
                {PRIORITIES.map((p) => (
                  <option key={p} value={p}>
                    {p}
                  </option>
                ))}
              </select>
            </div>

            <div className="fq-field">
              <label className="fq-label" htmlFor="new-case-status">
                Status
              </label>

              <select
                id="new-case-status"
                className="fq-select"
                value={formState.status}
                onChange={(e) =>
                  setFormState((prev) => ({
                    ...prev,
                    status: e.target.value,
                  }))
                }
              >
                {STATUSES.filter((s) => s !== 'All').map((s) => (
                  <option key={s} value={s}>
                    {s}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="fq-field">
            <label className="fq-label" htmlFor="new-case-summary">
              Case Summary
            </label>

            <textarea
              id="new-case-summary"
              rows={3}
              className="fq-textarea"
              value={formState.summary}
              onChange={(e) =>
                setFormState((prev) => ({ ...prev, summary: e.target.value }))
              }
              placeholder="Brief factual summary and initial scope..."
            />
          </div>
        </form>
      </Modal>

      <Modal
        isOpen={Boolean(activeCase)}
        size="lg"
        title={activeCase ? `${activeCase.id} — ${activeCase.name}` : ''}
        subtitle={
          activeCase
            ? `${activeCase.type} · Client: ${activeCase.client}`
            : ''
        }
        onClose={() => setActiveCase(null)}
        footer={
          <Button variant="secondary" onClick={() => setActiveCase(null)}>
            Close
          </Button>
        }
      >
        {activeCase && (
          <div className="fq-stack">
            <div className="fq-row">
              <StatusPill status={activeCase.priority} />
              <StatusPill status={activeCase.status} />
              <Badge tone="info">
                Risk {Number(activeCase.riskScore || 0).toFixed(1)}
              </Badge>
              <Badge>Assignee: {activeCase.assignee}</Badge>
              <Badge>{activeCase.evidenceCount} Evidence Items</Badge>
            </div>

            <p className="fq-text-sm fq-secondary">{activeCase.summary}</p>

            <div className="fq-divider" />

            <div>
              <div className="fq-label" style={{ marginBottom: 8 }}>
                Open Connected FORENSIQ Modules
              </div>

              <div className="fq-row">
                <Button
                  variant="indigo"
                  size="sm"
                  onClick={() => {
                    const id = activeCase.id
                    setActiveCase(null)
                    navigate(ROUTES.EVIDENCE_VERIFICATION, { caseId: id })
                  }}
                >
                  <ShieldCheck size={14} />
                  Evidence Portal
                </Button>

                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => {
                    const id = activeCase.id
                    setActiveCase(null)
                    navigate(ROUTES.CONTRADICTION_DETECTIVE, { caseId: id })
                  }}
                >
                  <GitCompareArrows size={14} />
                  Contradiction Detective
                </Button>

                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => {
                    const id = activeCase.id
                    setActiveCase(null)
                    navigate(ROUTES.FORENSIC_TIME_MACHINE, { caseId: id })
                  }}
                >
                  <History size={14} />
                  Time Machine
                </Button>

                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => {
                    const id = activeCase.id
                    setActiveCase(null)
                    navigate(ROUTES.CASE_HANDOVER, { caseId: id })
                  }}
                >
                  <Share2 size={14} />
                  Case Handover
                </Button>
              </div>
            </div>
          </div>
        )}
      </Modal>
    </div>
  )
}
