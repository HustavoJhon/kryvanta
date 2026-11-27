import { Badge, Card, CardBody, CardHeader, ErrorState, EvidenceTag, LoadingState, Notice, PageHeader } from '../components/ui'
import { api } from '../lib/api'
import { fmtValue } from '../lib/format'
import { useAsync } from '../lib/useAsync'

export function DataPage() {
  const corpus = useAsync((signal) => api.corpus({ signal }))
  const val = useAsync((signal) => api.validation({ signal }))
  return (
    <div className="kv-fade-in space-y-5">
      <PageHeader title="Datos" description="Fuente, licencia y validación del dataset frente a sus garantías documentadas." />
      {corpus.status === 'success' && (
        <div className="grid gap-4 lg:grid-cols-2">
          <Card>
            <CardHeader title="Fuente y atribución" actions={<EvidenceTag kind="observed" />} />
            <CardBody className="space-y-1.5 text-xs">
              {Object.entries(corpus.data.metadata).map(([k, v]) => (
                <p key={k}><span className="text-ink-subtle">{k}:</span> <span className="text-gb-fg2">{v ?? '—'}</span></p>
              ))}
              <p><span className="text-ink-subtle">sha256:</span> <span className="font-mono text-gb-fg3">{corpus.data.provenance.dataset_sha256}</span></p>
            </CardBody>
          </Card>
          <Card>
            <CardHeader title="Licencia de las mediciones" />
            <CardBody><pre className="whitespace-pre-wrap font-mono text-[10px] text-ink-muted">{corpus.data.license}</pre></CardBody>
          </Card>
        </div>
      )}
      <Notice tone="warning" title="Uso de los datos">
        El dataset no se incluye en el repositorio ni se redistribuye. Cada instalación apunta a su propia copia mediante
        KRYVANTA_DATA_DIR y la abre en modo de sólo lectura e inmutable.
      </Notice>
      <Card>
        <CardHeader title="Comprobaciones de validación" />
        {val.status === 'loading' && <LoadingState />}
        {val.status === 'error' && <ErrorState error={val.error} onRetry={val.reload} />}
        {val.status === 'success' && (
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="border-b border-border text-left text-ink-muted">
                  <th className="px-4 py-2 font-medium">Estado</th>
                  <th className="px-4 py-2 font-medium">Comprobación</th>
                  <th className="px-4 py-2 text-right font-medium">Observado</th>
                  <th className="px-4 py-2 text-right font-medium">Esperado</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {val.data.checks.map((c) => (
                  <tr key={c.id}>
                    <td className="px-4 py-1.5"><Badge tone={c.status === 'pass' ? 'success' : c.status === 'warn' ? 'warning' : 'danger'}>{c.status}</Badge></td>
                    <td className="px-4 py-1.5"><span className="text-ink">{c.description}</span> <span className="font-mono text-ink-subtle">{c.id}</span></td>
                    <td className="px-4 py-1.5 text-right font-mono">{fmtValue(c.observed)}</td>
                    <td className="px-4 py-1.5 text-right font-mono text-ink-subtle">{fmtValue(c.expected)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  )
}
