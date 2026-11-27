import { cn } from '../../lib/cn'
import { num } from '../../lib/format'

const METER_TONES = {
  accent: 'bg-accent',
  info: 'bg-info',
  success: 'bg-success',
  warning: 'bg-warning',
  danger: 'bg-danger',
  aqua: 'bg-gb-aqua',
} as const

export function Meter({
  value,
  className,
  tone = 'accent',
}: {
  value: number | null
  className?: string
  tone?: keyof typeof METER_TONES
}) {
  const w = value === null ? 0 : Math.max(0, Math.min(1, value)) * 100
  return (
    <div className={cn('h-1.5 w-full overflow-hidden rounded-full bg-gb-bg2', className)} aria-hidden>
      <div className={cn('h-full rounded-full', METER_TONES[tone])} style={{ width: `${w}%` }} />
    </div>
  )
}

export function BarList({
  items,
  format = (v: number) => num(v),
  max,
}: {
  items: { label: string; value: number; hint?: string }[]
  format?: (v: number) => string
  max?: number
}) {
  const top = max ?? Math.max(1, ...items.map((i) => i.value))
  return (
    <ul className="space-y-2">
      {items.map((i) => (
        <li key={i.label} title={i.hint}>
          <div className="mb-1 flex items-baseline justify-between gap-3 text-xs">
            <span className="truncate text-ink-muted">{i.label}</span>
            <span className="font-mono text-ink">{format(i.value)}</span>
          </div>
          <div className="h-1.5 overflow-hidden rounded-full bg-gb-bg2">
            <div className="h-full rounded-full bg-gb-blue" style={{ width: `${(i.value / top) * 100}%` }} />
          </div>
        </li>
      ))}
    </ul>
  )
}

export function Histogram({ counts, labels, height = 64 }: { counts: number[]; labels?: [string, string]; height?: number }) {
  const max = Math.max(1, ...counts)
  return (
    <div>
      <div className="flex items-end gap-0.5" style={{ height }}>
        {counts.map((c, i) => (
          <div
            key={i}
            title={`${c}`}
            className="flex-1 rounded-t-sm bg-gb-aqua/70 transition-colors hover:bg-gb-aqua"
            style={{ height: `${(c / max) * 100}%`, minHeight: c ? 2 : 0 }}
          />
        ))}
      </div>
      {labels && (
        <div className="mt-1 flex justify-between font-mono text-[10px] text-ink-subtle">
          <span>{labels[0]}</span>
          <span>{labels[1]}</span>
        </div>
      )}
    </div>
  )
}
