import { AlertTriangle, Inbox, type LucideIcon } from 'lucide-react'
import type { ReactNode } from 'react'
import { ApiError } from '../../lib/api'
import { Button } from './Button'
import { Spinner } from './Spinner'

interface StateFrameProps {
  icon?: ReactNode
  title: ReactNode
  description?: ReactNode
  action?: ReactNode
}

function StateFrame({ icon, title, description, action }: StateFrameProps) {
  return (
    <div className="flex flex-col items-center justify-center gap-3 px-6 py-12 text-center">
      {icon}
      <div className="space-y-1">
        <p className="text-sm font-medium text-ink">{title}</p>
        {description && <p className="mx-auto max-w-sm text-xs text-ink-muted">{description}</p>}
      </div>
      {action}
    </div>
  )
}

export function LoadingState({ label = 'Cargando…' }: { label?: string }) {
  return <StateFrame icon={<Spinner label={label} />} title={label} />
}

export function ErrorState({ error, onRetry }: { error: Error; onRetry?: () => void }) {
  const meta = error instanceof ApiError ? `${error.code}${error.requestId ? ` · ${error.requestId}` : ''}` : null
  return (
    <div role="alert">
      <StateFrame
        icon={<AlertTriangle className="size-6 text-danger" aria-hidden />}
        title="Algo salió mal"
        description={
          <>
            {error.message}
            {meta && <span className="mt-1 block font-mono text-[11px] text-ink-subtle">{meta}</span>}
          </>
        }
        action={
          onRetry && (
            <Button size="sm" onClick={onRetry}>
              Reintentar
            </Button>
          )
        }
      />
    </div>
  )
}

interface EmptyStateProps {
  title: ReactNode
  description?: ReactNode
  icon?: LucideIcon
  action?: ReactNode
}

export function EmptyState({ title, description, icon: Icon = Inbox, action }: EmptyStateProps) {
  return (
    <StateFrame
      icon={
        <span className="grid size-10 place-items-center rounded-full border border-dashed border-border-strong">
          <Icon className="size-5 text-ink-subtle" aria-hidden />
        </span>
      }
      title={title}
      description={description}
      action={action}
    />
  )
}
