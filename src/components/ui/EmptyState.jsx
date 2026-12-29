import { Inbox } from 'lucide-react'

export function EmptyState({
  icon: Icon = Inbox,
  title = 'No data available',
  description = '',
  action,
}) {
  return (
    <div className="fq-state-box">
      <div className="fq-state-icon">
        <Icon size={20} />
      </div>
      <div className="fq-state-title">{title}</div>
      {description && <p className="fq-state-desc">{description}</p>}
      {action && <div style={{ marginTop: 6 }}>{action}</div>}
    </div>
  )
}
