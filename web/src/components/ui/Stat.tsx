import type { ReactNode } from 'react'
import type { EvidenceKind } from './Evidence'
import { EvidenceTag } from './Evidence'

export function Stat({
  label,
  value,
  hint,
  kind,
}: {
  label: string
  value: ReactNode
  hint?: ReactNode
  kind?: EvidenceKind
}) {
  return (
    <div className="rounded-lg border border-border bg-surface px-4 py-3">
      <div className="flex items-center justify-between gap-2">
        <p className="text-xs text-ink-muted">{label}</p>
        {kind && <EvidenceTag kind={kind} />}
      </div>
      <p className="mt-1 font-mono text-2xl font-medium tracking-tight text-ink">{value}</p>
      {hint && <p className="mt-0.5 text-[11px] text-ink-subtle">{hint}</p>}
    </div>
  )
}
