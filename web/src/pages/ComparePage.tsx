import { useState } from 'react'
import { useSearchParams } from 'react-router'
import { KhipuStrip } from '../components/khipu/KhipuStrip'
import { RecordLink } from '../components/khipu/RecordLink'
import {
  Button,
  Card,
  CardBody,
  CardHeader,
  EmptyState,
  ErrorState,
  EvidenceTag,
  Input,
  LoadingState,
  Meter,
  Notice,
  PageHeader,
} from '../components/ui'
import { api } from '../lib/api'
import { num } from '../lib/format'
import { FEATURE_LABELS } from '../lib/labels'
import { useAsync } from '../lib/useAsync'

const COMPONENT_LABELS: Record<string, string> = {
  structure: 'Rasgos estructurales',
  color_sequence: 'Secuencia de color',
  value_overlap: 'Valores en común (Jaccard)',
  group_shape: 'Forma de los grupos',
}

function Result({ a, b }: { a: string; b: string }) {
  const r = useAsync((signal) => api.compare(a, b, { signal }), [a, b])
  if (r.status === 'loading') return <LoadingState label="Comparando…" />
  if (r.status === 'error') return <ErrorState error={r.error} onRetry={r.reload} />
  const d = r.data
  const s = d.similarity
  return (
    <div className="kv-fade-in space-y-4">
      <div className="grid gap-4 lg:grid-cols-[320px_1fr]">
        <Card>
          <CardHeader title="Similitud combinada" actions={<EvidenceTag kind="derived" />} />
          <CardBody className="space-y-3">
            <p className="font-mono text-4xl text-accent">{num(s.combined, 3)}</p>
            {Object.entries(s.components).map(([k, v]) => (
              <div key={k}>
                <div className="mb-1 flex justify-between text-xs">
                  <span className="text-ink-muted">{COMPONENT_LABELS[k] ?? k}</span>
                  <span className="font-mono">{v === null ? 'n/d' : num(v, 3)} <span className="text-ink-subtle">· peso {num(s.weights[k] ?? 0, 2)}</span></span>
                </div>
                <Meter value={v} tone="info" />
              </div>
            ))}
            {s.notes.length > 0 && <ul className="list-disc pl-4 text-[11px] text-ink-subtle">{s.notes.map((n) => <li key={n}>{n}</li>)}</ul>}
          </CardBody>
        </Card>
        <Card>
          <CardHeader title="Rasgos lado a lado" actions={<EvidenceTag kind="derived" />} />
          <div className="overflow-x-auto">
            <table className="w-full text-xs">
              <thead>
                <tr className="border-b border-border text-left text-ink-muted">
                  <th className="px-4 py-2 font-medium">Rasgo</th>
                  <th className="px-4 py-2 text-right font-medium"><RecordLink kh={a} /></th>
                  <th className="px-4 py-2 text-right font-medium"><RecordLink kh={b} /></th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {Object.keys(d.feature_docs).map((f) => (
                  <tr key={f} title={d.feature_docs[f]}>
                    <td className="px-4 py-1.5 text-ink-muted">{FEATURE_LABELS[f] ?? d.feature_docs[f]}</td>
                    <td className="px-4 py-1.5 text-right font-mono">{num(d.a.features[f], 3)}</td>
                    <td className="px-4 py-1.5 text-right font-mono">{num(d.b.features[f], 3)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      </div>
      <Card>
        <CardHeader title="Valores presentes en ambos" description={`${d.shared_values.length} valores exactos compartidos`} actions={<EvidenceTag kind="observed" />} />
        <CardBody>
          {d.shared_values.length ? (
            <p className="font-mono text-xs leading-relaxed text-gb-fg2">{d.shared_values.slice(0, 200).join(' · ')}</p>
          ) : (
            <p className="text-xs text-ink-muted">Ningún valor completo en común.</p>
          )}
        </CardBody>
      </Card>
      {[d.a, d.b].map((side) => (
        <div key={side.meta.kh} className="space-y-1.5">
          <p className="text-sm">
            <RecordLink kh={side.meta.kh} alias={side.meta.alias} />{' '}
            <span className="text-xs text-ink-subtle">{side.meta.provenance ?? ''} · {side.meta.n_cords} cuerdas</span>
          </p>
          <KhipuStrip cords={side.cords} spacing={Math.max(5, Math.min(12, 1100 / side.cords.length))} compact />
        </div>
      ))}
      <Notice tone="info">La similitud estructural no implica relación histórica, autoría común ni contenido equivalente.</Notice>
    </div>
  )
}

export function ComparePage() {
  const [params, setParams] = useSearchParams()
  const a = params.get('a') ?? ''
  const b = params.get('b') ?? ''
  const [da, setDa] = useState(a)
  const [db, setDb] = useState(b)
  return (
    <div className="kv-fade-in">
      <PageHeader title="Comparador" description="Compara dos registros KH por componentes de similitud documentados." />
      <form
        className="mb-5 flex flex-wrap items-center gap-2"
        onSubmit={(e) => {
          e.preventDefault()
          setParams({ a: da.trim().toUpperCase(), b: db.trim().toUpperCase() })
        }}
      >
        <Input aria-label="Registro A" placeholder="KH0001" value={da} onChange={(e) => setDa(e.target.value)} className="w-36 font-mono" />
        <span className="text-ink-subtle">vs</span>
        <Input aria-label="Registro B" placeholder="KH0002" value={db} onChange={(e) => setDb(e.target.value)} className="w-36 font-mono" />
        <Button type="submit" variant="primary" disabled={!da || !db}>Comparar</Button>
      </form>
      {a && b ? <Result a={a} b={b} /> : (
        <Card><CardBody><EmptyState title="Elige dos registros" description="Escribe dos códigos KH o usa «Comparar» desde la ficha de un quipu." /></CardBody></Card>
      )}
    </div>
  )
}
