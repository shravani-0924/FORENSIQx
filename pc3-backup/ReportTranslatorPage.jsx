import { Languages, Save } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Badge, Button, Card, ErrorBanner, LoadingState } from '../../components/ui/index.js'
import { useNavigation } from '../../hooks/useNavigation.js'
import { FeatureWorkspaceLayout } from '../../layouts/FeatureWorkspaceLayout.jsx'
import { fetchTranslationData, saveTranslatedReport } from '../../services/featuresService.js'
import './Features.css'

export function ReportTranslatorPage() {
  const { selectedCaseId } = useNavigation()
  const [data, setData] = useState(null)
  const [mode, setMode] = useState('simulated')
  const [targetLang, setTargetLang] = useState('hi')
  const [activeSectionId, setActiveSectionId] = useState('exec')
  const [drafts, setDrafts] = useState({})
  const [savedNotice, setSavedNotice] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    fetchTranslationData({ caseId: selectedCaseId, targetLang })
      .then((res) => {
        if (!active) return
        setData(res.data)
        setMode(res.mode)
        setDrafts(res.data.translations)
      })
      .catch((err) => active && setError(err?.message || 'Unable to load translation report.'))
      .finally(() => active && setLoading(false))
    return () => {
      active = false
    }
  }, [selectedCaseId, targetLang])

  const activeSection = data?.sections?.find((s) => s.id === activeSectionId)
  const currentText = drafts[targetLang]?.[activeSectionId] ?? ''
  const selectedLangLabel = data?.languages?.find((l) => l.code === targetLang)?.label || targetLang

  const handleSave = async () => {
    try {
      await saveTranslatedReport({
        caseId: selectedCaseId,
        language: targetLang,
        sections: drafts[targetLang],
      })
      setSavedNotice(`Saved ${selectedLangLabel} draft (${mode === 'live' ? 'PC1 API' : 'simulated'}).`)
    } catch (err) {
      setError(err?.message || 'Unable to save translated report.')
    }
  }

  return (
    <FeatureWorkspaceLayout
      featureNumber={11}
      dataMode={mode}
      description="Structured forensic report translation with live document preview"
      actions={
        data && (
          <div className="fq-row">
            <Languages size={15} className="fq-muted" />
            <select
              className="fq-select"
              style={{ width: 170 }}
              value={targetLang}
              onChange={(e) => {
                setSavedNotice('')
                setTargetLang(e.target.value)
              }}
              aria-label="Target language"
            >
              {data.languages.map((lang) => (
                <option key={lang.code} value={lang.code}>
                  {lang.label}
                </option>
              ))}
            </select>
            <Button variant="success" size="sm" onClick={handleSave}>
              <Save size={14} />
              Save
            </Button>
          </div>
        )
      }
    >
      {error && <ErrorBanner message={error} />}
      {savedNotice && <Badge tone="success">{savedNotice}</Badge>}

      {loading || !data ? (
        <LoadingState label="Loading report sections..." />
      ) : (
        <div className="fq-translator-grid">
          {/* Left Section Tree */}
          <Card title="Report Sections" subtitle={data.status}>
            <div className="fq-stack" style={{ gap: 6 }}>
              {data.sections.map((section) => (
                <button
                  key={section.id}
                  type="button"
                  className={`fq-step-btn ${section.id === activeSectionId ? 'active' : ''}`}
                  onClick={() => setActiveSectionId(section.id)}
                >
                  <span style={{ fontSize: 'var(--text-xs)', fontWeight: 600 }}>
                    {section.title}
                  </span>
                </button>
              ))}
            </div>
          </Card>

          {/* Center Editor */}
          <Card
            title={activeSection?.title || 'Section Editor'}
            subtitle={`Editing ${selectedLangLabel} translation`}
          >
            <div className="fq-stack" style={{ gap: 10 }}>
              <textarea
                rows={8}
                className="fq-textarea"
                value={currentText}
                onChange={(e) => {
                  const val = e.target.value
                  setSavedNotice('')
                  setDrafts((prev) => ({
                    ...prev,
                    [targetLang]: { ...prev[targetLang], [activeSectionId]: val },
                  }))
                }}
              />
              <div className="fq-source-box">
                <div className="fq-text-xs fq-muted" style={{ marginBottom: 4 }}>
                  Original English Reference
                </div>
                <p className="fq-text-xs fq-secondary">
                  {data.translations.en?.[activeSectionId]}
                </p>
              </div>
            </div>
          </Card>

          {/* Right White Document Preview (matches AWSCloud_Report reference screenshot) */}
          <div className="fq-paper-preview" aria-label="Live translated report preview">
            <div className="fq-row-between">
              <span style={{ fontSize: '0.68rem', fontWeight: 700, letterSpacing: '0.08em', color: '#475569' }}>
                FORENSIQ · {selectedCaseId}
              </span>
              <span style={{ fontSize: '0.68rem', fontWeight: 600, color: '#0f766e' }}>
                {selectedLangLabel}
              </span>
            </div>
            <h4>{activeSection?.title}</h4>
            <p>{currentText}</p>
          </div>
        </div>
      )}
    </FeatureWorkspaceLayout>
  )
}
