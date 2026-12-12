import { useCallback, useEffect, useState } from 'react'
import { useAuth } from '../context/AuthContext'
import { apiRequest } from '../utils/api'
import { formatINR, formatUtcDateTime } from '../utils/format'

const EMPTY_FORM = {
  event_code: '',
  title: '',
  description: '',
  category: '',
  venue: '',
  event_datetime: '',
  ticket_price: '',
  total_seats: '',
}

function toLocalDateTimeInput(isoString) {
  const date = new Date(isoString)
  if (Number.isNaN(date.getTime())) return ''
  const pad = (n) => String(n).padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`
}

export default function AdminEventsPage() {
  const { token } = useAuth()
  const [events, setEvents] = useState([])
  const [form, setForm] = useState(EMPTY_FORM)
  const [editingId, setEditingId] = useState(null)
  const [error, setError] = useState('')
  const [statusMsg, setStatusMsg] = useState('')
  const [submitting, setSubmitting] = useState(false)

  const loadEvents = useCallback(async () => {
    const data = await apiRequest('/api/events')
    setEvents(data)
  }, [])

  useEffect(() => {
    loadEvents().catch((err) => setError(err.message))
  }, [loadEvents])

  const handleSubmit = async (e) => {
    e.preventDefault()
    setError('')
    setStatusMsg('')
    setSubmitting(true)
    try {
      const payload = {
        event_code: form.event_code.trim(),
        title: form.title.trim(),
        description: form.description.trim(),
        category: form.category.trim(),
        venue: form.venue.trim(),
        event_datetime: new Date(form.event_datetime).toISOString(),
        ticket_price: Number(form.ticket_price).toFixed(2),
        total_seats: Number(form.total_seats),
      }
      if (editingId) {
        await apiRequest(`/api/events/${editingId}`, {
          method: 'PUT',
          token,
          body: payload,
        })
        setStatusMsg('Event updated successfully.')
      } else {
        await apiRequest('/api/events', {
          method: 'POST',
          token,
          body: payload,
        })
        setStatusMsg('Event created successfully.')
      }
      setForm(EMPTY_FORM)
      setEditingId(null)
      await loadEvents()
    } catch (err) {
      setError(err.message)
    } finally {
      setSubmitting(false)
    }
  }

  const startEdit = (ev) => {
    setEditingId(ev.id)
    setForm({
      event_code: ev.event_code,
      title: ev.title,
      description: ev.description,
      category: ev.category,
      venue: ev.venue,
      event_datetime: toLocalDateTimeInput(ev.event_datetime),
      ticket_price: String(ev.ticket_price),
      total_seats: String(ev.total_seats),
    })
    setError('')
    setStatusMsg('')
  }

  const handleDelete = async (id) => {
    setError('')
    setStatusMsg('')
    try {
      await apiRequest(`/api/events/${id}`, { method: 'DELETE', token })
      setStatusMsg('Event deleted.')
      if (editingId === id) {
        setEditingId(null)
        setForm(EMPTY_FORM)
      }
      await loadEvents()
    } catch (err) {
      setError(err.message)
    }
  }

  return (
    <div className="grid gap-8 lg:grid-cols-5">
      <section className="rounded-2xl border border-slate-800 bg-slate-900 p-6 lg:col-span-2">
        <h1 className="text-xl font-bold text-white">
          {editingId ? 'Edit Event' : 'Create New Event'}
        </h1>
        <form onSubmit={handleSubmit} className="mt-4 space-y-3">
          <input
            type="text"
            required
            placeholder="Event Code (e.g. BLR-CONF-26)"
            value={form.event_code}
            onChange={(e) => setForm((f) => ({ ...f, event_code: e.target.value }))}
            className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white focus:border-indigo-500 focus:outline-none"
          />
          <input
            type="text"
            required
            placeholder="Title"
            value={form.title}
            onChange={(e) => setForm((f) => ({ ...f, title: e.target.value }))}
            className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white focus:border-indigo-500 focus:outline-none"
          />
          <textarea
            rows={2}
            placeholder="Description"
            value={form.description}
            onChange={(e) => setForm((f) => ({ ...f, description: e.target.value }))}
            className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white focus:border-indigo-500 focus:outline-none"
          />
          <div className="grid grid-cols-2 gap-3">
            <input
              type="text"
              required
              placeholder="Category"
              value={form.category}
              onChange={(e) => setForm((f) => ({ ...f, category: e.target.value }))}
              className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white focus:border-indigo-500 focus:outline-none"
            />
            <input
              type="text"
              required
              placeholder="Venue"
              value={form.venue}
              onChange={(e) => setForm((f) => ({ ...f, venue: e.target.value }))}
              className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white focus:border-indigo-500 focus:outline-none"
            />
          </div>
          <div>
            <label className="block text-xs text-slate-400">Event Date & Time (Local → stored UTC)</label>
            <input
              type="datetime-local"
              required
              value={form.event_datetime}
              onChange={(e) => setForm((f) => ({ ...f, event_datetime: e.target.value }))}
              className="mt-1 w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white focus:border-indigo-500 focus:outline-none"
            />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <input
              type="number"
              required
              min="0"
              step="0.01"
              placeholder="Price (₹)"
              value={form.ticket_price}
              onChange={(e) => setForm((f) => ({ ...f, ticket_price: e.target.value }))}
              className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white focus:border-indigo-500 focus:outline-none"
            />
            <input
              type="number"
              required
              min="1"
              placeholder="Total Seats"
              value={form.total_seats}
              onChange={(e) => setForm((f) => ({ ...f, total_seats: e.target.value }))}
              className="w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white focus:border-indigo-500 focus:outline-none"
            />
          </div>

          {error && (
            <p className="rounded-xl border border-rose-500/40 bg-rose-500/10 px-3 py-2 text-xs text-rose-300">
              {error}
            </p>
          )}
          {statusMsg && (
            <p className="rounded-xl border border-emerald-500/40 bg-emerald-500/10 px-3 py-2 text-xs text-emerald-300">
              {statusMsg}
            </p>
          )}

          <div className="flex gap-2 pt-1">
            <button
              type="submit"
              disabled={submitting}
              className="flex-1 rounded-xl bg-indigo-600 py-2 text-sm font-semibold text-white hover:bg-indigo-500 disabled:opacity-60"
            >
              {submitting ? 'Saving...' : editingId ? 'Update Event' : 'Create Event'}
            </button>
            {editingId && (
              <button
                type="button"
                onClick={() => {
                  setEditingId(null)
                  setForm(EMPTY_FORM)
                }}
                className="rounded-xl border border-slate-700 px-3 py-2 text-sm text-slate-300 hover:bg-slate-800"
              >
                Cancel
              </button>
            )}
          </div>
        </form>
      </section>

      <section className="space-y-3 lg:col-span-3">
        <h2 className="text-xl font-bold text-white">Managed Events ({events.length})</h2>
        {events.map((ev) => (
          <div
            key={ev.id}
            className="flex flex-col justify-between gap-3 rounded-2xl border border-slate-800 bg-slate-900/70 p-4 sm:flex-row sm:items-center"
          >
            <div>
              <div className="flex items-center gap-2 text-xs">
                <span className="font-mono text-indigo-400">{ev.event_code}</span>
                <span className="text-slate-500">·</span>
                <span className="text-slate-300">{ev.category}</span>
              </div>
              <p className="font-semibold text-white">{ev.title}</p>
              <p className="text-xs text-slate-400">
                {ev.venue} · {formatUtcDateTime(ev.event_datetime)}
              </p>
              <p className="mt-1 text-xs text-slate-300">
                {formatINR(ev.ticket_price)} · {ev.seats_available}/{ev.total_seats} seats left
              </p>
            </div>
            <div className="flex gap-2">
              <button
                type="button"
                onClick={() => startEdit(ev)}
                className="rounded-xl border border-slate-700 px-3 py-1.5 text-xs font-medium text-slate-200 hover:bg-slate-800"
              >
                Edit
              </button>
              <button
                type="button"
                onClick={() => handleDelete(ev.id)}
                className="rounded-xl border border-rose-500/40 bg-rose-500/10 px-3 py-1.5 text-xs font-medium text-rose-300 hover:bg-rose-500/20"
              >
                Delete
              </button>
            </div>
          </div>
        ))}
      </section>
    </div>
  )
}
