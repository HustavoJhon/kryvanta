import { cn } from '../../lib/cn'

export function Spinner({ className, label = 'Cargando' }: { className?: string; label?: string }) {
  return (
    <span role="status" aria-label={label} className={cn('inline-flex', className)}>
      <span className="size-4 animate-spin rounded-full border-2 border-border-strong border-t-accent" />
    </span>
  )
}

export function Skeleton({ className }: { className?: string }) {
  return <div aria-hidden className={cn('animate-pulse rounded bg-surface-raised', className)} />
}
