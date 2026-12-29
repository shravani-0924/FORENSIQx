export function Card({
  title,
  subtitle,
  action,
  footer,
  flush = false,
  className = '',
  children,
  ...props
}) {
  const hasHeader = title || subtitle || action

  return (
    <section className={`fq-card ${className}`.trim()} {...props}>
      {hasHeader && (
        <header className="fq-card-header">
          <div>
            {title && <h3 className="fq-card-title">{title}</h3>}
            {subtitle && <p className="fq-card-subtitle">{subtitle}</p>}
          </div>
          {action && <div>{action}</div>}
        </header>
      )}
      <div className={flush ? 'fq-card-body-flush' : 'fq-card-body'}>{children}</div>
      {footer && <footer className="fq-card-footer">{footer}</footer>}
    </section>
  )
}
