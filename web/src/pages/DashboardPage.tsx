import { ArrowRight } from 'lucide-react'
import { Link } from 'react-router'
import { RecordLink } from '../components/khipu/RecordLink'
import { HypothesisVerdict } from '../components/research/HypothesisVerdict'
import {
  BarList,
  Card,
  CardBody,
  CardHeader,
  ErrorState,
  EvidenceTag,
  LoadingState,
  Notice,
  PageHeader,
  Stat,
} from '../components/ui'
import { api } from '../lib/api'
import { num, pct } from '../lib/format'
import { useAsync } from '../lib/useAsync'

const STATUS_LABELS: Record<string, string> = {
  un_codigo: 'Un código',
  varios_codigos: 'Varios códigos',
  sin_registro_color: 'Sin registro de color',
  sin_codigo_completo: 'Sin código completo',
  registros_color_no_aceptados: 'Registros no aceptados',
  suma_de_valores_registrados: 'Suma de nudos registrada',
  sin_nudos_registrados: 'Sin nudos registrados',
  valor_de_nudo_cero_o_no_valido: 'Nudo cero o no válido',
  nudos_fuera_de_tabla_aceptada: 'Nudos fuera de tabla',
}

export function DashboardPage() {
  const corpus = useAsync((signal) => api.corpus({ signal }))
  const exps = useAsync((signal) => api.experiments({ signal }))

  if (corpus.status === 'loading') return <LoadingState label="Cargando corpus…" />
  if (corpus.status === 'error') return <ErrorState error={corpus.error} onRetry={corpus.reload} />
  const c = corpus.data
  const cords = c.counts.cords
  const valued = c.value_status.suma_de_valores_registrados ?? 0

  return (
    <div className="kv-fade-in space-y-6">
      <PageHeader
        title="Panel de investigación"
        description={`Open Khipu Repository ${c.metadata.version_okr ?? ''} · exportación ${c.metadata.version ?? ''}`}
      />
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Stat label="Unidades QU" value={num(c.counts.quipus)} kind="observed" />
        <Stat label="Registros KH con cuerdas" value={num(c.counts.kh_records)} kind="observed" />
        <Stat label="Cuerdas colgantes" value={num(cords)} kind="observed" />
        <Stat
          label="Cuerdas con valor completo"
          value={pct(valued / cords)}
          hint={`${num(valued)} de ${num(cords)}; el resto es NULL, no cero`}
          kind="observed"
        />
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <Card>
          <CardHeader title="Estado de los valores" actions={<EvidenceTag kind="observed" />} />
          <CardBody>
            <BarList
              items={Object.entries(c.value_status)
                .sort((a, b) => b[1] - a[1])
                .map(([k, v]) => ({ label: STATUS_LABELS[k] ?? k, value: v }))}
            />
          </CardBody>
        </Card>
        <Card>
          <CardHeader title="Estado del color" actions={<EvidenceTag kind="observed" />} />
          <CardBody>
            <BarList
              items={Object.entries(c.color_status)
                .sort((a, b) => b[1] - a[1])
                .map(([k, v]) => ({ label: STATUS_LABELS[k] ?? k, value: v }))}
            />
          </CardBody>
        </Card>
        <Card>
          <CardHeader title="Procedencias más frecuentes" description="Registros KH" actions={<EvidenceTag kind="observed" />} />
          <CardBody>
            <BarList items={c.top_provenance.slice(0, 8).map(([k, v]) => ({ label: k, value: v }))} />
          </CardBody>
        </Card>
      </div>

      <HypothesisVerdict compact />

      <Card>
        <CardHeader
          title="Experimentos"
          description="Última conclusión registrada de cada experimento reproducible"
          actions={
            <Link to="/experimentos" className="inline-flex items-center gap-1 text-xs text-info hover:underline">
              Ver todos <ArrowRight className="size-3" />
            </Link>
          }
        />
        <CardBody className="p-0">
          {exps.status === 'loading' && <LoadingState />}
          {exps.status === 'error' && <ErrorState error={exps.error} onRetry={exps.reload} />}
          {exps.status === 'success' && (
            <ul className="divide-y divide-border">
              {exps.data.items.map((e) => (
                <li key={e.id} className="px-5 py-3">
                  <div className="flex items-center justify-between gap-3">
                    <Link to={`/experimentos/${e.id}`} className="text-sm font-medium text-ink hover:text-accent">
                      <span className="mr-2 font-mono text-xs text-ink-subtle">{e.id.slice(0, 3)}</span>
                      {e.title}
                    </Link>
                    <EvidenceTag kind={e.tags.includes('ranking') ? 'model' : e.tags.includes('exploratorio') || e.id.startsWith('E01') ? 'derived' : 'statistical'} />
                  </div>
                  <p className="mt-1 text-xs text-ink-muted">
                    {e.latest?.conclusion ?? 'Sin ejecuciones todavía.'}
                  </p>
                </li>
              ))}
            </ul>
          )}
        </CardBody>
      </Card>

      <div className="grid gap-4 lg:grid-cols-2">
        <Notice tone="info" title="Cómo leer esta plataforma">
          Cada cifra lleva una etiqueta: <strong>Observado</strong> (dataset), <strong>Derivado</strong> (cálculo
          determinista), <strong>Estadístico</strong> (contraste con modelo nulo) o <strong>Hipótesis</strong>
          (depende de un modelo como el de Huánuco). Ninguna coincidencia estadística constituye un desciframiento.
        </Notice>
        <Notice tone="warning" title="Validación del dataset">
          {c.validation.pass} comprobaciones superadas, {c.validation.warn} advertencias (limitaciones conocidas) y{' '}
          {c.validation.fail} fallos. <Link to="/datos" className="text-info hover:underline">Ver detalle</Link>.
          Ejemplo de registro: <RecordLink kh="KH0002" />.
        </Notice>
      </div>
    </div>
  )
}
