import { ChevronDown, ChevronRight } from 'lucide-react'
import { Fragment, useState } from 'react'
import { RecordLink } from '../components/khipu/RecordLink'
import {
  Badge,
  Card,
  CardBody,
  CardHeader,
  ErrorState,
  EvidenceTag,
  LoadingState,
  Meter,
  Notice,
  PageHeader,
} from '../components/ui'
import { api, type Candidate } from '../lib/api'
import { num, pct, pval } from '../lib/format'
import { useAsync } from '../lib/useAsync'

function ComponentBars({ c }: { c: Candidate }) {
  return (
    <div className="flex items-end gap-0.5" title="Contribución de cada expectativa">
      {c.components.map((x) => (
        <div key={x.id} className="w-3 rounded-sm bg-gb-bg2" style={{ height: 22 }}>
          <div
            className={x.score === null ? 'h-full rounded-sm bg-gb-bg3/40' : 'rounded-sm bg-gb-orange'}
            style={{ height: x.score === null ? '100%' : `${(x.score ?? 0) * 100}%`, marginTop: x.score === null ? 0 : `${(1 - (x.score ?? 0)) * 22}px` }}
          />
        </div>
      ))}
    </div>
  )
}

export function RankingPage() {
  const model = useAsync((signal) => api.models({ signal }))
  const ranking = useAsync((signal) => api.ranking({ limit: 100 }, { signal }))
  const [open, setOpen] = useState<string | null>(null)
  const m = model.status === 'success' ? model.data.items.find((x) => x.id === 'huanuco') : undefined

  return (
    <div className="kv-fade-in space-y-5">
      <PageHeader title="Ranking de candidatos" description={m?.name ?? 'Modelo de referencia'} />
      {ranking.status === 'success' && (
        <Notice title={`Modelo ${ranking.data.model_status} · v${ranking.data.model_version}`}>
          {ranking.data.disclaimer} {m?.verification_note}
        </Notice>
      )}
      {m && (
        <Card>
          <CardHeader title="Expectativas del modelo" description={m.summary} actions={<EvidenceTag kind="model" />} />
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="border-b border-border text-left text-ink-muted">
                  <th className="px-4 py-2 font-medium">Expectativa</th>
                  <th className="px-4 py-2 font-medium">Peso</th>
                  <th className="px-4 py-2 font-medium">Justificación</th>
                  <th className="px-4 py-2 font-medium">Fuente</th>
                  <th className="px-4 py-2 font-medium">Verificación</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {m.expectations.map((e) => (
                  <tr key={e.id}>
                    <td className="px-4 py-2 text-ink">{e.label}</td>
                    <td className="px-4 py-2 font-mono">{e.weight}</td>
                    <td className="px-4 py-2 text-ink-muted">{e.rationale}</td>
                    <td className="px-4 py-2 font-mono text-ink-subtle">{e.source}</td>
                    <td className="px-4 py-2">
                      <Badge tone={e.verification === 'unverified' ? 'warning' : 'success'}>
                        {e.verification === 'unverified' ? 'sin verificar' : 'concepto documentado'}
                      </Badge>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}
      <Card>
        <CardHeader
          title="Candidatos"
          description={ranking.status === 'success' ? `${ranking.data.total} registros elegibles · ${ranking.data.n_ineligible} excluidos por datos insuficientes` : undefined}
          actions={<EvidenceTag kind="model" />}
        />
        {ranking.status === 'loading' && <LoadingState label="Calculando ranking (la primera vez puede tardar ~1 min)…" />}
        {ranking.status === 'error' && <ErrorState error={ranking.error} onRetry={ranking.reload} />}
        {ranking.status === 'success' && (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-border text-left text-xs text-ink-muted">
                  <th className="w-8 px-3 py-2" />
                  <th className="px-3 py-2 font-medium">#</th>
                  <th className="px-3 py-2 font-medium">Registro</th>
                  <th className="px-3 py-2 font-medium">Procedencia</th>
                  <th className="px-3 py-2 font-medium">Componentes</th>
                  <th className="w-40 px-3 py-2 font-medium">Ajustada</th>
                  <th className="px-3 py-2 text-right font-medium">Cobertura</th>
                  <th className="px-3 py-2 text-right font-medium">q sumas</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {ranking.data.candidates.map((c) => {
                  const summ = c.components.find((x) => x.id === 'summation')
                  const isOpen = open === c.kh
                  return (
                    <Fragment key={c.kh}>
                      <tr className="cursor-pointer hover:bg-surface-raised/50" onClick={() => setOpen(isOpen ? null : c.kh)}>
                        <td className="px-3 py-2 text-ink-subtle">{isOpen ? <ChevronDown className="size-4" /> : <ChevronRight className="size-4" />}</td>
                        <td className="px-3 py-2 font-mono text-ink-muted">{c.rank}</td>
                        <td className="px-3 py-2" onClick={(e) => e.stopPropagation()}><RecordLink kh={c.kh} alias={c.alias} /></td>
                        <td className="max-w-[14rem] truncate px-3 py-2 text-ink-muted">{c.provenance ?? '—'}</td>
                        <td className="px-3 py-2"><ComponentBars c={c} /></td>
                        <td className="px-3 py-2"><div className="flex items-center gap-2"><Meter value={c.adjusted} tone="warning" /><span className="font-mono text-xs">{num(c.adjusted, 3)}</span></div></td>
                        <td className="px-3 py-2 text-right font-mono text-xs">{pct(c.coverage)}</td>
                        <td className={`px-3 py-2 text-right font-mono text-xs ${summ?.q_value !== null && (summ?.q_value ?? 1) < 0.05 ? 'text-success' : 'text-ink-subtle'}`}>{pval(summ?.q_value)}</td>
                      </tr>
                      {isOpen && (
                        <tr className="bg-surface-raised/30">
                          <td />
                          <td colSpan={7} className="px-3 py-3">
                            <ul className="space-y-1 text-xs text-gb-fg2">{c.explanation.map((l) => <li key={l}>{l}</li>)}</ul>
                            {c.caveats.length > 0 && <p className="mt-2 text-[11px] text-warning">{c.caveats.join(' ')}</p>}
                          </td>
                        </tr>
                      )}
                    </Fragment>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}
      </Card>
      {m && (
        <Card>
          <CardHeader title="Fuentes citadas por el modelo" />
          <CardBody>
            <ul className="space-y-2 text-xs text-ink-muted">
              {m.sources.map((s) => (
                <li key={s.id}><span className="font-mono text-ink-subtle">[{s.id}]</span> {s.citation} <span className="text-ink-subtle">— {s.note}</span></li>
              ))}
            </ul>
          </CardBody>
        </Card>
      )}
    </div>
  )
}
