import { Badge } from './Badge.jsx'

const STATUS_TONE_MAP = {
  active: 'teal',
  verified: 'success',
  valid: 'success',
  pass: 'success',
  complete: 'success',
  accepted: 'success',
  resolved: 'success',
  open: 'info',
  intake: 'info',
  assigned: 'indigo',
  pending: 'warning',
  'awaiting action': 'warning',
  missing: 'warning',
  review: 'warning',
  unverified: 'warning',
  medium: 'warning',
  'follow up': 'purple',
  suspended: 'danger',
  critical: 'danger',
  high: 'danger',
  fail: 'danger',
  deleted: 'danger',
  low: 'info',
}

export function StatusPill({ status, dot = true, className = '' }) {
  const normalized = String(status ?? '').toLowerCase()
  const tone = STATUS_TONE_MAP[normalized] ?? 'neutral'
  return (
    <Badge tone={tone} dot={dot} className={className}>
      {status}
    </Badge>
  )
}
