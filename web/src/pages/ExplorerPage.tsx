import { ChevronLeft, ChevronRight } from 'lucide-react'
import { useState } from 'react'
import { useSearchParams } from 'react-router'
import { RecordLink } from '../components/khipu/RecordLink'
import {
  Button,
  Card,
  EmptyState,
  ErrorState,
  EvidenceTag,
  Input,
  LoadingState,
  Meter,
  PageHeader,
  Select,
} from '../components/ui'
import { api } from '../lib/api'
import { num, pct } from '../lib/format'
import { useAsync } from '../lib/useAsync'

const PAGE = 40

export function ExplorerPage() {
  const [params, setParams] = useSearchParams()
  const q = params.get('q') ?? ''
  const sort = params.get('sort') ?? 'n_cords'
  const order = params.get('order') ?? 'desc'
  const minCords = Number(params.get('min') ?? 0)
  const page = Number(params.get('page') ?? 0)
  const [draft, setDraft] = useState(q)

  const list = useAsync(
    (signal) => api.khipus({ q, sort, order, min_cords: minCords, limit: PAGE, offset: page * PAGE }, { signal }),
    [q, sort, order, minCords, page],
  )

  const update = (patch: Record<string, string>) => {
    const next = new URLSearchParams(params)
    for (const [k, v] of Object.entries(patch)) {
      if (v) next.set(k, v)
      else next.delete(k)
    }
    if (!('page' in patch)) next.delete('page')
    setParams(next, { replace: true })
  }

  return (
    <div className="kv-fade-in">
      <PageHeader title="Explorador de quipus" description="Registros KH de la fuente, con su completitud de datos." />
      <form
        className="mb-4 flex flex-wrap items-center gap-2"
        onSubmit={(e) => {
          e.preventDefault()
          update({ q: draft.trim() })
        }}
      >
        <Input
          aria-label="Buscar"
          placeholder="KH, QU, alias, procedencia, museo…"
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          className="w-72"
        />
        <Select aria-label="Ordenar por" value={sort} onChange={(e) => update({ sort: e.target.value })}>
          <option value="n_cords">Nº de cuerdas</option>
          <option value="kh">Código KH</option>
          <option value="n_groups">Nº de grupos</option>
          <option value="value_completeness">Completitud de valores</option>
          <option value="color_completeness">Completitud de color</option>
        </Select>
        <Select aria-label="Orden" value={order} onChange={(e) => update({ order: e.target.value })}>
          <option value="desc">Descendente</option>
          <option value="asc">Ascendente</option>
        </Select>
        <Select aria-label="Mínimo de cuerdas" value={String(minCords)} onChange={(e) => update({ min: e.target.value === '0' ? '' : e.target.value })}>
          <option value="0">Cualquier tamaño</option>
          <option value="10">≥ 10 cuerdas</option>
          <option value="50">≥ 50 cuerdas</option>
          <option value="100">≥ 100 cuerdas</option>
        </Select>
        <Button type="submit" variant="primary">Buscar</Button>
      </form>

      <Card>
        {list.status === 'loading' && <LoadingState />}
        {list.status === 'error' && <ErrorState error={list.error} onRetry={list.reload} />}
        {list.status === 'success' && list.data.items.length === 0 && (
          <EmptyState title="Sin resultados" description="Prueba con otro término o filtro." />
        )}
        {list.status === 'success' && list.data.items.length > 0 && (
          <>
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead>
                  <tr className="border-b border-border text-left text-xs text-ink-muted">
                    <th className="px-4 py-2.5 font-medium">Registro</th>
                    <th className="px-4 py-2.5 font-medium">Unidad</th>
                    <th className="px-4 py-2.5 font-medium">Procedencia</th>
                    <th className="px-4 py-2.5 text-right font-medium">Cuerdas</th>
                    <th className="px-4 py-2.5 text-right font-medium">Grupos</th>
                    <th className="w-36 px-4 py-2.5 font-medium">Valores</th>
                    <th className="w-36 px-4 py-2.5 font-medium">Color</th>
                    <th className="px-4 py-2.5 font-medium">Calidad</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border">
                  {list.data.items.map((r) => (
                    <tr key={r.kh} className="hover:bg-surface-raised/50">
                      <td className="px-4 py-2"><RecordLink kh={r.kh} alias={r.alias} /></td>
                      <td className="px-4 py-2 font-mono text-xs text-ink-muted">{r.qu}</td>
                      <td className="max-w-[16rem] truncate px-4 py-2 text-ink-muted">{r.provenance ?? '—'}</td>
                      <td className="px-4 py-2 text-right font-mono">{num(r.n_cords)}</td>
                      <td className="px-4 py-2 text-right font-mono">{r.n_groups}</td>
                      <td className="px-4 py-2">
                        <div className="flex items-center gap-2"><Meter value={r.value_completeness} tone="aqua" /><span className="w-9 text-right font-mono text-[11px]">{pct(r.value_completeness)}</span></div>
                      </td>
                      <td className="px-4 py-2">
                        <div className="flex items-center gap-2"><Meter value={r.color_completeness} tone="info" /><span className="w-9 text-right font-mono text-[11px]">{pct(r.color_completeness)}</span></div>
                      </td>
                      <td className="px-4 py-2 text-[11px] text-ink-subtle">
                        {[r.duplicate_ordinals && `${r.duplicate_ordinals} rep.`, r.ordinal_gaps && `${r.ordinal_gaps} huecos`, r.n_incidents && `${r.n_incidents} incid.`]
                          .filter(Boolean)
                          .join(' · ') || '—'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="flex items-center justify-between border-t border-border px-4 py-2.5 text-xs text-ink-muted">
              <span className="flex items-center gap-2">
                {num(list.data.total)} registros <EvidenceTag kind="observed" />
              </span>
              <div className="flex items-center gap-2">
                <Button size="sm" variant="ghost" disabled={page === 0} onClick={() => update({ page: String(page - 1) })} aria-label="Anterior">
                  <ChevronLeft className="size-4" />
                </Button>
                <span className="font-mono">{page + 1} / {Math.max(1, Math.ceil(list.data.total / PAGE))}</span>
                <Button size="sm" variant="ghost" disabled={(page + 1) * PAGE >= list.data.total} onClick={() => update({ page: String(page + 1) })} aria-label="Siguiente">
                  <ChevronRight className="size-4" />
                </Button>
              </div>
            </div>
          </>
        )}
      </Card>
    </div>
  )
}
