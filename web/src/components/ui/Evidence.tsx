import { cn } from '../../lib/cn'

export type EvidenceKind = 'observed' | 'derived' | 'statistical' | 'model' | 'speculative'

const STYLES: Record<EvidenceKind, { label: string; cls: string; title: string }> = {
  observed: {
    label: 'Observado',
    cls: 'border-info/40 text-info',
    title: 'Valor copiado del dataset fuente',
  },
  derived: {
    label: 'Derivado',
    cls: 'border-gb-aqua/40 text-gb-aqua',
    title: 'Cálculo determinista sobre datos observados',
  },
  statistical: {
    label: 'Estadístico',
    cls: 'border-success/40 text-success',
    title: 'Contraste frente a un modelo nulo',
  },
  model: {
    label: 'Hipótesis',
    cls: 'border-warning/40 text-warning',
    title: 'Depende de un modelo hipotético',
  },
  speculative: {
    label: 'Especulativo',
    cls: 'border-gb-purple/40 text-gb-purple',
    title: 'Interpretación no demostrable con estos datos',
  },
}

export function EvidenceTag({ kind, className }: { kind: EvidenceKind; className?: string }) {
  const s = STYLES[kind]
  return (
    <span
      title={s.title}
      className={cn(
        'inline-flex items-center rounded border px-1.5 py-px font-mono text-[10px] uppercase tracking-wider',
        s.cls,
        className,
      )}
    >
      {s.label}
    </span>
  )
}

export function Notice({
  tone = 'warning',
  title,
  children,
}: {
  tone?: 'warning' | 'info' | 'danger'
  title?: string
  children: React.ReactNode
}) {
  const cls = {
    warning: 'border-warning/30 bg-warning/5 text-gb-fg2',
    info: 'border-info/30 bg-info/5 text-gb-fg2',
    danger: 'border-danger/30 bg-danger/5 text-gb-fg2',
  }[tone]
  const titleCls = { warning: 'text-warning', info: 'text-info', danger: 'text-danger' }[tone]
  return (
    <div role="note" className={cn('rounded-md border px-4 py-3 text-sm', cls)}>
      {title && <p className={cn('mb-0.5 font-medium', titleCls)}>{title}</p>}
      <div className="text-xs leading-relaxed text-ink-muted">{children}</div>
    </div>
  )
}
