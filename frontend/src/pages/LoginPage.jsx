import { useState } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { apiRequest } from '../utils/api'

export default function LoginPage() {
  const { loginSuccess } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()

  const [email, setEmail] = useState(location.state?.email || '')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [needsVerification, setNeedsVerification] = useState(false)
  const [submitting, setSubmitting] = useState(false)

  const infoMessage = location.state?.message || ''

  const handleSubmit = async (e) => {
    e.preventDefault()
    setError('')
    setNeedsVerification(false)
    setSubmitting(true)
    try {
      const tokenResp = await apiRequest('/api/auth/login', {
        method: 'POST',
        body: { email, password },
      })
      loginSuccess(tokenResp)
      navigate('/')
    } catch (err) {
      setError(err.message)
      if (err.status === 403) {
        setNeedsVerification(true)
      }
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="mx-auto max-w-md rounded-2xl border border-slate-800 bg-slate-900 p-6 shadow-xl">
      <h1 className="text-2xl font-bold text-white">Sign In</h1>
      <p className="mt-1 text-sm text-slate-400">Access your TicketVerse account to book tickets.</p>

      {infoMessage && (
        <div className="mt-4 rounded-xl border border-emerald-500/40 bg-emerald-500/10 px-3 py-2 text-sm text-emerald-300">
          {infoMessage}
        </div>
      )}

      <form onSubmit={handleSubmit} className="mt-5 space-y-4">
        <div>
          <label className="block text-sm font-medium text-slate-300">Email</label>
          <input
            type="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className="mt-1 w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-white focus:border-indigo-500 focus:outline-none"
          />
        </div>

        <div>
          <label className="block text-sm font-medium text-slate-300">Password</label>
          <input
            type="password"
            required
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className="mt-1 w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 text-white focus:border-indigo-500 focus:outline-none"
          />
        </div>

        {error && (
          <div className="rounded-xl border border-rose-500/40 bg-rose-500/10 px-3 py-2 text-sm text-rose-300">
            <p>{error}</p>
            {needsVerification && (
              <Link
                to="/verify-email"
                state={{ email }}
                className="mt-1.5 inline-block font-semibold text-indigo-300 underline"
              >
                Verify email with OTP now →
              </Link>
            )}
          </div>
        )}

        <button
          type="submit"
          disabled={submitting}
          className="w-full rounded-xl bg-indigo-600 py-2.5 text-sm font-semibold text-white hover:bg-indigo-500 disabled:opacity-60"
        >
          {submitting ? 'Signing in...' : 'Sign In'}
        </button>
      </form>

      <div className="mt-5 flex items-center justify-between text-xs text-slate-400">
        <Link to="/forgot-password" className="text-indigo-400 hover:underline">
          Forgot password?
        </Link>
        <Link to="/register" className="text-indigo-400 hover:underline">
          Create an account
        </Link>
      </div>
    </div>
  )
}
