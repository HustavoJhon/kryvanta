import { api } from '../../lib/api'
import { useAsync } from '../../lib/useAsync'
import { StatusDot } from '../ui'

export function ApiStatus() {
  const health = useAsync((signal) => api.health({ signal }))
  const tone = health.status === 'success' ? 'success' : health.status === 'error' ? 'danger' : 'neutral'
  const label =
    health.status === 'success' ? `API v${health.data.version}` : health.status === 'error' ? 'API sin conexión' : 'API…'

  return (
    <span
      className="inline-flex items-center gap-2 rounded-md border border-border px-2.5 py-1 font-mono text-[11px] text-ink-muted"
      title={health.status === 'error' ? health.error.message : undefined}
    >
      <StatusDot tone={tone} />
      {label}
    </span>
  )
}
