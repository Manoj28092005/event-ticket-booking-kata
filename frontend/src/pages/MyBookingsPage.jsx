import { useCallback, useEffect, useState } from 'react'
import { useAuth } from '../context/AuthContext'
import { apiRequest } from '../utils/api'
import { formatINR, formatUtcDateTime, isPastUtcDate } from '../utils/format'

export default function MyBookingsPage() {
  const { token } = useAuth()
  const [bookings, setBookings] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [busyId, setBusyId] = useState(null)

  const loadBookings = useCallback(async () => {
    setLoading(true)
    setError('')
    try {
      const data = await apiRequest('/api/bookings/me', { token })
      setBookings(data)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }, [token])

  useEffect(() => {
    loadBookings()
  }, [loadBookings])

  const handleCancel = async (bookingId) => {
    setBusyId(bookingId)
    setError('')
    try {
      await apiRequest(`/api/bookings/${bookingId}/cancel`, {
        method: 'POST',
        token,
      })
      await loadBookings()
    } catch (err) {
      setError(err.message)
    } finally {
      setBusyId(null)
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-white">My Bookings</h1>
        <p className="mt-1 text-sm text-slate-400">
          View your ticket reservations or cancel before the event starts.
        </p>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-sm text-rose-300">
          {error}
        </div>
      )}

      {loading ? (
        <div className="py-12 text-center text-slate-400">Loading your bookings...</div>
      ) : bookings.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-slate-800 py-14 text-center text-slate-400">
          You have not booked any tickets yet.
        </div>
      ) : (
        <div className="space-y-4">
          {bookings.map((b) => {
            const ev = b.event
            const eventStarted = ev ? isPastUtcDate(ev.event_datetime) : false
            const canCancel = b.status === 'confirmed' && !eventStarted

            return (
              <div
                key={b.id}
                className="flex flex-col justify-between gap-4 rounded-2xl border border-slate-800 bg-slate-900/70 p-5 sm:flex-row sm:items-center"
              >
                <div className="space-y-1">
                  <div className="flex items-center gap-2">
                    <span
                      className={`rounded-full px-2.5 py-0.5 text-xs font-semibold uppercase ${
                        b.status === 'confirmed'
                          ? 'bg-emerald-500/15 text-emerald-300'
                          : 'bg-slate-700 text-slate-300'
                      }`}
                    >
                      {b.status}
                    </span>
                    <span className="font-mono text-xs text-slate-400">
                      Booking #{b.id} {ev ? `· ${ev.event_code}` : ''}
                    </span>
                  </div>
                  <h2 className="text-lg font-semibold text-white">
                    {ev ? ev.title : `Event #${b.event_id}`}
                  </h2>
                  {ev && (
                    <p className="text-xs text-slate-400">
                      {ev.venue} · {formatUtcDateTime(ev.event_datetime)}
                    </p>
                  )}
                  <p className="text-xs text-slate-400">
                    Booked on {formatUtcDateTime(b.booked_at)}
                  </p>
                </div>

                <div className="flex items-center justify-between gap-6 sm:justify-end">
                  <div className="text-right">
                    <p className="text-xs text-slate-400">
                      {b.tickets} × {formatINR(b.ticket_price_at_booking)}
                    </p>
                    <p className="text-lg font-bold text-white">{formatINR(b.total_price)}</p>
                  </div>

                  {canCancel && (
                    <button
                      type="button"
                      disabled={busyId === b.id}
                      onClick={() => handleCancel(b.id)}
                      className="rounded-xl border border-rose-500/50 bg-rose-500/10 px-4 py-2 text-xs font-semibold text-rose-300 hover:bg-rose-500/20 disabled:opacity-50"
                    >
                      {busyId === b.id ? 'Cancelling...' : 'Cancel Booking'}
                    </button>
                  )}
                </div>
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}
