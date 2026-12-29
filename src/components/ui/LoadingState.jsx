export function LoadingState({ label = 'Loading forensic data...' }) {
  return (
    <div className="fq-state-box" role="status" aria-live="polite">
      <div className="fq-spinner" aria-hidden="true" />
      <p className="fq-state-desc">{label}</p>
    </div>
  )
}
