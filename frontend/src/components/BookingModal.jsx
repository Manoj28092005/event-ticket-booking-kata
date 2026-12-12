import { useState } from 'react'
import { apiRequest } from '../utils/api'
import { formatINR, formatUtcDateTime } from '../utils/format'

export default function BookingModal({ event, token, onClose, onBooked }) {
  const [tickets, setTickets] = useState(1)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState('')

  const maxSeats = event.seats_available
  const totalAmount = Number(event.ticket_price) * tickets

  const handleSubmit = async (e) => {
    e.preventDefault()
    setError('')
    setSubmitting(true)
    try {
      const booking = await apiRequest(`/api/events/${event.id}/book`, {
        method: 'POST',
        token,
        body: { tickets: Number(tickets) },
      })
      onBooked(booking)
    } catch (err) {
      setError(err.message)
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm">
      <div className="w-full max-w-md rounded-2xl border border-slate-800 bg-slate-900 p-6 shadow-2xl">
        <div className="flex items-start justify-between gap-4">
          <div>
            <span className="font-mono text-xs text-indigo-400">{event.event_code}</span>
            <h2 className="mt-1 text-xl font-bold text-white">{event.title}</h2>
            <p className="text-xs text-slate-400">
              {event.venue} · {formatUtcDateTime(event.event_datetime)}
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-800 hover:text-white"
          >
            ✕
          </button>
        </div>

        <form onSubmit={handleSubmit} className="mt-5 space-y-4">
          <div>
            <label htmlFor="ticket-count" className="block text-sm font-medium text-slate-300">
              Number of Tickets (max {maxSeats})
            </label>
            <input
              id="ticket-count"
              type="number"
              min={1}
              max={maxSeats}
              value={tickets}
              onChange={(e) => setTickets(Math.max(1, Math.min(maxSeats, Number(e.target.value) || 1)))}
              className="mt-1.5 w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-white focus:border-indigo-500 focus:outline-none"
            />
          </div>

          <div className="rounded-xl bg-slate-950/70 p-4 text-sm">
            <div className="flex justify-between text-slate-400">
              <span>Price per ticket</span>
              <span>{formatINR(event.ticket_price)}</span>
            </div>
            <div className="mt-2 flex justify-between border-t border-slate-800 pt-2 text-base font-bold text-white">
              <span>Total Payable</span>
              <span className="text-emerald-400">{formatINR(totalAmount)}</span>
            </div>
          </div>

          {error && (
            <p className="rounded-xl border border-rose-500/40 bg-rose-500/10 px-3 py-2 text-sm text-rose-300">
              {error}
            </p>
          )}

          <div className="flex justify-end gap-3 pt-2">
            <button
              type="button"
              onClick={onClose}
              className="rounded-xl border border-slate-700 px-4 py-2 text-sm font-medium text-slate-300 hover:bg-slate-800"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="rounded-xl bg-indigo-600 px-5 py-2 text-sm font-semibold text-white hover:bg-indigo-500 disabled:opacity-60"
            >
              {submitting ? 'Booking...' : 'Confirm Booking'}
            </button>
          </div>
        </form>
      </div>
    </div>
  )
}
