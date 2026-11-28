/** Typed client for the Kryvanta API. Mirrors the backend error envelope. */

export interface ApiErrorBody {
  code: string
  message: string
  details: Record<string, unknown>
  request_id: string | null
}

export class ApiError extends Error {
  readonly status: number
  readonly code: string
  readonly details: Record<string, unknown>
  readonly requestId: string | null

  constructor(status: number, body: ApiErrorBody) {
    super(body.message)
    this.name = 'ApiError'
    this.status = status
    this.code = body.code
    this.details = body.details
    this.requestId = body.request_id
  }
}

const BASE_URL: string = import.meta.env.VITE_API_BASE_URL ?? '/api'

function isErrorEnvelope(value: unknown): value is { error: ApiErrorBody } {
  return (
    typeof value === 'object' &&
    value !== null &&
    'error' in value &&
    typeof (value as { error: unknown }).error === 'object'
  )
}

export async function apiPost<T>(path: string, body: unknown, init?: RequestInit): Promise<T> {
  return apiGet<T>(path, {
    ...init,
    method: 'POST',
    body: JSON.stringify(body),
    headers: { 'Content-Type': 'application/json', ...init?.headers },
  })
}

export async function apiGet<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response
  try {
    response = await fetch(`${BASE_URL}${path}`, {
      ...init,
      headers: { Accept: 'application/json', ...init?.headers },
    })
  } catch {
    throw new ApiError(0, {
      code: 'network_error',
      message: 'No se pudo conectar con la API',
      details: {},
      request_id: null,
    })
  }

  const payload: unknown = await response.json().catch(() => null)
  if (!response.ok) {
    if (isErrorEnvelope(payload)) throw new ApiError(response.status, payload.error)
    throw new ApiError(response.status, {
      code: `http_${response.status}`,
      message: response.statusText || 'Error desconocido',
      details: {},
      request_id: response.headers.get('x-request-id'),
    })
  }
  return payload as T
}

export interface Health {
  status: 'ok'
  version: string
  env: string
  data_dir_configured: boolean
  data_dir_available: boolean
}

type Num = number | null

export interface RecordMeta {
  kh: string
  qu: string
  partition: string
  alias: string | null
  museum: string | null
  provenance: string | null
  source: string
  n_cords: number
  n_groups: number
  value_completeness: number
  color_completeness: number
  duplicate_ordinals: number
  ordinal_gaps: number
  n_incidents: number
}

export interface CordRow {
  index: number
  uid: string
  ordinal: Num
  attach_cm: Num
  length_cm: Num
  group_index: Num
  group_ordinal: Num
  color: string | null
  color_status: string
  color_intervals: string[]
  color_codes: string[]
  is_compound: boolean
  value: Num
  value_status: string
  n_knots: number
  incidents: string[]
  is_sum_cord: boolean
  is_group_sum: boolean
}

export interface KhipuDetail {
  meta: RecordMeta
  cords: CordRow[]
  groups: number[][]
  value_profile: Record<string, Num>
  color_profile: {
    n_present: number
    n_distinct: number
    entropy_bits: number
    entropy_norm: number
    n_runs: number
    mean_run: number
    compound_share: number
    multi_interval_share: number
    top: [string, number][]
  }
  position: { n_pairs: number; zero_share: Num; spearman_rho: Num; monotonic_violations: number }
  group_structure: { n_groups: number; sizes: number[]; ungrouped: number; size_cv: Num }
  features: Record<string, Num>
  feature_docs: Record<string, string>
}

export interface Knot {
  type: string | null
  value: Num
  turns: Num
  ordinal: Num
  cluster: string | null
  cluster_start_cm: Num
}

export interface Similarity {
  a: string
  b: string
  combined: Num
  components: Record<string, Num>
  weights: Record<string, number>
  notes: string[]
}

