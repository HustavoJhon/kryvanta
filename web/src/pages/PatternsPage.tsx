import { useState } from 'react'
import { Link } from 'react-router'
import { RecordLink } from '../components/khipu/RecordLink'
import {
  BarList,
  Card,
  CardBody,
  CardHeader,
  EmptyState,
  ErrorState,
  EvidenceTag,
  LoadingState,
  Notice,
  PageHeader,
  Select,
} from '../components/ui'
import { api } from '../lib/api'
import { codeFill, UNKNOWN_FILL, useColorCatalog } from '../lib/colors'
import { UnknownPatternDef } from '../components/khipu/UnknownPattern'
import { fmtValue, num, pct } from '../lib/format'
import { useAsync } from '../lib/useAsync'

function Swatch({ symbol }: { symbol: string }) {
  const catalog = useColorCatalog()
  const intervals = symbol.split('|').map((s) => s.trim())
  return (
    <span className="inline-flex items-center gap-1.5" title={symbol}>
      <svg width={18} height={14} className="rounded-sm">
        <defs><UnknownPatternDef /></defs>
        {intervals.map((expr, i) => {
          const codes = expr.match(/[A-Za-z0-9]+/g) ?? []
          const h = 14 / intervals.length
          return codes.map((c, j) => (
            <rect key={`${i}-${j}`} x={(j * 18) / codes.length} y={i * h} width={18 / codes.length} height={h} fill={codeFill(c, catalog) ?? UNKNOWN_FILL} />
          ))
        })}
      </svg>
      <span className="font-mono text-xs text-gb-fg2">{symbol}</span>
    </span>
  )
}

function Clusters() {
  const exp = useAsync((signal) => api.experiment('E06_structural_clusters', { signal }))
  if (exp.status === 'loading') return <LoadingState />
  if (exp.status === 'error') return <ErrorState error={exp.error} onRetry={exp.reload} />
  const latest = exp.data.latest
  if (!latest) return <EmptyState title="Experimento E06 sin ejecutar" action={<Link to="/experimentos/E06_structural_clusters" className="text-xs text-info hover:underline">Ejecutar</Link>} />
  const clusters = (latest.result.clusters ?? []) as {
    cluster: number
    size: number
    members: string[]
    median_features: Record<string, number | null>
    top_provenance: [string, number][]
  }[]
  const summary = latest.result.summary as Record<string, unknown>
  return (
    <div className="space-y-3">
      <p className="text-xs text-ink-muted">
        Silueta {fmtValue(summary.silhouette)} frente a {fmtValue(summary.silhouette_null_mean)} con etiquetas permutadas
        (p = {fmtValue(summary.silhouette_p_value)}). {String(latest.result.conclusion ?? '')}
      </p>
      <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
        {clusters.map((c) => (
          <Card key={c.cluster}>
            <CardHeader title={`Agrupación ${c.cluster}`} description={`${c.size} registros`} actions={<EvidenceTag kind="derived" />} />
            <CardBody className="space-y-2 text-xs">
              <p className="text-ink-muted">
                Mediana: {num(Math.pow(10, c.median_features.log_n_cords ?? 0), 0)} cuerdas · {num(c.median_features.n_groups)} grupos ·
                valores {pct(c.median_features.value_completeness)} · múltiplos de 10 {pct(c.median_features.share_multiple_of_10)}
              </p>
              <p className="text-ink-subtle">Procedencias: {c.top_provenance.map(([p, n]) => `${p} (${n})`).join(', ')}</p>
              <p className="flex flex-wrap gap-x-2 gap-y-0.5">
                {c.members.slice(0, 12).map((kh) => <RecordLink key={kh} kh={kh} />)}
                {c.members.length > 12 && <span className="text-ink-subtle">+{c.members.length - 12}</span>}
              </p>
            </CardBody>
          </Card>
        ))}
      </div>
    </div>
  )
}

export function PatternsPage() {
  const [n, setN] = useState(3)
  const motifs = useAsync((signal) => api.motifs(n, 30, { signal }), [n])
  return (
    <div className="kv-fade-in space-y-5">
      <PageHeader title="Explorador de patrones" description="Motivos cromáticos en el corpus y agrupaciones estructurales." />
      <Notice tone="info">
        Los motivos usan el código de color exacto de cada cuerda: <span className="font-mono">AB:W</span> y{' '}
        <span className="font-mono">AB | W</span> son símbolos distintos y nunca se reordenan. Las ventanas que contienen
        una cuerda sin color completo se descartan.
      </Notice>
      <Card>
        <CardHeader
          title="Motivos de color más extendidos"
          description="Número de registros en los que aparece cada secuencia (excluye secuencias de un solo color)"
          actions={
            <div className="flex items-center gap-2">
              <Select aria-label="Longitud del motivo" value={n} onChange={(e) => setN(Number(e.target.value))} className="h-8 text-xs">
                {[2, 3, 4, 5].map((k) => <option key={k} value={k}>{k} cuerdas</option>)}
              </Select>
              <EvidenceTag kind="derived" />
            </div>
          }
        />
        <CardBody>
          {motifs.status === 'loading' && <LoadingState />}
          {motifs.status === 'error' && <ErrorState error={motifs.error} onRetry={motifs.reload} />}
          {motifs.status === 'success' && (
            <div className="grid gap-6 lg:grid-cols-2">
              <ul className="space-y-1.5">
                {motifs.data.items.slice(0, 15).map((m) => (
                  <li key={m.motif.join('>')} className="flex items-center justify-between gap-3">
                    <span className="flex flex-wrap items-center gap-1">
                      {m.motif.map((s, i) => <span key={i} className="flex items-center gap-1">{i > 0 && <span className="text-ink-subtle">→</span>}<Swatch symbol={s} /></span>)}
                    </span>
                    <span className="font-mono text-xs text-ink-muted">{m.n_records} reg. · {m.occurrences}×</span>
                  </li>
                ))}
              </ul>
              <BarList
                items={motifs.data.items.slice(0, 15).map((m) => ({ label: m.motif.join(' → '), value: m.n_records }))}
                format={(v) => `${v} / ${motifs.data.n_records}`}
              />
            </div>
          )}
        </CardBody>
      </Card>
      <section>
        <h2 className="mb-3 text-sm font-semibold text-ink">Agrupaciones estructurales (E06)</h2>
        <Clusters />
      </section>
    </div>
  )
}
