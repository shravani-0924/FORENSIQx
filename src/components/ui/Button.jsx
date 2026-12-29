export function Button({
  children,
  variant = 'secondary',
  size = 'md',
  fullWidth = false,
  type = 'button',
  className = '',
  ...props
}) {
  const classes = [
    'fq-btn',
    `fq-btn-${variant}`,
    size !== 'md' ? `fq-btn-${size}` : '',
    fullWidth ? 'fq-btn-full' : '',
    className,
  ]
    .filter(Boolean)
    .join(' ')

  return (
    <button type={type} className={classes} {...props}>
      {children}
    </button>
  )
}
