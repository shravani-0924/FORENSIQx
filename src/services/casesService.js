import { APP_CONFIG } from '../config/env.js'
import { MOCK_CASES, MOCK_DASHBOARD } from '../data/mockData.js'
import { apiClient } from './apiClient.js'

/**
 * PC1 Backend Contract — Dashboard & Feature #14: Case & Evidence Information Management
 *
 * Expected live endpoints:
 *   GET    /dashboard/summary
 *   GET    /cases
 *   POST   /cases
 *   GET    /cases/:caseId
 *   PUT    /cases/:caseId
 *   DELETE /cases/:caseId
 */

export async function fetchDashboardSummary() {
  if (!APP_CONFIG.isLiveApiConfigured) {
    return { data: MOCK_DASHBOARD, mode: 'simulated' }
  }
  const data = await apiClient.get('/dashboard/summary')
  return { data, mode: 'live' }
}

export async function fetchCases(params = {}) {
  if (!APP_CONFIG.isLiveApiConfigured) {
    return { data: MOCK_CASES, mode: 'simulated' }
  }
  const query = new URLSearchParams(params).toString()
  const data = await apiClient.get(`/cases${query ? `?${query}` : ''}`)
  return { data, mode: 'live' }
}

export async function fetchCaseById(caseId) {
  if (!APP_CONFIG.isLiveApiConfigured) {
    const found = MOCK_CASES.find((item) => item.id === caseId) ?? MOCK_CASES[0] ?? null
    return { data: found, mode: 'simulated' }
  }
  const data = await apiClient.get(`/cases/${encodeURIComponent(caseId)}`)
  return { data, mode: 'live' }
}

export async function createCase(payload) {
  if (!APP_CONFIG.isLiveApiConfigured) {
    const newCase = {
      id: `INV-${Math.floor(1400 + Math.random() * 500)}`,
      name: payload.name || 'Untitled Forensic Case',
      type: payload.type || 'Digital Forensics',
      status: payload.status || 'Open',
      priority: payload.priority || 'Medium',
      riskScore: Number(payload.riskScore ?? 5.0),
      assignee: payload.assignee || 'Lead Investigator',
      client: payload.client || 'Internal Unit',
      relation: 'Case Lead',
      openedDate: new Date().toISOString().slice(0, 10),
      updatedDate: new Date().toISOString().slice(0, 10),
      archived: false,
      evidenceCount: 0,
      summary: payload.summary || 'Case record created in simulated demo mode.',
      linkedEvidence: [],
    }
    return { data: newCase, mode: 'simulated' }
  }
  const data = await apiClient.post('/cases', payload)
  return { data, mode: 'live' }
}

export async function updateCase(caseId, payload) {
  if (!APP_CONFIG.isLiveApiConfigured) {
    return { data: { id: caseId, ...payload }, mode: 'simulated' }
  }
  const data = await apiClient.put(`/cases/${encodeURIComponent(caseId)}`, payload)
  return { data, mode: 'live' }
}

export async function deleteCase(caseId) {
  if (!APP_CONFIG.isLiveApiConfigured) {
    return { data: { id: caseId, deleted: true }, mode: 'simulated' }
  }
  const data = await apiClient.delete(`/cases/${encodeURIComponent(caseId)}`)
  return { data, mode: 'live' }
}
