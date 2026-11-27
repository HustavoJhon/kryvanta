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

export const api = {
  health: (init?: RequestInit) => apiGet<Health>('/health', init),
}
