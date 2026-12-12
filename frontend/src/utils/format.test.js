import { describe, expect, it } from 'vitest'
import { formatINR, formatUtcDateTime, isPastUtcDate } from './format'

describe('formatINR', () => {
  it('formats numeric and string amounts in Indian Rupees with ₹ symbol', () => {
    expect(formatINR(1499)).toBe('₹1,499.00')
    expect(formatINR('125000.5')).toBe('₹1,25,000.50')
  })

  it('handles invalid values gracefully', () => {
    expect(formatINR('not-a-number')).toBe('₹0.00')
  })
})

describe('UTC date helpers', () => {
  it('formats valid UTC ISO timestamps', () => {
    const formatted = formatUtcDateTime('2026-12-20T14:30:00Z')
    expect(formatted.length).toBeGreaterThan(5)
  })

  it('detects past vs upcoming timestamps accurately', () => {
    const now = new Date('2026-12-12T10:00:00Z')
    expect(isPastUtcDate('2026-12-12T09:59:59Z', now)).toBe(true)
    expect(isPastUtcDate('2026-12-12T10:00:01Z', now)).toBe(false)
  })
})
