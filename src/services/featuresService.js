import { APP_CONFIG } from '../config/env.js'
import {
  MOCK_ALTERNATIVE_EXPLANATIONS,
  MOCK_BLIND_SPOTS,
  MOCK_CONTRADICTIONS,
  MOCK_HANDOVER,
  MOCK_MISSING_EVIDENCE,
  MOCK_PRIVACY_GUARDIAN,
  MOCK_REPORT_DIFF,
  MOCK_TIME_MACHINE,
  MOCK_TRANSLATOR,
  MOCK_TRUTH_CHECKER,
} from '../data/mockData.js'
import { apiClient } from './apiClient.js'

/**
 * PC1 Backend Contract — Forensic & AI Feature Endpoints (#1–#3, #5–#11)
 * PC3 feature modules can call these helpers directly.
 */

function createFeatureFetcher(mockData, liveEndpointBuilder) {
  return async (params = {}) => {
    if (!APP_CONFIG.isLiveApiConfigured) {
      return { data: mockData, mode: 'simulated' }
    }
    const endpoint = liveEndpointBuilder(params)
    const data = await apiClient.get(endpoint)
    return { data, mode: 'live' }
  }
}

export const fetchContradictions = createFeatureFetcher(
  MOCK_CONTRADICTIONS,
  ({ caseId }) => `/features/contradictions${caseId ? `?caseId=${encodeURIComponent(caseId)}` : ''}`,
)

export const fetchMissingEvidence = createFeatureFetcher(
  MOCK_MISSING_EVIDENCE,
  ({ caseId }) => `/features/missing-evidence${caseId ? `?caseId=${encodeURIComponent(caseId)}` : ''}`,
)

export const fetchAlternativeExplanations = createFeatureFetcher(
  MOCK_ALTERNATIVE_EXPLANATIONS,
  ({ caseId }) =>
    `/features/alternative-explanations${caseId ? `?caseId=${encodeURIComponent(caseId)}` : ''}`,
)

export const fetchTimeMachineEvents = createFeatureFetcher(
  MOCK_TIME_MACHINE,
  ({ caseId }) => `/features/time-machine${caseId ? `?caseId=${encodeURIComponent(caseId)}` : ''}`,
)

export const fetchTruthCheckerResult = createFeatureFetcher(
  MOCK_TRUTH_CHECKER,
  ({ caseId }) => `/features/truth-checker${caseId ? `?caseId=${encodeURIComponent(caseId)}` : ''}`,
)

export const fetchPrivacyScan = createFeatureFetcher(
  MOCK_PRIVACY_GUARDIAN,
  ({ caseId }) => `/features/privacy-guardian${caseId ? `?caseId=${encodeURIComponent(caseId)}` : ''}`,
)

export const fetchBlindSpotAnalysis = createFeatureFetcher(
  MOCK_BLIND_SPOTS,
  ({ caseId }) => `/features/blind-spots${caseId ? `?caseId=${encodeURIComponent(caseId)}` : ''}`,
)

export const fetchHandoverPackage = createFeatureFetcher(
  MOCK_HANDOVER,
  ({ caseId }) => `/features/case-handover${caseId ? `?caseId=${encodeURIComponent(caseId)}` : ''}`,
)

export const fetchReportDiff = createFeatureFetcher(
  MOCK_REPORT_DIFF,
  ({ caseId }) => `/features/report-diff${caseId ? `?caseId=${encodeURIComponent(caseId)}` : ''}`,
)

export const fetchTranslationData = createFeatureFetcher(
  MOCK_TRANSLATOR,
  ({ caseId, targetLang }) => {
    const query = new URLSearchParams()
    if (caseId) query.set('caseId', caseId)
    if (targetLang) query.set('targetLang', targetLang)
    const qs = query.toString()
    return `/features/report-translator${qs ? `?${qs}` : ''}`
  },
)

/* PC1 Interactive Mutation Contracts (POST / PUT) */

export async function resolveContradiction(contradictionId, decision = 'ACCEPTED') {
  if (!APP_CONFIG.isLiveApiConfigured) {
    return {
      data: { id: contradictionId, status: decision, updatedAt: new Date().toISOString() },
      mode: 'simulated',
    }
  }
  const data = await apiClient.post(
    `/features/contradictions/${encodeURIComponent(contradictionId)}/decision`,
    { decision },
  )
  return { data, mode: 'live' }
}

export async function runTruthCheckQuery({ caseId, query }) {
  if (!APP_CONFIG.isLiveApiConfigured) {
    return {
      data: { ...MOCK_TRUTH_CHECKER, query: query || MOCK_TRUTH_CHECKER.query },
      mode: 'simulated',
    }
  }
  const data = await apiClient.post('/features/truth-checker/verify', { caseId, query })
  return { data, mode: 'live' }
}

export async function applyPrivacyRedactions({ caseId, enabledCategories }) {
  if (!APP_CONFIG.isLiveApiConfigured) {
    return {
      data: { caseId, enabledCategories, appliedAt: new Date().toISOString() },
      mode: 'simulated',
    }
  }
  const data = await apiClient.post('/features/privacy-guardian/redact', {
    caseId,
    enabledCategories,
  })
  return { data, mode: 'live' }
}

export async function executeCaseHandover({ caseId, recipient }) {
  if (!APP_CONFIG.isLiveApiConfigured) {
    return {
      data: {
        packageId: `HND-${Math.floor(1000 + Math.random() * 9000)}`,
        caseId,
        recipient,
        completedAt: new Date().toISOString(),
        status: 'HANDOVER_READY',
      },
      mode: 'simulated',
    }
  }
  const data = await apiClient.post('/features/case-handover/execute', { caseId, recipient })
  return { data, mode: 'live' }
}

export async function saveTranslatedReport({ caseId, language, sections }) {
  if (!APP_CONFIG.isLiveApiConfigured) {
    return {
      data: { caseId, language, sections, savedAt: new Date().toISOString() },
      mode: 'simulated',
    }
  }
  const data = await apiClient.put('/features/report-translator/save', {
    caseId,
    language,
    sections,
  })
  return { data, mode: 'live' }
}
