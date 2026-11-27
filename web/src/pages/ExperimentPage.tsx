import { Play } from 'lucide-react'
import { useEffect, useState } from 'react'
import { useParams } from 'react-router'
import { RecordLink } from '../components/khipu/RecordLink'
import {
  Button,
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
  Spinner,
} from '../components/ui'
import { api, type Job, type Run } from '../lib/api'
import { fmtValue, pval } from '../lib/format'

const isP = (k: string) => /(^|_)(p|q)_value$|^p_value$|^q_value$/.test(k)
const fmtCell = (k: string, v: unknown) => (isP(k) && typeof v === 'number' ? pval(v) : fmtValue(v))
import { useAsync } from '../lib/useAsync'

function KeyValues({ data }: { data: Record<string, unknown> }) {
  return (
    <dl className="grid grid-cols-[auto_minmax(0,1fr)] gap-x-4 gap-y-1 text-xs">
      {Object.entries(data).map(([k, v]) => (
        <div key={k} className="contents">
          <dt className="whitespace-nowrap text-ink-muted">{k}</dt>
          <dd className="break-all text-right font-mono text-ink">{fmtCell(k, v)}</dd>
        </div>
      ))}
    </dl>
  )
}

function RecordsTable({ rows }: { rows: Record<string, unknown>[] }) {
  if (!rows.length) return <EmptyState title="Sin registros evaluados" />
  const cols = Object.keys(rows[0])
  return (
    <div className="max-h-[420px] overflow-auto">
      <table className="w-full text-xs">
        <thead className="sticky top-0 bg-surface">
          <tr className="border-b border-border text-left text-ink-muted">
            {cols.map((c) => <th key={c} className="px-3 py-2 font-medium">{c}</th>)}
          </tr>
        </thead>
        <tbody className="divide-y divide-border font-mono">
          {rows.slice(0, 200).map((r, i) => (
            <tr key={i}>
              {cols.map((c) => (
                <td key={c} className={`px-3 py-1 ${c === 'q_value' && typeof r[c] === 'number' && (r[c] as number) < 0.05 ? 'text-success' : ''}`}>
                  {c === 'kh' ? <RecordLink kh={String(r[c])} /> : fmtCell(c, r[c])}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function RunView({ run }: { run: Run }) {
  const res = run.result
  const records = (res.records ?? res.top_candidates) as Record<string, unknown>[] | undefined
  const flatRecords = records?.map((r) =>
    'components' in r ? { rank: r.rank, kh: r.kh, adjusted: r.adjusted, coverage: r.coverage } : r,
  )
  return (
    <div className="space-y-4">
      {res.conclusion && (
        <Notice tone="info" title="Conclusión registrada">
          {String(res.conclusion)}
        </Notice>
      )}
      <div className="grid gap-4 lg:grid-cols-2">
        {res.summary && (
          <Card>
            <CardHeader title="Resumen" actions={<EvidenceTag kind="statistical" />} />
            <CardBody><KeyValues data={res.summary} /></CardBody>
          </Card>
        )}
        <Card>
          <CardHeader title="Procedencia del run" description={run.manifest.run_id} />
          <CardBody className="space-y-3">
            <KeyValues data={{ ...run.manifest.provenance, duration_s: run.manifest.duration_s, started_at: run.manifest.started_at }} />
            <div>
              <p className="mb-1 text-[11px] text-ink-subtle">Parámetros</p>
              <KeyValues data={run.manifest.params} />
            </div>
          </CardBody>
        </Card>
      </div>
      {flatRecords && (
        <Card>
          <CardHeader title="Registros" description="Ordenados por p-valor (o puesto). q = Benjamini-Hochberg." />
          <RecordsTable rows={flatRecords} />
        </Card>
      )}
    </div>
  )
}

export function ExperimentPage() {
  const { id = '' } = useParams()
  const detail = useAsync((signal) => api.experiment(id, { signal }), [id])
  const [runId, setRunId] = useState<string | null>(null)
  const run = useAsync(
    (signal) => (runId ? api.experimentRun(id, runId, { signal }) : Promise.resolve(null)),
    [id, runId],
  )
  const [job, setJob] = useState<Job | null>(null)
  const [jobError, setJobError] = useState<Error | null>(null)

  useEffect(() => {
    if (!job || job.status !== 'running') return
    const t = setInterval(() => {
      api.job(job.id).then((j) => {
        setJob(j)
        if (j.status === 'done') {
          setRunId(null)
          detail.reload()
        }
      }).catch(setJobError)
    }, 1500)
    return () => clearInterval(t)
  }, [job, detail])

  if (detail.status === 'loading') return <LoadingState />
  if (detail.status === 'error') return <ErrorState error={detail.error} onRetry={detail.reload} />
  const { spec, runs, latest } = detail.data
  const shown = runId && run.status === 'success' && run.data ? run.data : latest

  return (
    <div className="kv-fade-in space-y-5">
      <PageHeader
        title={spec.title}
        description={spec.id}
        actions={
          <Button
            variant="primary"
            size="sm"
            disabled={job?.status === 'running'}
            onClick={() => {
              setJobError(null)
              api.runExperiment(id).then(setJob).catch(setJobError)
            }}
          >
            {job?.status === 'running' ? <Spinner /> : <Play className="size-3.5" />} Ejecutar
          </Button>
        }
      />
      {job?.status === 'running' && <Notice tone="info">Ejecutando… algunos experimentos tardan varios minutos.</Notice>}
      {job?.status === 'error' && <Notice tone="danger" title="Error al ejecutar">{job.error}</Notice>}
      {jobError && <ErrorState error={jobError} />}
      <div className="grid gap-3 md:grid-cols-3">
        {[
          ['Pregunta', spec.question],
          ['Hipótesis', spec.hypothesis],
          ['Modelo nulo', spec.null_model],
        ].map(([k, v]) => (
          <Card key={k}><CardBody><p className="mb-1 text-[11px] uppercase tracking-wider text-ink-subtle">{k}</p><p className="text-sm text-gb-fg2">{v}</p></CardBody></Card>
        ))}
      </div>
      {runs.length > 1 && (
        <div className="flex items-center gap-2 text-xs text-ink-muted">
          Run:
          <Select aria-label="Run" value={runId ?? runs[0].run_id} onChange={(e) => setRunId(e.target.value === runs[0].run_id ? null : e.target.value)} className="h-8 font-mono text-xs">
            {runs.map((r) => <option key={r.run_id} value={r.run_id}>{r.run_id}</option>)}
          </Select>
          <span>{runs.length} ejecuciones</span>
        </div>
      )}
      {shown ? <RunView run={shown} /> : <Card><CardBody><EmptyState title="Sin ejecuciones" description="Pulsa «Ejecutar» o usa `make experiments`." /></CardBody></Card>}
    </div>
  )
}
