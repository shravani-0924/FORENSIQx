export function ProgressBar({ value = 0, tone = 'teal', label }) {
  const clamped = Math.max(0, Math.min(100, Number(value) || 0))
  return (
    <div
      className="fq-progress"
      role="progressbar"
      aria-valuenow={clamped}
      aria-valuemin={0}
      aria-valuemax={100}
      aria-label={label || 'Progress'}
    >
      <div className={`fq-progress-fill ${tone}`} style={{ width: `${clamped}%` }} />
    </div>
  )
}