export interface Component {
  id: string
  label: string
  weight: number
  score: Num
  contribution: Num
  observed: Record<string, number | string | null>
  p_value: Num
  q_value: Num
  verification: string
  source: string
}

export interface Candidate {
  kh: string
  qu: string
  alias: string | null
  provenance: string | null
  rank: number
  score: number
  coverage: number
  adjusted: number
  percentile: number
  components: Component[]
  caveats: string[]
  explanation: string[]
}

export interface Excluded {
  kh: string
  qu: string
  code: string
  reason: string
  source: string
}

export interface Ranking {
  model_id: string
  model_version: string
  model_status: string
  n_resamples: number
  seed: number
  disclaimer: string
  candidates: Candidate[]
  total: number
  n_ineligible: number
  excluded: Excluded[]
  unresolved_exclusions: string[]
}

export interface ReferenceModel {
  id: string
  name: string
  version: string
  status: string
  summary: string
  verification_note: string
  sources: { id: string; citation: string; note: string }[]
  structure: {
    blocks: {
      id: string
      label: string
      relations: { operands: number[]; result: number }[]
      source: string
      verification: string
    }[]
    symmetry: string
    administrative_reference: { value: number; meaning: string; source: string; verification: string } | null
  }
  exclusions: { code: string; reason: string; source: string }[]
  eligibility: { min_cords: number; min_value_completeness: number }
  expectations: {
    id: string
    label: string
    kind: string
    params: Record<string, unknown>
    weight: number
    rationale: string
    source: string
    verification: string
  }[]
}

export interface ExperimentSpec {
  id: string
  title: string
  question: string
  hypothesis: string
  null_model: string
  defaults: Record<string, unknown>
  tags: string[]
}

export interface ExperimentCatalogItem extends ExperimentSpec {
  n_runs: number
  latest: null | {
    run_id: string
    started_at: string
    summary: Record<string, unknown> | null
    conclusion: string | null
  }
}

export interface RunManifest {
  run_id: string
  experiment: ExperimentSpec
  params: Record<string, unknown>
  provenance: Record<string, string | null>
  started_at: string
  duration_s: number
}

export interface Run {
  manifest: RunManifest
  result: Record<string, unknown> & { summary?: Record<string, unknown>; conclusion?: string }
}

export interface Job {
  id: string
  experiment: string
  status: 'running' | 'done' | 'error'
  run_id?: string
  error?: string
}

export interface CorpusSummary {
  counts: Record<string, number>
  metadata: Record<string, string | null>
  license: string | null
  validation: { pass: number; warn: number; fail: number }
  color_status: Record<string, number>
  value_status: Record<string, number>
  top_provenance: [string, number][]
  provenance: Record<string, string | null>
}

export interface Check {
  id: string
  description: string
  status: 'pass' | 'warn' | 'fail'
  observed: unknown
  expected: unknown
}

export interface EvidenceItem {
  tool: string
  arguments: Record<string, unknown>
  result: Record<string, unknown>
  is_error: boolean
}

export interface AssistantAnswer {
  answer: string
  provider: string
  model: string
  stop: string
  detail: string | null
  evidence: EvidenceItem[]
  steps: number
  duration_s: number
  models_used: string[]
  unsupported_references: string[]
}

export interface AssistantStatus {
  configured: string
  active: string
  model: string
  anthropic_credentials: boolean
  tools: { name: string; description: string }[]
}

export type ColorCatalog = Record<string, { description: string; rgb: [number, number, number] }>

function qs(params: Record<string, string | number | undefined | null>): string {
  const sp = new URLSearchParams()
  for (const [k, v] of Object.entries(params)) if (v !== undefined && v !== null && v !== '') sp.set(k, String(v))
  const s = sp.toString()
  return s ? `?${s}` : ''
}

type Init = RequestInit | undefined

