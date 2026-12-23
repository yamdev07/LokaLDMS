/** Formatage des montants en FCFA entiers. */
export function fcfa(value: number | null | undefined): string {
  const n = Math.round(Number(value ?? 0))
  return n.toLocaleString('fr-FR').replace(/\u202f/g, ' ') + ' FCFA'
}

export function formatDate(value: string | null | undefined): string {
  if (!value) return '—'
  const d = new Date(value)
  if (Number.isNaN(d.getTime())) return '—'
  return d.toLocaleDateString('fr-FR', { day: '2-digit', month: '2-digit', year: 'numeric' })
}

export function formatDateTime(value: string | null | undefined): string {
  if (!value) return '—'
  const d = new Date(value)
  if (Number.isNaN(d.getTime())) return '—'
  return d.toLocaleString('fr-FR', {
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}

/** Convertit un Date en valeur pour <input type="datetime-local">. */
export function toInputDateTime(value: string | Date | null): string {
  if (!value) return ''
  const d = new Date(value)
  if (Number.isNaN(d.getTime())) return ''
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`
}

const STATUS_BADGE: Record<string, string> = {
  draft: 'badge-muted',
  quote: 'badge',
  option: 'badge-warn',
  confirmed: 'badge-success',
  refused: 'badge-danger',
  expired: 'badge-muted',
  cancelled: 'badge-danger',
  closed: 'badge-muted',
}

export function statusBadgeClass(status: string): string {
  return STATUS_BADGE[status] ?? 'badge'
}
