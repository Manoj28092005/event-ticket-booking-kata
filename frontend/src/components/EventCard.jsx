import { formatINR, formatUtcDateTime, isPastUtcDate } from '../utils/format'

export default function EventCard({ event, onBook }) {
  const past = isPastUtcDate(event.event_datetime)
  const soldOut = event.seats_available <= 0
  const disabled = past || soldOut

  return (
    <article className="flex flex-col justify-between rounded-2xl border border-slate-800 bg-slate-900/70 p-5 shadow-lg transition hover:border-slate-700">
      <div>
        <div className="mb-3 flex items-center justify-between gap-2">
          <span className="rounded-full bg-indigo-500/15 px-2.5 py-0.5 text-xs font-semibold text-indigo-300">
            {event.category}
          </span>
          <span className="font-mono text-xs text-slate-400">{event.event_code}</span>
        </div>

        <h3 className="text-lg font-semibold text-white">{event.title}</h3>
        <p className="mt-1.5 line-clamp-2 text-sm text-slate-400">{event.description}</p>

        <dl className="mt-4 space-y-1.5 text-xs text-slate-300">
          <div className="flex justify-between">
            <dt className="text-slate-400">Venue</dt>
            <dd className="font-medium text-slate-200">{event.venue}</dd>
          </div>
          <div className="flex justify-between">
            <dt className="text-slate-400">Date & Time</dt>
            <dd className="font-medium text-slate-200">{formatUtcDateTime(event.event_datetime)}</dd>
          </div>
          <div className="flex justify-between">
            <dt className="text-slate-400">Seats Available</dt>
            <dd className={soldOut ? 'font-semibold text-rose-400' : 'font-semibold text-emerald-400'}>
              {event.seats_available} / {event.total_seats}
            </dd>
          </div>
        </dl>
      </div>

      <div className="mt-5 flex items-center justify-between border-t border-slate-800 pt-4">
        <div>
          <p className="text-xs text-slate-400">Ticket Price</p>
          <p className="text-lg font-bold text-white">{formatINR(event.ticket_price)}</p>
        </div>

        <button
          type="button"
          disabled={disabled}
          onClick={() => onBook(event)}
          className={`rounded-xl px-4 py-2 text-sm font-semibold transition ${
            disabled
              ? 'cursor-not-allowed bg-slate-800 text-slate-500'
              : 'bg-indigo-600 text-white hover:bg-indigo-500'
          }`}
        >
          {past ? 'Event Ended' : soldOut ? 'Sold Out' : 'Book Tickets'}
        </button>
      </div>
    </article>
  )
}
