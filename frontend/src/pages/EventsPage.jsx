import { useCallback, useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import BookingModal from '../components/BookingModal'
import EventCard from '../components/EventCard'
import { useAuth } from '../context/AuthContext'
import { apiRequest } from '../utils/api'
import { formatINR } from '../utils/format'

export default function EventsPage() {
  const { user, token } = useAuth()
  const navigate = useNavigate()

  const [events, setEvents] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [banner, setBanner] = useState('')
  const [selectedEvent, setSelectedEvent] = useState(null)

  const [filters, setFilters] = useState({
    query: '',
    category: '',
    venue: '',
    max_price: '',
    only_available: false,
  })

  const loadEvents = useCallback(async (activeFilters) => {
    setLoading(true)
    setError('')
    try {
      const params = new URLSearchParams()
      if (activeFilters.query.trim()) params.set('query', activeFilters.query.trim())
      if (activeFilters.category.trim()) params.set('category', activeFilters.category.trim())
      if (activeFilters.venue.trim()) params.set('venue', activeFilters.venue.trim())
      if (activeFilters.max_price !== '') params.set('max_price', activeFilters.max_price)
      if (activeFilters.only_available) params.set('only_available', 'true')

      const qs = params.toString()
      const data = await apiRequest(qs ? `/api/events/search?${qs}` : '/api/events')
      setEvents(data)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    loadEvents(filters)
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  const handleSearchSubmit = (e) => {
    e.preventDefault()
    loadEvents(filters)
  }

  const handleResetFilters = () => {
    const empty = {
      query: '',
      category: '',
      venue: '',
      max_price: '',
      only_available: false,
    }
    setFilters(empty)
    loadEvents(empty)
  }

  const handleBookClick = (ev) => {
    if (!user) {
      navigate('/login')
      return
    }
    setSelectedEvent(ev)
  }

  const handleBooked = (booking) => {
    setSelectedEvent(null)
    setBanner(
      `Booking #${booking.id} confirmed for ${booking.tickets} ticket(s) — Total ${formatINR(booking.total_price)}!`
    )
    loadEvents(filters)
  }

  return (
    <div className="space-y-6">
      <section className="rounded-2xl border border-slate-800 bg-gradient-to-br from-indigo-950/60 via-slate-900 to-slate-900 p-6">
        <h1 className="text-2xl font-bold text-white sm:text-3xl">Discover Upcoming Events</h1>
        <p className="mt-1 text-sm text-slate-300">
          Search concerts, conferences, and shows across India. All prices in INR (₹).
        </p>

        <form onSubmit={handleSearchSubmit} className="mt-5 grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
          <input
            type="text"
            placeholder="Keyword (title, code, venue)..."
            value={filters.query}
            onChange={(e) => setFilters((f) => ({ ...f, query: e.target.value }))}
            className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white placeholder-slate-500 focus:border-indigo-500 focus:outline-none"
          />
          <input
            type="text"
            placeholder="Category (e.g. Music, Tech)"
            value={filters.category}
            onChange={(e) => setFilters((f) => ({ ...f, category: e.target.value }))}
            className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white placeholder-slate-500 focus:border-indigo-500 focus:outline-none"
          />
          <input
            type="text"
            placeholder="Venue"
            value={filters.venue}
            onChange={(e) => setFilters((f) => ({ ...f, venue: e.target.value }))}
            className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white placeholder-slate-500 focus:border-indigo-500 focus:outline-none"
          />
          <input
            type="number"
            min="0"
            placeholder="Max Price (₹)"
            value={filters.max_price}
            onChange={(e) => setFilters((f) => ({ ...f, max_price: e.target.value }))}
            className="rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white placeholder-slate-500 focus:border-indigo-500 focus:outline-none"
          />
          <div className="flex items-center gap-2">
            <button
              type="submit"
              className="flex-1 rounded-xl bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-500"
            >
              Search
            </button>
            <button
              type="button"
              onClick={handleResetFilters}
              className="rounded-xl border border-slate-700 px-3 py-2 text-sm text-slate-300 hover:bg-slate-800"
            >
              Reset
            </button>
          </div>

          <label className="flex items-center gap-2 text-xs text-slate-300 sm:col-span-2">
            <input
              type="checkbox"
              checked={filters.only_available}
              onChange={(e) => setFilters((f) => ({ ...f, only_available: e.target.checked }))}
              className="h-4 w-4 rounded border-slate-700 bg-slate-950 text-indigo-600"
            />
            Show only events with available seats
          </label>
        </form>
      </section>

      {banner && (
        <div className="flex items-center justify-between rounded-xl border border-emerald-500/40 bg-emerald-500/10 px-4 py-3 text-sm text-emerald-300">
          <span>{banner}</span>
          <button type="button" onClick={() => setBanner('')} className="text-xs underline">
            Dismiss
          </button>
        </div>
      )}

      {error && (
        <div className="rounded-xl border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-sm text-rose-300">
          {error}
        </div>
      )}

      {loading ? (
        <div className="py-12 text-center text-slate-400">Loading events...</div>
      ) : events.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-slate-800 py-14 text-center text-slate-400">
          No events match your current filters.
        </div>
      ) : (
        <div className="grid gap-5 md:grid-cols-2 lg:grid-cols-3">
          {events.map((ev) => (
            <EventCard key={ev.id} event={ev} onBook={handleBookClick} />
          ))}
        </div>
      )}

      {selectedEvent && (
        <BookingModal
          event={selectedEvent}
          token={token}
          onClose={() => setSelectedEvent(null)}
          onBooked={handleBooked}
        />
      )}
    </div>
  )
}
