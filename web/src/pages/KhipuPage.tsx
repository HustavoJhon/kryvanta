import { GitCompareArrows } from 'lucide-react'
import { lazy, Suspense, useMemo, useState } from 'react'
import { Link, useParams, useSearchParams } from 'react-router'
import { KhipuStrip, StripLegend, type PositionMode } from '../components/khipu/KhipuStrip'
import { RecordLink } from '../components/khipu/RecordLink'
import {
  Badge,
  Button,
  Card,
  CardBody,
  CardHeader,
  EmptyState,
  ErrorState,
  EvidenceTag,
  LoadingState,
  Meter,
  Notice,
  PageHeader,
  Select,
  Stat,
  Tabs,
} from '../components/ui'
import { api, type CordRow, type KhipuDetail, type Knot } from '../lib/api'
import { fmtValue, num, pct, pval } from '../lib/format'
import { useAsync } from '../lib/useAsync'

const Khipu3D = lazy(() => import('../components/khipu/Khipu3D'))

type Tab = 'strip' | '3d' | 'table' | 'patterns' | 'similar' | 'ranking'

function CordInspector({ cord, knots }: { cord: CordRow | null; knots?: Knot[] }) {
  if (!cord) return <p className="text-xs text-ink-subtle">Pasa el cursor o haz clic sobre una cuerda.</p>
  const rows: [string, React.ReactNode][] = [
    ['Índice en secuencia', cord.index + 1],
    ['Ordinal observado', cord.ordinal ?? '—'],
    ['Posición física (cm)', cord.attach_cm ?? '—'],
    ['Longitud (cm)', cord.length_cm ?? '—'],
    ['Grupo validado', cord.group_index === null ? 'sin grupo' : `G${cord.group_index + 1}`],
    ['Color (verbatim)', <span key="color" className="font-mono">{cord.color ?? '—'}</span>],
    ['Estado del color', cord.color_status],
    ['Valor', cord.value === null ? <span key="value" title="NULL, no cero">∅ no derivable</span> : num(cord.value)],
    ['Estado del valor', cord.value_status],
    ['Nudos', cord.n_knots],
  ]
  return (
    <div className="space-y-3">
      <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-xs">
        {rows.map(([k, v]) => (
          <div key={k} className="contents">
            <dt className="text-ink-subtle">{k}</dt>
            <dd className="text-ink">{v}</dd>
          </div>
        ))}
      </dl>
      <div className="flex flex-wrap gap-1">
        {cord.is_compound && <Badge tone="info">color compuesto</Badge>}
        {cord.color_intervals.length > 1 && <Badge tone="info">{cord.color_intervals.length} intervalos</Badge>}
        {cord.is_sum_cord && <Badge tone="accent">cuerda suma</Badge>}
        {cord.is_group_sum && <Badge tone="accent">total de grupo</Badge>}
        {cord.incidents.map((i) => (
          <Badge key={i} tone="warning">{i}</Badge>
        ))}
      </div>
      {knots && knots.length > 0 && (
        <div>
          <p className="mb-1 text-[11px] text-ink-subtle">Nudos observados</p>
          <ul className="space-y-0.5 font-mono text-[11px] text-gb-fg3">
            {knots.map((k, i) => (
              <li key={i}>
                {k.type ?? '?'} · valor {k.value ?? '—'} · vueltas {k.turns ?? '—'} · {k.cluster_start_cm ?? '—'} cm
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  )
}

function Overview({ d }: { d: KhipuDetail }) {
  const vp = d.value_profile
  const cp = d.color_profile
  return (
    <div className="grid grid-cols-2 gap-3 lg:grid-cols-6">
      <Stat label="Cuerdas" value={num(d.meta.n_cords)} kind="observed" />
      <Stat label="Grupos validados" value={d.meta.n_groups} kind="observed" />
      <Stat label="Valores completos" value={pct(d.meta.value_completeness)} kind="observed" />
      <Stat label="Suma de valores" value={num(vp.total)} hint="sólo valores completos" kind="derived" />
      <Stat label="Colores distintos" value={cp.n_distinct} hint={`entropía norm. ${num(cp.entropy_norm)}`} kind="derived" />
      <Stat
        label="Ordinal vs. físico"
        value={d.position.spearman_rho === null ? '—' : num(d.position.spearman_rho)}
        hint={d.position.zero_share !== null ? `${pct(d.position.zero_share)} posiciones = 0 cm` : undefined}
        kind="derived"
      />
    </div>
  )
}

function PatternsTab({ kh, d }: { kh: string; d: KhipuDetail }) {
  const p = useAsync((signal) => api.patterns(kh, { signal }), [kh])
  if (p.status === 'loading') return <LoadingState />
  if (p.status === 'error') return <ErrorState error={p.error} onRetry={p.reload} />
  const pat = p.data
  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <Notice tone="info" title="Patrones descriptivos">{pat.note}</Notice>
      <Card>
        <CardHeader title="Periodicidad de color" actions={<EvidenceTag kind="derived" />} />
        <CardBody className="text-sm">
          {pat.period ? (
            <p>
              Mejor periodo <span className="font-mono text-accent">{pat.period.period}</span>: el{' '}
              {pct(pat.period.score)} de {pat.period.pairs} pares (i, i+{pat.period.period}) comparten color.
            </p>
          ) : (
            <p className="text-ink-muted">Sin periodo evaluable (un solo color o pocos pares).</p>
          )}
        </CardBody>
      </Card>
      <Card>
        <CardHeader title="Motivos de color repetidos" description="n-gramas sin solapamiento, ≥ 2 apariciones" actions={<EvidenceTag kind="derived" />} />
        <CardBody>
          {pat.motifs.length === 0 ? (
            <EmptyState title="Sin motivos repetidos" />
          ) : (
            <ul className="space-y-1 text-xs">
              {pat.motifs.slice(0, 15).map((m) => (
                <li key={m.motif.join('|') + m.count} className="flex justify-between gap-3">
                  <span className="font-mono text-gb-fg2">{m.motif.join(' → ')}</span>
                  <span className="font-mono text-ink-muted">×{m.count}</span>
                </li>
              ))}
            </ul>
          )}
        </CardBody>
      </Card>
      <Card>
        <CardHeader title="Estructura aritmética" actions={<EvidenceTag kind="derived" />} />
        <CardBody className="space-y-2 text-sm">
          <p>
            <span className="font-mono text-accent">{pat.sum_cords.length}</span> cuerdas igualan la suma de un bloque
            contiguo adyacente; <span className="font-mono text-gb-purple">{pat.group_sum_cords.length}</span> igualan el
            total de otro grupo.
          </p>
          <p>
            Grupos repetidos: {pat.repeated_groups.filter((r) => r.kind === 'color').length} pares en color,{' '}
            {pat.repeated_groups.filter((r) => r.kind === 'value').length} pares en valor.
          </p>
          <p className="text-xs text-ink-subtle">
            Coincidencias sin contraste. La significación frente al azar se evalúa en los experimentos E02 y E04.
            Tamaños de grupo: {d.group_structure.sizes.join(', ') || '—'}.
          </p>
        </CardBody>
      </Card>
    </div>
  )
}

function SimilarTab({ kh }: { kh: string }) {
  const s = useAsync((signal) => api.similar(kh, 8, { signal }), [kh])
  if (s.status === 'loading') return <LoadingState label="Calculando similitud…" />
  if (s.status === 'error') return <ErrorState error={s.error} onRetry={s.reload} />
  return (
    <Card>
      <CardHeader
        title="Registros estructuralmente similares"
        description="Similitud combinada por componentes; no implica relación histórica."
        actions={<EvidenceTag kind="derived" />}
      />
      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-border text-left text-xs text-ink-muted">
              <th className="px-4 py-2 font-medium">Registro</th>
              <th className="px-4 py-2 font-medium">Procedencia</th>
              <th className="px-4 py-2 font-medium">Combinada</th>
              <th className="px-4 py-2 font-medium">Estructura</th>
              <th className="px-4 py-2 font-medium">Secuencia de color</th>
              <th className="px-4 py-2 font-medium">Valores comunes</th>
              <th className="px-4 py-2 font-medium">Forma de grupos</th>
              <th className="px-4 py-2" />
            </tr>
          </thead>
          <tbody className="divide-y divide-border">
            {s.data.items.map((it) => (
              <tr key={it.b}>
                <td className="px-4 py-2"><RecordLink kh={it.b} alias={it.meta.alias} /></td>
                <td className="max-w-[12rem] truncate px-4 py-2 text-ink-muted">{it.meta.provenance ?? '—'}</td>
                <td className="px-4 py-2 font-mono text-accent">{num(it.combined, 3)}</td>
                {(['structure', 'color_sequence', 'value_overlap', 'group_shape'] as const).map((k) => (
                  <td key={k} className="px-4 py-2">
                    <div className="flex items-center gap-2">
                      <Meter value={it.components[k]} tone="info" className="w-16" />
                      <span className="font-mono text-[11px]">{num(it.components[k], 2)}</span>
                    </div>
                  </td>
                ))}
                <td className="px-4 py-2">
                  <Link to={`/comparar?a=${kh}&b=${it.b}`} className="text-xs text-info hover:underline">Comparar</Link>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </Card>
  )
}

function RankingTab({ kh }: { kh: string }) {
  const r = useAsync((signal) => api.rankingEntry(kh, { signal }), [kh])
  if (r.status === 'loading') return <LoadingState label="Calculando ranking (la primera vez tarda unos minutos; se actualiza solo)…" />
  if (r.status === 'error') return <ErrorState error={r.error} onRetry={r.reload} />
  const c = r.data.candidate
  if (!c)
    return (
      <EmptyState
        title="No elegible para el ranking"
        description={r.data.ineligible?.reasons.join('; ') ?? 'Sin datos suficientes.'}
      />
    )
  return (
    <div className="space-y-4">
      <Notice title="Hipótesis, no identificación">
        Puesto {c.rank} de {r.data.total}. La puntuación mide la presencia de la estructura de bloques confirmada por las
        bases, con partes interpretativas (proximidad, pesos).
      </Notice>
      <Card>
        <CardHeader title="Por qué ocupa este puesto" actions={<EvidenceTag kind="model" />} />
        <CardBody>
          <ul className="space-y-1.5 text-xs text-gb-fg2">
            {c.explanation.map((l) => <li key={l}>{l}</li>)}
          </ul>
          <p className="mt-3 text-xs text-ink-muted">
            Puntuación {num(c.score, 3)} × cobertura {pct(c.coverage)} = <span className="font-mono text-accent">{num(c.adjusted, 3)}</span>
            {' '}· percentil {pct(c.percentile)}
          </p>
          {c.components.filter((x) => x.p_value !== null).map((x) => (
            <p key={x.id} className="mt-1 text-xs text-ink-muted">
              {x.label}: p = {pval(x.p_value)}, q (FDR) = {pval(x.q_value)} <EvidenceTag kind="statistical" />
            </p>
          ))}
        </CardBody>
      </Card>
      {c.caveats.length > 0 && (
        <Notice tone="warning" title="Limitaciones">
          <ul className="list-disc pl-4">{c.caveats.map((x) => <li key={x}>{x}</li>)}</ul>
        </Notice>
      )}
    </div>
  )
}

function CordTable({ cords, onSelect }: { cords: CordRow[]; onSelect: (i: number) => void }) {
  return (
    <div className="max-h-[520px] overflow-auto rounded-md border border-border">
      <table className="w-full text-xs">
        <thead className="sticky top-0 bg-surface">
          <tr className="border-b border-border text-left text-ink-muted">
            {['#', 'Ordinal', 'cm', 'Long.', 'Grupo', 'Color', 'Estado color', 'Valor', 'Estado valor', 'Nudos', 'Incid.'].map((h) => (
              <th key={h} className="px-2 py-2 font-medium">{h}</th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-border font-mono">
          {cords.map((c) => (
            <tr key={c.uid} onClick={() => onSelect(c.index)} className="cursor-pointer hover:bg-surface-raised/50">
              <td className="px-2 py-1 text-ink-subtle">{c.index + 1}</td>
              <td className="px-2 py-1">{c.ordinal ?? '—'}</td>
              <td className="px-2 py-1">{fmtValue(c.attach_cm)}</td>
              <td className="px-2 py-1">{fmtValue(c.length_cm)}</td>
              <td className="px-2 py-1">{c.group_index === null ? '—' : `G${c.group_index + 1}`}</td>
              <td className="px-2 py-1 text-gb-fg2">{c.color ?? '—'}</td>
              <td className="px-2 py-1 font-sans text-ink-muted">{c.color_status}</td>
              <td className={c.value === null ? 'px-2 py-1 text-ink-subtle' : 'px-2 py-1 text-ink'}>{c.value ?? '∅'}</td>
              <td className="px-2 py-1 font-sans text-ink-muted">{c.value_status}</td>
              <td className="px-2 py-1">{c.n_knots}</td>
              <td className="px-2 py-1 text-warning">{c.incidents.join(', ')}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

export function KhipuPage() {
  const { kh = '' } = useParams()
  const detail = useAsync((signal) => api.khipu(kh, { signal }), [kh])
  const knots = useAsync((signal) => api.knots(kh, { signal }), [kh])
  const [params, setParams] = useSearchParams()
  const TABS: Tab[] = ['strip', '3d', 'table', 'patterns', 'similar', 'ranking']
  const tab: Tab = TABS.includes(params.get('tab') as Tab) ? (params.get('tab') as Tab) : 'strip'
  const setTab = (t: Tab) => setParams(t === 'strip' ? {} : { tab: t }, { replace: true })
  const [sel, setSel] = useState<number | null>(null)
  const [spacing, setSpacing] = useState(14)
  const [mode, setMode] = useState<PositionMode>('ordinal')

  const physicalAvailable = useMemo(() => {
    if (detail.status !== 'success') return false
    const vals = detail.data.cords.map((c) => c.attach_cm).filter((x) => x !== null)
    return new Set(vals).size > 1
  }, [detail])

  if (detail.status === 'loading') return <LoadingState label={`Cargando ${kh}…`} />
  if (detail.status === 'error') return <ErrorState error={detail.error} onRetry={detail.reload} />
  const d = detail.data
  const m = d.meta
  const knotMap = knots.status === 'success' ? knots.data.knots : undefined
  const selCord = sel !== null ? d.cords[sel] ?? null : null

  return (
    <div className="kv-fade-in space-y-5">
      <PageHeader
        title={
          <span className="flex items-center gap-3">
            <span className="font-mono">{m.kh}</span>
            {m.alias && <Badge tone="neutral">{m.alias}</Badge>}
          </span>
        }
        description={`${m.qu} · ${m.provenance ?? 'procedencia desconocida'} · ${m.museum ?? 'museo no registrado'} · fuente ${m.source}`}
        actions={
          <Link to={`/comparar?a=${m.kh}`}>
            <Button size="sm"><GitCompareArrows className="size-3.5" /> Comparar</Button>
          </Link>
        }
      />
      <Overview d={d} />
      {(m.duplicate_ordinals > 0 || m.ordinal_gaps > 0 || m.n_incidents > 0 || m.partition.includes('+')) && (
        <Notice title="Limitaciones de este registro">
          {[
            m.duplicate_ordinals > 0 && `${m.duplicate_ordinals} ordinales repetidos`,
            m.ordinal_gaps > 0 && `${m.ordinal_gaps} huecos de ordinal`,
            m.n_incidents > 0 && `${m.n_incidents} cuerdas con incidencias técnicas`,
            m.partition.includes('+') && `la unidad ${m.qu} agrupa varias fichas (${m.partition}); no hay orden físico único entre ellas`,
          ]
            .filter(Boolean)
            .join(' · ')}
          .
        </Notice>
      )}
      <Tabs<Tab>
        value={tab}
        onChange={setTab}
        tabs={[
          { id: 'strip', label: 'Cuerdas 2D' },
          { id: '3d', label: 'Vista 3D' },
          { id: 'table', label: 'Tabla' },
          { id: 'patterns', label: 'Patrones' },
          { id: 'similar', label: 'Similares' },
          { id: 'ranking', label: 'Ranking' },
        ]}
      />
      {tab === 'strip' && (
        <div className="grid gap-4 xl:grid-cols-[1fr_300px]">
          <div className="min-w-0 space-y-3">
            <div className="flex flex-wrap items-center gap-3 text-xs text-ink-muted">
              <label className="flex items-center gap-2">
                Separación
                <input type="range" min={6} max={28} value={spacing} onChange={(e) => setSpacing(Number(e.target.value))} />
              </label>
              <Select aria-label="Posición" value={mode} onChange={(e) => setMode(e.target.value as PositionMode)} className="h-8 text-xs">
                <option value="ordinal">Orden ordinal observado</option>
                <option value="physical" disabled={!physicalAvailable}>
                  Posición física (cm){physicalAvailable ? '' : ' — no disponible'}
                </option>
              </Select>
              <EvidenceTag kind="observed" />
            </div>
            <KhipuStrip cords={d.cords} knots={knotMap} selected={sel} onSelect={setSel} spacing={spacing} mode={mode} />
            <StripLegend />
          </div>
          <Card className="h-fit">
            <CardHeader title="Cuerda seleccionada" actions={<EvidenceTag kind="observed" />} />
            <CardBody>
              <CordInspector cord={selCord} knots={selCord ? knotMap?.[selCord.uid] : undefined} />
            </CardBody>
          </Card>
        </div>
      )}
      {tab === '3d' && (
        <div className="space-y-2">
          <Suspense fallback={<LoadingState label="Cargando motor 3D…" />}>
            <Khipu3D cords={d.cords} knots={knotMap} selected={sel} onSelect={setSel} />
          </Suspense>
          <p className="text-xs text-ink-subtle">
            Vista esquemática: arrastra para rotar, rueda para acercar. La caída de las cuerdas es ilustrativa; las
            longitudes y posiciones de nudos son las observadas. {selCord && `Seleccionada: cuerda ${selCord.index + 1}.`}
          </p>
        </div>
      )}
      {tab === 'table' && <CordTable cords={d.cords} onSelect={(i) => { setSel(i); setTab('strip') }} />}
      {tab === 'patterns' && <PatternsTab kh={kh} d={d} />}
      {tab === 'similar' && <SimilarTab kh={kh} />}
      {tab === 'ranking' && <RankingTab kh={kh} />}
    </div>
  )
}
