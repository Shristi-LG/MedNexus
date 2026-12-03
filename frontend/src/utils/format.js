// Dates come from the API as UTC ISO strings and are shown in the user's local time zone.

export const VISIT_TYPES = [
  { value: 'consultation', label: 'Consultation' },
  { value: 'follow_up', label: 'Follow-up' },
  { value: 'emergency', label: 'Emergency' },
]

export function visitTypeLabel(value) {
  return VISIT_TYPES.find((v) => v.value === value)?.label || value || '—'
}

export function formatDate(iso, options = {}) {
  if (!iso) return '—'
  return new Date(iso).toLocaleDateString(undefined, {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
    ...options,
  })
}

export function formatTime(iso) {
  if (!iso) return '—'
  return new Date(iso).toLocaleTimeString(undefined, { hour: '2-digit', minute: '2-digit' })
}

export function formatDateTime(iso) {
  if (!iso) return '—'
  return `${formatDate(iso)}, ${formatTime(iso)}`
}

/** YYYY-MM-DD of a date in local time (for grouping and <input type="date">). */
export function localDateKey(dateOrIso) {
  const d = new Date(dateOrIso)
  const pad = (n) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
}

/** Combine a local date (YYYY-MM-DD) and time (HH:MM) into a UTC ISO string. */
export function localToIso(date, time) {
  return new Date(`${date}T${time}:00`).toISOString()
}
