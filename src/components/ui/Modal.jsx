import { X } from 'lucide-react'
import { useEffect } from 'react'
import { Button } from './Button.jsx'

export function Modal({
  isOpen,
  title,
  subtitle,
  size = 'md',
  onClose,
  footer,
  children,
}) {
  useEffect(() => {
    if (!isOpen) return undefined
    const handleKeyDown = (event) => {
      if (event.key === 'Escape') onClose?.()
    }
    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [isOpen, onClose])

  if (!isOpen) return null

  return (
    <div
      className="fq-modal-backdrop"
      role="dialog"
      aria-modal="true"
      aria-label={title}
      onClick={(event) => {
        if (event.target === event.currentTarget) onClose?.()
      }}
    >
      <div className={`fq-modal ${size === 'lg' ? 'fq-modal-lg' : ''}`.trim()}>
        <header className="fq-modal-header">
          <div>
            {title && <h2 className="fq-modal-title">{title}</h2>}
            {subtitle && <p className="fq-modal-subtitle">{subtitle}</p>}
          </div>
          <Button variant="ghost" size="sm" onClick={onClose} aria-label="Close modal">
            <X size={16} />
          </Button>
        </header>
        <div className="fq-modal-body">{children}</div>
        {footer && <footer className="fq-modal-footer">{footer}</footer>}
      </div>
    </div>
  )
}
