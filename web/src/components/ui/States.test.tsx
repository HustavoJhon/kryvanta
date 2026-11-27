import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { ApiError } from '../../lib/api'
import { EmptyState, ErrorState, LoadingState } from './States'

describe('state views', () => {
  it('renders loading', () => {
    render(<LoadingState label="Cargando datos" />)
    expect(screen.getByRole('status', { name: 'Cargando datos' })).toBeInTheDocument()
  })

  it('renders empty', () => {
    render(<EmptyState title="Nada aquí" description="Vacío" />)
    expect(screen.getByText('Nada aquí')).toBeInTheDocument()
  })

  it('renders error with code and retries', async () => {
    const onRetry = vi.fn()
    const error = new ApiError(500, {
      code: 'internal_error',
      message: 'Falló',
      details: {},
      request_id: 'abc',
    })
    render(<ErrorState error={error} onRetry={onRetry} />)
    expect(screen.getByRole('alert')).toHaveTextContent('Falló')
    expect(screen.getByText('internal_error · abc')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: 'Reintentar' }))
    expect(onRetry).toHaveBeenCalledOnce()
  })
})
