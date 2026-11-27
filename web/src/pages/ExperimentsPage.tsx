import { Link } from 'react-router'
import { Badge, Card, CardBody, ErrorState, EvidenceTag, LoadingState, PageHeader } from '../components/ui'
import { api } from '../lib/api'
import { useAsync } from '../lib/useAsync'

export function ExperimentsPage() {
  const cat = useAsync((signal) => api.experiments({ signal }))
  return (
    <div className="kv-fade-in">
      <PageHeader
        title="Experimentos"
        description="Cada experimento declara su pregunta, hipótesis y modelo nulo, y guarda parámetros, semilla y huella del dataset."
      />
      {cat.status === 'loading' && <LoadingState />}
      {cat.status === 'error' && <ErrorState error={cat.error} onRetry={cat.reload} />}
      {cat.status === 'success' && (
        <div className="grid gap-4 md:grid-cols-2">
          {cat.data.items.map((e) => (
            <Link key={e.id} to={`/experimentos/${e.id}`} className="group">
              <Card className="h-full transition-colors group-hover:border-border-strong">
                <CardBody className="space-y-2">
                  <div className="flex items-start justify-between gap-2">
                    <div>
                      <p className="font-mono text-[11px] text-ink-subtle">{e.id}</p>
                      <h3 className="text-sm font-semibold text-ink group-hover:text-accent">{e.title}</h3>
                    </div>
                    <Badge tone={e.n_runs ? 'success' : 'neutral'}>{e.n_runs} runs</Badge>
                  </div>
                  <p className="text-xs text-ink-muted">{e.question}</p>
                  <p className="text-xs text-gb-fg3">{e.latest?.conclusion ?? 'Sin ejecuciones todavía.'}</p>
                  <div className="flex flex-wrap gap-1 pt-1">
                    {e.tags.map((t) => <Badge key={t}>{t}</Badge>)}
                    <EvidenceTag kind={e.tags.includes('ranking') ? 'model' : 'statistical'} />
                  </div>
                </CardBody>
              </Card>
            </Link>
          ))}
        </div>
      )}
    </div>
  )
}
