import { render, screen } from '@testing-library/react'
import { RouterProvider, createMemoryRouter } from 'react-router'
import { describe, expect, it, vi } from 'vitest'
import { routes } from './router'

const health = {
  status: 'ok',
  version: '0.1.0',
  env: 'test',
  data_dir_configured: false,
  data_dir_available: false,
}

function renderAt(path: string) {
  vi.spyOn(globalThis, 'fetch').mockImplementation(async () => Response.json(health))
  return render(<RouterProvider router={createMemoryRouter(routes, { initialEntries: [path] })} />)
}

describe('routing', () => {
  it('renders the dashboard with navigation', async () => {
    renderAt('/')
    expect(screen.getByRole('heading', { name: 'Panel' })).toBeInTheDocument()
    expect(screen.getAllByRole('navigation', { name: 'Principal' }).length).toBeGreaterThan(0)
    expect(await screen.findByText('API v0.1.0')).toBeInTheDocument()
  })

  it('renders the system page from the health endpoint', async () => {
    renderAt('/sistema')
    expect(await screen.findByText('test')).toBeInTheDocument()
  })

  it('renders not found for unknown routes', () => {
    renderAt('/no-existe')
    expect(screen.getByText('Página no encontrada')).toBeInTheDocument()
  })
})
