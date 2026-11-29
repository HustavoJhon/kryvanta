import { render, screen } from '@testing-library/react'
import { RouterProvider, createMemoryRouter } from 'react-router'
import { describe, expect, it, vi } from 'vitest'
import { routes } from './router'

const corpus = {
  counts: { quipus: 600, kh_records: 587, cords: 100 },
  metadata: { version: '2026-11-22', version_okr: '2.1.0' },
  license: 'MIT',
  validation: { pass: 18, warn: 5, fail: 0 },
  color_status: { un_codigo: 90 },
  value_status: { suma_de_valores_registrados: 60, sin_nudos_registrados: 40 },
  top_provenance: [['Ica', 10]],
  provenance: { dataset_sha256: 'abc' },
}

const cords = [0, 1, 2].map((i) => ({
  index: i,
  uid: `c${i}`,
  ordinal: i + 1,
  attach_cm: 0,
  length_cm: i === 2 ? -1 : 20,
  group_index: 0,
  group_ordinal: 1,
  color: i === 1 ? 'AB:W' : 'W',
  color_status: 'un_codigo',
  color_intervals: [i === 1 ? 'AB:W' : 'W'],
  color_codes: i === 1 ? ['AB', 'W'] : ['W'],
  is_compound: i === 1,
  value: i === 0 ? null : 10 * i,
  value_status: i === 0 ? 'sin_nudos_registrados' : 'suma_de_valores_registrados',
  n_knots: 1,
  incidents: [],
  is_sum_cord: false,
  is_group_sum: false,
}))

const khipu = {
  meta: {
    kh: 'KH0001', qu: 'QU0001', partition: 'KH0001', alias: 'AS1', museum: 'M', provenance: 'Ica',
    source: 'okr', n_cords: 3, n_groups: 1, value_completeness: 2 / 3, color_completeness: 1,
    duplicate_ordinals: 0, ordinal_gaps: 0, n_incidents: 0,
  },
  cords,
  groups: [[0, 1, 2]],
  value_profile: { total: 30 },
  color_profile: { n_present: 3, n_distinct: 2, entropy_bits: 0.9, entropy_norm: 0.9, n_runs: 3, mean_run: 1, compound_share: 0.33, multi_interval_share: 0, top: [['W', 2]] },
  position: { n_pairs: 3, zero_share: 1, spearman_rho: null, monotonic_violations: 0 },
  group_structure: { n_groups: 1, sizes: [3], ungrouped: 0, size_cv: null },
  features: {},
  feature_docs: {},
}

const responses: [RegExp, unknown][] = [
  [/\/health$/, { status: 'ok', version: '0.1.0', env: 'test', data_dir_configured: true, data_dir_available: true }],
  [/\/corpus\/summary$/, corpus],
  [/\/corpus\/colors$/, { catalog: { W: { description: 'white', rgb: [1, 1, 1] } } }],
  [/\/experiments$/, { items: [] }],
  [/\/khipus\/KH0001\/knots$/, { kh: 'KH0001', knots: {} }],
  [/\/khipus\/KH0001$/, khipu],
  [/\/assistant\/status$/, { configured: 'auto', active: 'offline', model: 'reglas', anthropic_credentials: false, tools: [] }],
]

function renderAt(path: string) {
  vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
    const url = String(input)
    const hit = responses.find(([re]) => re.test(url.split('?')[0]))
    return hit ? Response.json(hit[1]) : Response.json({ error: { code: 'not_found', message: 'x', details: {}, request_id: null } }, { status: 404 })
  })
  return render(<RouterProvider router={createMemoryRouter(routes, { initialEntries: [path] })} />)
}

describe('routing', () => {
  it('renders the dashboard with observed counts', async () => {
    renderAt('/')
    expect(await screen.findByRole('heading', { name: 'Panel de investigación' })).toBeInTheDocument()
    expect(screen.getAllByRole('navigation', { name: 'Principal' }).length).toBeGreaterThan(0)
    expect(await screen.findByText('API v0.1.0')).toBeInTheDocument()
    expect(screen.getByText('600')).toBeInTheDocument()
  })

  it('renders a khipu with NULL values shown as not derivable', async () => {
    renderAt('/quipus/KH0001')
    expect(await screen.findByText('KH0001', { selector: 'span' })).toBeInTheDocument()
    expect(screen.getByRole('listbox', { name: /Cuerdas colgantes \(3\)/ })).toBeInTheDocument()
    expect(screen.getAllByText('∅').length).toBeGreaterThan(0)
  })

  it('renders the system page from the health endpoint', async () => {
    renderAt('/sistema')
    expect(await screen.findByText('test')).toBeInTheDocument()
  })

  it('renders the assistant even when scrollIntoView returns a Promise', async () => {
    // Recent Chromium returns a Promise from scrollIntoView; an effect must not return it.
    Element.prototype.scrollIntoView = vi.fn(() => Promise.resolve()) as unknown as typeof Element.prototype.scrollIntoView
    const view = renderAt('/asistente')
    expect(await screen.findByRole('heading', { name: 'Asistente de investigación' })).toBeInTheDocument()
    expect(await screen.findByText('offline')).toBeInTheDocument()
    view.unmount()
  })

  it('renders not found for unknown routes', () => {
    renderAt('/no-existe')
    expect(screen.getByText('Página no encontrada')).toBeInTheDocument()
  })
})
