import { describe, expect, it } from 'vitest'
import { fmtValue, num, pct, pval } from './format'

describe('format', () => {
  it('keeps small p-values visible', () => {
    expect(pval(0.0001)).toBe('1.0e-4')
    expect(pval(0.0112)).toBe('0.011')
    expect(pval(null)).toBe('—')
  })
  it('renders missing values as a dash, never as zero', () => {
    expect(num(null)).toBe('—')
    expect(pct(undefined)).toBe('—')
    expect(fmtValue(null)).toBe('—')
  })
})
