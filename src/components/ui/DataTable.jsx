import { EmptyState } from './EmptyState.jsx'

export function DataTable({
  columns = [],
  rows = [],
  rowKey = 'id',
  onRowClick,
  emptyTitle = 'No records found',
  emptyDescription = 'Try adjusting your filters or adding a new record.',
}) {
  if (!rows.length) {
    return <EmptyState title={emptyTitle} description={emptyDescription} />
  }

  return (
    <div className="fq-table-wrap">
      <table className="fq-table">
        <thead>
          <tr>
            {columns.map((col) => (
              <th key={col.key} style={col.width ? { width: col.width } : undefined}>
                {col.label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row, index) => {
            const key = typeof rowKey === 'function' ? rowKey(row) : (row[rowKey] ?? index)
            return (
              <tr
                key={key}
                className={onRowClick ? 'fq-row-clickable' : undefined}
                onClick={onRowClick ? () => onRowClick(row) : undefined}
              >
                {columns.map((col) => (
                  <td key={col.key}>
                    {col.render ? col.render(row) : row[col.key]}
                  </td>
                ))}
              </tr>
            )
          })}
        </tbody>
      </table>
    </div>
  )
}
