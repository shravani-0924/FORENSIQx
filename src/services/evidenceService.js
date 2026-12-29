import { APP_CONFIG } from '../config/env.js'
import { MOCK_EVIDENCE_DNA, MOCK_EVIDENCE_RECORDS } from '../data/mockData.js'
import { apiClient } from './apiClient.js'

/**
 * PC1 Backend Contract — Feature #13 (Multi-format Evidence Upload & Preview)
 * and Feature #4 (Digital Evidence DNA).
 *
 * Expected live endpoints:
 *   GET  /evidence
 *   POST /evidence/upload          (multipart/form-data)
 *   GET  /evidence/:id/preview
 *   POST /evidence/:id/verify
 *   GET  /evidence/:id/dna
 */

export async function fetchEvidenceRecords(caseId) {
  if (!APP_CONFIG.isLiveApiConfigured) {
    const items = caseId
      ? MOCK_EVIDENCE_RECORDS.filter((item) => !item.caseId || item.caseId === caseId)
      : MOCK_EVIDENCE_RECORDS
    return { data: items.length ? items : MOCK_EVIDENCE_RECORDS, mode: 'simulated' }
  }
  const query = caseId ? `?caseId=${encodeURIComponent(caseId)}` : ''
  const data = await apiClient.get(`/evidence${query}`)
  return { data, mode: 'live' }
}

export async function uploadEvidenceFile(file, metadata = {}) {
  if (!APP_CONFIG.isLiveApiConfigured) {
    return {
      mode: 'simulated',
      data: {
        id: `EV-${Math.floor(100 + Math.random() * 900)}`,
        filename: file.name,
        mimeType: file.type || 'application/octet-stream',
        sizeBytes: file.size,
        uploadedAt: new Date().toISOString(),
        officer: metadata.officer || 'Lead Investigator',
        role: 'investigator',
        officerId: metadata.officerId || 1,
        caseId: metadata.caseId || 'INV-1389',
        status: 'Pending Verification',
        sha256: null,
        previewUrl: URL.createObjectURL(file),
        isLocalPreview: true,
      },
    }
  }

  const formData = new FormData()
  formData.append('file', file)
  Object.entries(metadata).forEach(([key, value]) => {
    if (value !== undefined && value !== null) {
      formData.append(key, String(value))
    }
  })

  const data = await apiClient.post('/evidence/upload', formData)
  return { data, mode: 'live' }
}

export async function verifyEvidenceIntegrity(evidenceId) {
  if (!APP_CONFIG.isLiveApiConfigured) {
    return {
      mode: 'simulated',
      data: {
        evidenceId,
        verified: true,
        status: 'Verified',
        checkedAt: new Date().toISOString(),
        algorithm: 'SHA-256',
      },
    }
  }
  const data = await apiClient.post(`/evidence/${encodeURIComponent(evidenceId)}/verify`)
  return { data, mode: 'live' }
}

export async function fetchEvidenceDna(evidenceId) {
  if (!APP_CONFIG.isLiveApiConfigured) {
    return { data: MOCK_EVIDENCE_DNA, mode: 'simulated' }
  }
  const data = await apiClient.get(`/evidence/${encodeURIComponent(evidenceId)}/dna`)
  return { data, mode: 'live' }
}
