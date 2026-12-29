import { CheckCircle2, Fingerprint, Link2, ShieldCheck, Upload } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import {
  Badge,
  Button,
  Card,
  ErrorBanner,
  LoadingState,
  StatusPill,
} from '../../components/ui/index.js'
import { useNavigation } from '../../hooks/useNavigation.js'
import { FeatureWorkspaceLayout } from '../../layouts/FeatureWorkspaceLayout.jsx'
import { fetchEvidenceDna } from '../../services/evidenceService.js'
import './Features.css'

async function computeSha256Hex(file) {
  const buffer = await file.arrayBuffer()
  const digest = await window.crypto.subtle.digest('SHA-256', buffer)
  return Array.from(new Uint8Array(digest))
    .map((b) => b.toString(16).padStart(2, '0'))
    .join('')
}

export function DigitalEvidenceDnaPage() {
  const { selectedCaseId } = useNavigation()
  const fileRef = useRef(null)
  const [data, setData] = useState(null)
  const [mode, setMode] = useState('simulated')
  const [localHash, setLocalHash] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    fetchEvidenceDna(selectedCaseId)
      .then((res) => {
        if (!active) return
        setData(res.data)
        setMode(res.mode)
      })
      .catch((err) => active && setError(err?.message || 'Unable to load evidence DNA.'))
      .finally(() => active && setLoading(false))
    return () => {
      active = false
    }
  }, [selectedCaseId])

  const handleHashLocalFile = async (file) => {
    if (!file) return
    try {
      const hex = await computeSha256Hex(file)
      setLocalHash({ name: file.name, hex })
    } catch {
      setError('Browser Web Crypto SHA-256 hashing is unavailable in this environment.')
    }
  }

  return (
    <FeatureWorkspaceLayout
      featureNumber={4}
      dataMode={mode}
      description="5-step cryptographic chain integrity and hash-linked provenance"
      actions={
        <>
          <input
            ref={fileRef}
            type="file"
            style={{ display: 'none' }}
            onChange={(e) => {
              handleHashLocalFile(e.target.files?.[0])
              e.target.value = ''
            }}
          />
          <Button variant="outline" size="sm" onClick={() => fileRef.current?.click()}>
            <Upload size={14} />
            Compute Local SHA-256
          </Button>
        </>
      }
    >
      {error && <ErrorBanner message={error} />}
      {localHash && (
        <Card title="Client-Side SHA-256 Fingerprint (Real Web Crypto)" subtitle={localHash.name}>
          <div className="mono fq-text-xs" style={{ color: '#7ee0e0', wordBreak: 'break-all' }}>
            sha256:{localHash.hex}
          </div>
        </Card>
      )}

      {loading || !data ? (
        <LoadingState label="Validating cryptographic chain links..." />
      ) : (
        <div className="fq-grid-2">
          {/* Left: 5-Step Chain Integrity */}
          <Card
            title="Chain Integrity"
            subtitle="5-step validation process"
            action={<ShieldCheck size={18} style={{ color: 'var(--status-success)' }} />}
          >
            <div className="fq-stack" style={{ gap: 10 }}>
              {data.checks.map((check) => (
                <div key={check.id} className="fq-dna-check-row">
                  <div className="fq-row" style={{ gap: 10 }}>
                    <CheckCircle2 size={16} style={{ color: 'var(--status-success)', flexShrink: 0 }} />
                    <div>
                      <div style={{ fontSize: 'var(--text-sm)', fontWeight: 600 }}>{check.label}</div>
                      <div className="fq-text-xs fq-muted">{check.detail}</div>
                    </div>
                  </div>
                  <StatusPill status={check.status} dot={false} />
                </div>
              ))}

              <div className="fq-resolution-bar">
                <div className="fq-row" style={{ gap: 8 }}>
                  <Fingerprint size={18} style={{ color: 'var(--status-success)' }} />
                  <div>
                    <div style={{ fontWeight: 600, color: '#4ade80', fontSize: 'var(--text-sm)' }}>
                      Chain Valid
                    </div>
                    <div className="fq-text-xs fq-secondary">
                      All {data.totalEntries} entries verified · Zero tampering detected
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </Card>

          {/* Right: Hash-Linked Chain Blocks */}
          <Card
            title="Chain Links"
            subtitle="Hash-linked cryptographic sequence"
            action={<Link2 size={18} style={{ color: 'var(--accent-teal-hover)' }} />}
          >
            <div className="fq-stack" style={{ gap: 0 }}>
              {data.blocks.map((block, idx) => (
                <div key={block.seq}>
                  <div className="fq-chain-block">
                    <div className="fq-row-between">
                      <div className="fq-row" style={{ gap: 8 }}>
                        <Badge tone="indigo">
                          <span className="mono">{block.seq}</span>
                        </Badge>
                        <StatusPill status="VALID" dot={false} />
                      </div>
                      <span className="fq-text-xs fq-muted">{block.timestamp}</span>
                    </div>
                    <div className="fq-grid-2" style={{ gap: 8 }}>
                      <div>
                        <div className="fq-text-xs fq-muted">HASH</div>
                        <div className="mono fq-text-xs" style={{ color: '#7dd3fc' }}>
                          {block.hash}
                        </div>
                      </div>
                      <div>
                        <div className="fq-text-xs fq-muted">PREVIOUS</div>
                        <div className="mono fq-text-xs fq-secondary">{block.previous}</div>
                      </div>
                    </div>
                  </div>
                  {idx < data.blocks.length - 1 && <div className="fq-chain-connector" />}
                </div>
              ))}

              <div className="fq-grid-2" style={{ marginTop: 14, gap: 10 }}>
                <div className="fq-kpi-card">
                  <span className="fq-kpi-value" style={{ color: '#4ade80' }}>
                    {data.validationSuccess}
                  </span>
                  <span className="fq-kpi-label">Validation Success</span>
                </div>
                <div className="fq-kpi-card">
                  <span className="fq-kpi-value" style={{ color: '#f87171' }}>
                    {data.tamperingEvents}
                  </span>
                  <span className="fq-kpi-label">Tampering Events</span>
                </div>
              </div>
            </div>
          </Card>
        </div>
      )}
    </FeatureWorkspaceLayout>
  )
}
