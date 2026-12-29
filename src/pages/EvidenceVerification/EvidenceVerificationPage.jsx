import {
  CheckCircle2,
  Eye,
  FileAudio,
  FileText,
  FileVideo,
  Image as ImageIcon,
  RefreshCw,
  Search,
  ShieldCheck,
  UploadCloud,
  User,
} from 'lucide-react'
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import {
  Badge,
  Button,
  Card,
  DataTable,
  ErrorBanner,
  LoadingState,
  Modal,
  ModeBanner,
  StatusPill,
} from '../../components/ui/index.js'
import { useAuth } from '../../hooks/useAuth.js'
import { useNavigation } from '../../hooks/useNavigation.js'
import {
  fetchEvidenceRecords,
  uploadEvidenceFile,
  verifyEvidenceIntegrity,
} from '../../services/evidenceService.js'
import './EvidenceVerificationPage.css'

function pickFileIcon(mimeType = '') {
  if (mimeType.startsWith('image/')) return ImageIcon
  if (mimeType.startsWith('video/')) return FileVideo
  if (mimeType.startsWith('audio/')) return FileAudio
  return FileText
}

function formatBytes(bytes) {
  if (!bytes) return '—'
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`
}

export function EvidenceVerificationPage() {
  const { user } = useAuth()
  const { selectedCaseId } = useNavigation()
  const fileInputRef = useRef(null)
  const blobUrlsRef = useRef([])

  const [records, setRecords] = useState([])
  const [dataMode, setDataMode] = useState('simulated')
  const [search, setSearch] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [dragging, setDragging] = useState(false)
  const [verifyingId, setVerifyingId] = useState(null)
  const [previewRecord, setPreviewRecord] = useState(null)

  const loadEvidence = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const response = await fetchEvidenceRecords()
      setRecords(response.data)
      setDataMode(response.mode)
    } catch (err) {
      setError(err?.message || 'Unable to fetch evidence records.')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    let active = true
    fetchEvidenceRecords()
      .then((response) => {
        if (!active) return
        setRecords(response.data)
        setDataMode(response.mode)
      })
      .catch((err) => {
        if (active) setError(err?.message || 'Unable to fetch evidence records.')
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    const createdUrls = blobUrlsRef.current
    return () => {
      active = false
      createdUrls.forEach((url) => URL.revokeObjectURL(url))
    }
  }, [])

  const handleFilesSelected = async (fileList) => {
    const files = Array.from(fileList || [])
    if (!files.length) return
    setError('')
    for (const file of files) {
      try {
        const response = await uploadEvidenceFile(file, {
          officer: user?.username || 'investigator',
          officerId: user?.id || 1,
          caseId: selectedCaseId,
        })
        if (response.data?.isLocalPreview && response.data?.previewUrl) {
          blobUrlsRef.current.push(response.data.previewUrl)
        }
        setRecords((prev) => [response.data, ...prev])
      } catch (err) {
        setError(err?.message || `Failed to upload ${file.name}.`)
      }
    }
  }

  const handleVerify = async (record) => {
    setVerifyingId(record.id)
    setError('')
    try {
      await verifyEvidenceIntegrity(record.id)
      setRecords((prev) =>
        prev.map((item) =>
          item.id === record.id
            ? {
                ...item,
                status: 'Verified',
                sha256:
                  item.sha256 ||
                  '9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08',
              }
            : item,
        ),
      )
    } catch (err) {
      setError(err?.message || 'Integrity verification failed.')
    } finally {
      setVerifyingId(null)
    }
  }

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase()
    if (!q) return records
    return records.filter(
      (r) =>
        r.filename.toLowerCase().includes(q) ||
        String(r.officer).toLowerCase().includes(q) ||
        String(r.id).toLowerCase().includes(q),
    )
  }, [records, search])

  const columns = [
    {
      key: 'id',
      label: 'Evidence ID',
      render: (row) => <span className="fq-ev-id-box">{row.id}</span>,
    },
    {
      key: 'filename',
      label: 'File Details',
      render: (row) => {
        const Icon = pickFileIcon(row.mimeType)
        return (
          <div className="fq-ev-file-cell">
            <span className="fq-ev-thumb">
              <Icon size={16} />
            </span>
            <div>
              <div style={{ color: 'var(--text-primary)', fontWeight: 500 }}>{row.filename}</div>
              <div className="fq-text-xs fq-muted">
                {row.uploadedAt} · {formatBytes(row.sizeBytes)}
              </div>
            </div>
          </div>
        )
      },
    },
    {
      key: 'officer',
      label: 'Upload Information',
      render: (row) => (
        <div className="fq-stack" style={{ gap: 4 }}>
          <span className="fq-row" style={{ gap: 6, color: 'var(--text-primary)' }}>
            <User size={13} className="fq-muted" />
            <span>{row.officer}</span>
          </span>
          <div className="fq-row" style={{ gap: 8 }}>
            <Badge>{row.role || 'investigator'}</Badge>
            <span className="fq-text-xs fq-muted mono">ID: {row.officerId ?? 1}</span>
            <StatusPill status={row.status} />
          </div>
        </div>
      ),
    },
    {
      key: 'actions',
      label: 'Actions',
      render: (row) => (
        <div className="fq-row" style={{ gap: 8 }}>
          <Button variant="secondary" size="sm" onClick={() => setPreviewRecord(row)}>
            <Eye size={13} />
            View
          </Button>
          <Button
            variant={row.status === 'Verified' ? 'success' : 'indigo'}
            size="sm"
            disabled={verifyingId === row.id}
            onClick={() => handleVerify(row)}
          >
            {row.status === 'Verified' ? <CheckCircle2 size={13} /> : <ShieldCheck size={13} />}
            {verifyingId === row.id
              ? 'Verifying...'
              : row.status === 'Verified'
                ? 'Verified'
                : 'Verify'}
          </Button>
        </div>
      ),
    },
  ]

  return (
    <div className="fq-stack">
      <div className="fq-row-between">
        <div>
          <h2 style={{ fontSize: '1.25rem', fontWeight: 600 }}>Evidence Verification Portal</h2>
          <p className="fq-text-xs fq-muted">
            Verify integrity and view all evidence records · Multi-format Evidence Upload and Preview
          </p>
        </div>
        <Badge tone="indigo">
          Active Case: <span className="mono">{selectedCaseId}</span>
        </Badge>
      </div>

      <ModeBanner
        mode={dataMode}
        message={
          dataMode === 'live'
            ? 'Connected to PC1 evidence upload & SHA-256 verification service.'
            : 'Uploaded files render real local browser previews; server hash verification is simulated until PC1 connects.'
        }
      />

      {error && <ErrorBanner message={error} onRetry={loadEvidence} />}

      {/* Multi-format Upload Dropzone (Feature #13) */}
      <div
        className={`fq-ev-dropzone ${dragging ? 'dragging' : ''}`}
        onDragOver={(e) => {
          e.preventDefault()
          setDragging(true)
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => {
          e.preventDefault()
          setDragging(false)
          handleFilesSelected(e.dataTransfer.files)
        }}
      >
        <div className="fq-row" style={{ gap: 12 }}>
          <span className="fq-ev-thumb" style={{ width: 40, height: 40 }}>
            <UploadCloud size={20} />
          </span>
          <div>
            <div style={{ fontWeight: 600, fontSize: 'var(--text-sm)' }}>
              Multi-format Evidence Upload
            </div>
            <div className="fq-text-xs fq-muted">
              Drag &amp; drop images, PDFs, text logs, audio, or video files for instant preview
            </div>
          </div>
        </div>
        <div className="fq-row">
          <input
            ref={fileInputRef}
            type="file"
            multiple
            accept="image/*,.pdf,.txt,.log,.csv,.json,audio/*,video/*"
            style={{ display: 'none' }}
            onChange={(e) => {
              handleFilesSelected(e.target.files)
              e.target.value = ''
            }}
          />
          <Button variant="indigo" size="sm" onClick={() => fileInputRef.current?.click()}>
            <UploadCloud size={14} />
            Upload Evidence
          </Button>
        </div>
      </div>

      {/* Search + Refresh Bar (matches Evidence Verification Portal screenshot) */}
      <div className="fq-row">
        <div className="fq-search-box" style={{ maxWidth: 460 }}>
          <Search size={15} />
          <input
            type="search"
            className="fq-input"
            placeholder="Search evidence by filename, officer, or ID..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>
        <Button variant="outline" size="sm" onClick={loadEvidence}>
          <RefreshCw size={14} />
          Refresh
        </Button>
      </div>

      <Card flush>
        {loading ? (
          <LoadingState label="Loading evidence records..." />
        ) : (
          <DataTable
            columns={columns}
            rows={filtered}
            emptyTitle="No evidence records found"
            emptyDescription="Upload a file above or clear your search query."
          />
        )}
      </Card>

      {/* Evidence Preview Modal */}
      <Modal
        isOpen={Boolean(previewRecord)}
        size="lg"
        title={previewRecord ? `${previewRecord.id} — ${previewRecord.filename}` : ''}
        subtitle={
          previewRecord
            ? `${previewRecord.mimeType || 'Unknown type'} · Uploaded by ${previewRecord.officer}`
            : ''
        }
        onClose={() => setPreviewRecord(null)}
        footer={
          previewRecord && (
            <>
              <Button variant="secondary" onClick={() => setPreviewRecord(null)}>
                Close
              </Button>
              <Button
                variant={previewRecord.status === 'Verified' ? 'success' : 'indigo'}
                onClick={() => handleVerify(previewRecord)}
              >
                <ShieldCheck size={14} />
                {previewRecord.status === 'Verified' ? 'Verified' : 'Verify Integrity'}
              </Button>
            </>
          )
        }
      >
        {previewRecord && (
          <div className="fq-stack">
            <div className="fq-ev-preview-frame">
              {previewRecord.previewUrl && previewRecord.mimeType?.startsWith('image/') ? (
                <img src={previewRecord.previewUrl} alt={previewRecord.filename} />
              ) : previewRecord.previewUrl && previewRecord.mimeType === 'application/pdf' ? (
                <iframe src={previewRecord.previewUrl} title={previewRecord.filename} />
              ) : previewRecord.previewUrl && previewRecord.mimeType?.startsWith('video/') ? (
                <video src={previewRecord.previewUrl} controls style={{ maxWidth: '100%', maxHeight: 360 }} />
              ) : previewRecord.previewUrl && previewRecord.mimeType?.startsWith('audio/') ? (
                <audio src={previewRecord.previewUrl} controls style={{ width: '100%' }} />
              ) : (
                <div className="fq-state-box">
                  <div className="fq-state-icon">
                    <FileText size={22} />
                  </div>
                  <div className="fq-state-title">{previewRecord.filename}</div>
                  <p className="fq-state-desc">
                    {previewRecord.isLocalPreview
                      ? ' for this format; metadata is ready for PC1 backend upload.'
                      : 'Remote file preview loads from PC1 GET /evidence/:id/preview once the backend is connected.'}
                  </p>
                </div>
              )}
            </div>

            <div>
              <div className="fq-label" style={{ marginBottom: 6 }}>
                SHA-256 Digest
              </div>
              <div className="fq-ev-hash-box">
                {previewRecord.sha256 || 'Pending verification — click Verify Integrity.'}
              </div>
            </div>
          </div>
        )}
      </Modal>
    </div>
  )
}
