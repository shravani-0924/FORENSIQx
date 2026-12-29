import { AlertTriangle } from 'lucide-react'
import { Button } from './Button.jsx'

export function ErrorBanner({ message, onRetry }) {
  if (!message) return null
  return (
    <div className="fq-banner fq-banner-error" role="alert">
      <div className="fq-banner-left">
        <AlertTriangle size={15} />
        <span>{message}</span>
      </div>
      {onRetry && (
        <Button variant="danger" size="sm" onClick={onRetry}>
          Retry
        </Button>
      )}
    </div>
  )
}
