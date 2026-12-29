export function Badge({ children, tone = 'neutral', dot = false, className = '' }) {
  const toneClass = tone && tone !== 'neutral' ? `fq-tone-${tone}` : ''
  return (
    <span className={`fq-badge ${toneClass} ${className}`.trim()}>
      {dot && <span className="fq-badge-dot" aria-hidden="true" />}
      {children}
    </span>
  )
}