export const api = {
  health: (init?: Init) => apiGet<Health>('/health', init),
  corpus: (init?: Init) => apiGet<CorpusSummary>('/corpus/summary', init),
  validation: (init?: Init) =>
    apiGet<{ summary: Record<string, number>; checks: Check[] }>('/corpus/validation', init),
  colors: (init?: Init) => apiGet<{ catalog: ColorCatalog }>('/corpus/colors', init),
  khipus: (
    p: { q?: string; provenance?: string; min_cords?: number; sort?: string; order?: string; limit?: number; offset?: number },
    init?: Init,
  ) => apiGet<{ total: number; items: RecordMeta[] }>(`/khipus${qs(p)}`, init),
  khipu: (kh: string, init?: Init) => apiGet<KhipuDetail>(`/khipus/${encodeURIComponent(kh)}`, init),
  knots: (kh: string, init?: Init) =>
    apiGet<{ kh: string; knots: Record<string, Knot[]> }>(`/khipus/${encodeURIComponent(kh)}/knots`, init),
  patterns: (kh: string, init?: Init) =>
    apiGet<{
      motifs: { motif: string[]; count: number; starts: number[] }[]
      period: { period: number; score: number; pairs: number } | null
      repeated_groups: { a: number; b: number; kind: string }[]
      sum_cords: number[]
      group_sum_cords: number[]
      note: string
    }>(`/khipus/${encodeURIComponent(kh)}/patterns`, init),
  similar: (kh: string, k = 8, init?: Init) =>
    apiGet<{ kh: string; items: (Similarity & { meta: RecordMeta })[] }>(
      `/khipus/${encodeURIComponent(kh)}/similar${qs({ k })}`,
      init,
    ),
  compare: (a: string, b: string, init?: Init) =>
    apiGet<{
      similarity: Similarity
      a: { meta: RecordMeta; features: Record<string, Num>; cords: CordRow[] }
      b: { meta: RecordMeta; features: Record<string, Num>; cords: CordRow[] }
      shared_values: number[]
      feature_docs: Record<string, string>
    }>(`/compare${qs({ a, b })}`, init),
  motifs: (n: number, top = 40, init?: Init) =>
    apiGet<{ n: number; n_records: number; items: { motif: string[]; n_records: number; occurrences: number }[] }>(
      `/patterns/motifs${qs({ n, top })}`,
      init,
    ),
  models: (init?: Init) => apiGet<{ items: ReferenceModel[] }>('/models', init),
  ranking: (p: { limit?: number; offset?: number } = {}, init?: Init) => apiGet<Ranking>(`/ranking${qs(p)}`, init),
  rankingEntry: (kh: string, init?: Init) =>
    apiGet<{ candidate: Candidate | null; ineligible?: { kh: string; reasons: string[] }; total: number }>(
      `/ranking/${encodeURIComponent(kh)}`,
      init,
    ),
  experiments: (init?: Init) => apiGet<{ items: ExperimentCatalogItem[] }>('/experiments', init),
  experiment: (id: string, init?: Init) =>
    apiGet<{ spec: ExperimentSpec; runs: RunManifest[]; latest: Run | null }>(`/experiments/${id}`, init),
  experimentRun: (id: string, run: string, init?: Init) => apiGet<Run>(`/experiments/${id}/runs/${run}`, init),
  runExperiment: (id: string, params: Record<string, unknown> = {}) => apiPost<Job>(`/experiments/${id}/run`, params),
  job: (id: string, init?: Init) => apiGet<Job>(`/jobs/${id}`, init),
  docsIndex: (init?: Init) => apiGet<{ items: string[] }>('/docs-md', init),
  doc: (name: string, init?: Init) => apiGet<{ name: string; markdown: string }>(`/docs-md/${name}`, init),
  assistantStatus: (init?: Init) => apiGet<AssistantStatus>('/assistant/status', init),
  ask: (question: string, history: { role: 'user' | 'assistant'; content: string }[]) =>
    apiPost<AssistantAnswer>('/assistant/ask', { question, history }),
}
