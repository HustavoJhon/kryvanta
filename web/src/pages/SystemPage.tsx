import { RefreshCw } from 'lucide-react'
import type { ReactNode } from 'react'
import { Badge, Button, Card, CardBody, CardHeader, ErrorState, LoadingState, PageHeader } from '../components/ui'
import { api } from '../lib/api'
import { useAsync } from '../lib/useAsync'

function Row({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex items-center justify-between gap-4 py-2.5">
      <dt className="text-sm text-ink-muted">{label}</dt>
      <dd className="font-mono text-sm text-ink">{children}</dd>
    </div>
  )
}

const yesNo = (ok: boolean) => <Badge tone={ok ? 'success' : 'warning'}>{ok ? 'sí' : 'no'}</Badge>

export function SystemPage() {
  const health = useAsync((signal) => api.health({ signal }))

  return (
    <>
      <PageHeader
        title="Sistema"
        description="Estado del backend y de la configuración."
        actions={
          <Button size="sm" onClick={health.reload} disabled={health.status === 'loading'}>
            <RefreshCw className="size-3.5" aria-hidden /> Actualizar
          </Button>
        }
      />
      <Card className="max-w-2xl">
        <CardHeader title="Health check" description="GET /api/health" />
        <CardBody>
          {health.status === 'loading' && <LoadingState label="Consultando API…" />}
          {health.status === 'error' && <ErrorState error={health.error} onRetry={health.reload} />}
          {health.status === 'success' && (
            <dl className="divide-y divide-border">
              <Row label="Estado">
                <Badge tone="success">{health.data.status}</Badge>
              </Row>
              <Row label="Versión">{health.data.version}</Row>
              <Row label="Entorno">{health.data.env}</Row>
              <Row label="Directorio de datos configurado">{yesNo(health.data.data_dir_configured)}</Row>
              <Row label="Directorio de datos disponible">{yesNo(health.data.data_dir_available)}</Row>
            </dl>
          )}
        </CardBody>
      </Card>
    </>
  )
}
