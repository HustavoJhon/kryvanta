import { CircleSlash, CheckCircle2 } from 'lucide-react'
import { Link } from 'react-router'
import { api } from '../../lib/api'
import { fmtValue, pval } from '../../lib/format'
import { useAsync } from '../../lib/useAsync'
import { Card, CardBody, CardHeader, EvidenceTag, LoadingState } from '../ui'

type Summary = Record<string, unknown>

const list = (v: unknown): string[] => (Array.isArray(v) ? v.map(String) : [])
const num = (v: unknown): number | null => (typeof v === 'number' ? v : null)

/**
 * Plain-language verdict on the Huánuco hypothesis, built ONLY from the
 * recorded results of E07 (specificity) and E10 (sensitivity). Shows what the
 * result means and what it does not mean. Never computes or rounds anything new.
 */
export function HypothesisVerdict({ compact = false }: { compact?: boolean }) {
  const e07 = useAsync((signal) => api.experiment('E07_huanuco_ranking', { signal }))
  const e10 = useAsync((signal) => api.experiment('E10_huanuco_sensitivity', { signal }))

  if (e07.status === 'loading') return <LoadingState label="Cargando resultado del modelo…" />
  if (e07.status === 'error' || !e07.data.latest) {
    return (
      <Card>
        <CardBody className="text-sm text-ink-muted">
          Todavía no hay una ejecución de E07. El veredicto sobre la hipótesis de Huánuco aparecerá cuando se ejecute{' '}
          <Link to="/experimentos/E07_huanuco_ranking" className="text-info hover:underline">E07</Link>.
        </CardBody>
      </Card>
    )
  }
  const s = (e07.data.latest.result.summary ?? {}) as Summary
  const specific = s.verdict === 'specific'
  const decoySig = list(s.decoy_null_significant_q05)
  const matchedSig = list(s.matched_null_significant_q05)
  const sizeSig = list(s.size_null_significant_q05)
  const maxP = num(s.best_record_max_statistic_p)
  const top1 = list(s.top)[0]
  const s10 =
    e10.status === 'success' && e10.data.latest ? ((e10.data.latest.result.summary ?? {}) as Summary) : null

  const Icon = specific ? CheckCircle2 : CircleSlash
  return (
    <Card className={specific ? 'border-success/40' : 'border-warning/40'}>
      <CardHeader
        title={
          <span className="flex items-center gap-2">
            <Icon className={specific ? 'size-4 text-success' : 'size-4 text-warning'} aria-hidden />
            Hipótesis de Huánuco: {specific ? 'coincidencia específica' : 'evidencia insuficiente'}
          </span>
        }
        description={`Modelo v${fmtValue(s.model_version)} · ${fmtValue(s.n_eligible)} registros evaluados`}
        actions={<EvidenceTag kind="statistical" />}
      />
      <CardBody className="space-y-4 text-sm">
        <p className="text-gb-fg2">
          {specific
            ? 'Al menos un registro contiene los valores de los bloques más que estructuras arbitrarias de la misma forma.'
            : `Ningún registro del corpus contiene los valores de los bloques de Huánuco más que estructuras arbitrarias con la misma aritmética y el mismo redondeo.${
                top1 && maxP !== null && maxP >= 0.05
                  ? ` ${top1}, el primero del ranking, no destaca cuando se corrige por haberlo elegido entre todos (p = ${pval(maxP)}).`
                  : ''
              }`}
        </p>
        {!compact && (
          <ul className="grid gap-2 text-xs sm:grid-cols-2">
            <li className="rounded-md border border-border p-2.5">
              <p className="text-ink-subtle">Nulo de señuelos (principal, conserva cada registro)</p>
              <p className="font-mono text-ink">{decoySig.length} significativos{decoySig.length ? `: ${decoySig.join(', ')}` : ''}</p>
            </li>
            <li className="rounded-md border border-border p-2.5">
              <p className="text-ink-subtle">Registros reales emparejados por tamaño y magnitud</p>
              <p className="font-mono text-ink">{matchedSig.length} significativos{matchedSig.length ? `: ${matchedSig.join(', ')}` : ''}</p>
            </li>
            <li className="rounded-md border border-border p-2.5">
              <p className="text-ink-subtle">Mejor registro frente al mejor con señuelos (selección)</p>
              <p className="font-mono text-ink">
                {fmtValue(s.best_record_official_values)} valores frente a {fmtValue(s.best_record_decoy_values_mean)} · p = {pval(maxP)}
              </p>
            </li>
            <li className="rounded-md border border-border p-2.5">
              <p className="text-ink-subtle">Nulo de tamaño (liberal, sólo referencia)</p>
              <p className="font-mono text-ink">{sizeSig.length} significativos{sizeSig.length ? `: ${sizeSig.join(', ')}` : ''}</p>
            </li>
          </ul>
        )}
        {s10 && (
          <p className="text-xs text-ink-muted">
            Sensibilidad (E10): {fmtValue(s10.n_configurations)} configuraciones de ventana, pesos, combinación y umbral;{' '}
            {fmtValue(s10.null_configurations_with_any_significant)} de {fmtValue(s10.null_configurations)} configuraciones de
            nulos con algún registro significativo.{' '}
            {s10.conclusion_changes === false ? 'La conclusión no cambia.' : 'Revisar: alguna configuración cambia la conclusión.'}
          </p>
        )}
        {!compact && (
          <div className="grid gap-3 text-xs sm:grid-cols-2">
            <div>
              <p className="mb-1 font-medium text-ink">Qué significa</p>
              <ul className="list-disc space-y-0.5 pl-4 text-ink-muted">
                <li>Con estos datos no hay base para señalar un quipu concreto como registro del modelo de Huánuco.</li>
                <li>El orden del ranking sigue siendo útil para explorar, no para identificar.</li>
              </ul>
            </div>
            <div>
              <p className="mb-1 font-medium text-ink">Qué no significa</p>
              <ul className="list-disc space-y-0.5 pl-4 text-ink-muted">
                <li>No demuestra que ese registro no exista: puede faltar en el corpus o estar incompleto.</li>
                <li>No refuta la fuente etnohistórica ni el modelo; sólo su detección en estos quipus.</li>
              </ul>
            </div>
          </div>
        )}
        <p className="text-xs">
          <Link to="/experimentos/E07_huanuco_ranking" className="text-info hover:underline">Detalle E07</Link>
          {' · '}
          <Link to="/experimentos/E10_huanuco_sensitivity" className="text-info hover:underline">Sensibilidad E10</Link>
          {' · '}
          <Link to="/metodologia/METHODOLOGY" className="text-info hover:underline">Metodología</Link>
        </p>
      </CardBody>
    </Card>
  )
}
