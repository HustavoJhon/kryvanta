import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { describe, expect, it, vi } from 'vitest'
import { HypothesisVerdict } from './HypothesisVerdict'

function mockExperiments(e07: Record<string, unknown> | null, e10: Record<string, unknown> | null) {
  vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
    const url = String(input)
    const summary = url.includes('E07') ? e07 : url.includes('E10') ? e10 : null
    return Response.json({
      spec: {},
      runs: [],
      latest: summary ? { manifest: {}, result: { summary } } : null,
    })
  })
}

const base = {
  model_version: '0.3.0',
  n_eligible: 563,
  top: ['KH0402', 'KH0512'],
  decoy_null_significant_q05: [],
  matched_null_significant_q05: [],
  size_null_significant_q05: ['KH0402'],
  best_record_official_values: 6,
  best_record_decoy_values_mean: 5.2,
  best_record_max_statistic_p: 0.51,
}

describe('HypothesisVerdict', () => {
  it('states insufficient evidence from recorded results, naming the top record dynamically', async () => {
    mockExperiments({ ...base, verdict: 'insufficient_evidence' }, { n_configurations: 144, null_configurations: 6, null_configurations_with_any_significant: 0, conclusion_changes: false })
    render(<MemoryRouter><HypothesisVerdict /></MemoryRouter>)
    expect(await screen.findByText(/evidencia insuficiente/)).toBeInTheDocument()
    expect(screen.getByText(/KH0402, el primero del ranking, no destaca/)).toBeInTheDocument()
    expect(screen.getByText(/La conclusión no cambia/)).toBeInTheDocument()
    expect(screen.getByText(/No demuestra que ese registro no exista/)).toBeInTheDocument()
  })

  it('reports a specific match when the recorded verdict says so', async () => {
    mockExperiments({ ...base, verdict: 'specific', decoy_null_significant_q05: ['KH0001'], top: ['KH0001'], best_record_max_statistic_p: 0.01 }, null)
    render(<MemoryRouter><HypothesisVerdict /></MemoryRouter>)
    expect(await screen.findByText(/coincidencia específica/)).toBeInTheDocument()
    expect(screen.getByText(/1 significativos: KH0001/)).toBeInTheDocument()
  })

  it('explains when E07 has not been run', async () => {
    mockExperiments(null, null)
    render(<MemoryRouter><HypothesisVerdict /></MemoryRouter>)
    expect(await screen.findByText(/Todavía no hay una ejecución de E07/)).toBeInTheDocument()
  })
})
