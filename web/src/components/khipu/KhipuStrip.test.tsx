import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useState } from 'react'
import { describe, expect, it, vi } from 'vitest'
import type { CordRow } from '../../lib/api'
import { describeCord, nextCordIndex } from './cordNav'
import { KhipuStrip } from './KhipuStrip'

function cord(i: number, group: number | null, value: number | null, color: string | null = 'W'): CordRow {
  return {
    index: i,
    uid: `c${i}`,
    ordinal: i + 1,
    attach_cm: 0,
    length_cm: 20,
    group_index: group,
    group_ordinal: group === null ? null : group + 1,
    color,
    color_status: color ? 'un_codigo' : 'sin_registro_color',
    color_intervals: color ? [color] : [],
    color_codes: color ? [color] : [],
    is_compound: false,
    value,
    value_status: value === null ? 'sin_nudos_registrados' : 'suma_de_valores_registrados',
    n_knots: 1,
    incidents: [],
    is_sum_cord: false,
    is_group_sum: false,
  }
}

// groups: G1 = 0..2, G2 = 3..4, ungrouped = 5, G3 = 6..7
const CORDS = [
  cord(0, 0, 10), cord(1, 0, null), cord(2, 0, 30),
  cord(3, 1, 40), cord(4, 1, 50),
  cord(5, null, 60, null),
  cord(6, 2, 70), cord(7, 2, 80),
]

describe('nextCordIndex', () => {
  it('moves by cord, group and ends', () => {
    expect(nextCordIndex('ArrowRight', null, CORDS)).toBe(0)
    expect(nextCordIndex('ArrowRight', 7, CORDS)).toBe(7)
    expect(nextCordIndex('ArrowLeft', 0, CORDS)).toBe(0)
    expect(nextCordIndex('End', 2, CORDS)).toBe(7)
    expect(nextCordIndex('Home', 5, CORDS)).toBe(0)
    expect(nextCordIndex('PageDown', 0, CORDS)).toBe(3)
    expect(nextCordIndex('PageDown', 3, CORDS)).toBe(6) // skips the ungrouped cord
    expect(nextCordIndex('PageUp', 6, CORDS)).toBe(5)
    expect(nextCordIndex('PageUp', 4, CORDS)).toBe(0)
    expect(nextCordIndex('Escape', 3, CORDS)).toBeNull()
    expect(nextCordIndex('a', 3, CORDS)).toBeUndefined()
    expect(nextCordIndex('ArrowRight', null, [])).toBeUndefined()
  })

  it('describes cords with observed values only', () => {
    expect(describeCord(CORDS[1], 8)).toBe('Cuerda 2 de 8, ordinal 2, grupo 1, color W, valor no derivable')
    expect(describeCord(CORDS[5], 8)).toContain('sin grupo validado, sin color registrado, valor 60')
  })
})

function Harness({ onSelect }: { onSelect?: (i: number | null) => void }) {
  const [sel, setSel] = useState<number | null>(null)
  return (
    <KhipuStrip
      cords={CORDS}
      selected={sel}
      onSelect={(i) => {
        setSel(i)
        onSelect?.(i)
      }}
    />
  )
}

describe('KhipuStrip keyboard access', () => {
  it('is a focusable listbox navigable with the keyboard and announces the cord', async () => {
    const user = userEvent.setup()
    render(<Harness />)
    const list = screen.getByRole('listbox')
    await user.tab()
    expect(list).toHaveFocus()
    await user.keyboard('{ArrowRight}{ArrowRight}')
    const options = screen.getAllByRole('option')
    expect(options).toHaveLength(8)
    expect(list).toHaveAttribute('aria-activedescendant', options[1].id)
    expect(options[1]).toHaveAttribute('aria-selected', 'true')
    expect(screen.getByTestId('cord-announcer')).toHaveTextContent('Cuerda 2 de 8')
    expect(screen.getByTestId('cord-announcer')).toHaveTextContent('valor no derivable')
    await user.keyboard('{PageDown}')
    expect(screen.getByTestId('cord-announcer')).toHaveTextContent('Cuerda 4 de 8, ordinal 4, grupo 2')
    await user.keyboard('{End}')
    expect(list).toHaveAttribute('aria-activedescendant', options[7].id)
    await user.keyboard('{Escape}')
    expect(list).not.toHaveAttribute('aria-activedescendant')
  })

  it('is a static image when not interactive', () => {
    vi.restoreAllMocks()
    render(<KhipuStrip cords={CORDS} />)
    expect(screen.queryByRole('listbox')).toBeNull()
    expect(screen.getByRole('img', { name: /8 cuerdas colgantes/ })).toBeInTheDocument()
  })
})
