const inrFormatter = new Intl.NumberFormat('en-IN', {
  style: 'currency',
  currency: 'INR',
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
})

export function formatINR(amount) {
  const numeric = Number(amount)
  if (Number.isNaN(numeric)) {
    return '₹0.00'
  }
  return inrFormatter.format(numeric)
}

export function formatUtcDateTime(isoString) {
  if (!isoString) return ''
  const date = new Date(isoString)
  if (Number.isNaN(date.getTime())) return ''
  return date.toLocaleString('en-IN', {
    dateStyle: 'medium',
    timeStyle: 'short',
  })
}

export function isPastUtcDate(isoString, now = new Date()) {
  if (!isoString) return false
  return new Date(isoString).getTime() <= now.getTime()
}
