import { useState } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import { apiRequest } from '../utils/api'

export default function VerifyOtpPage() {
  const location = useLocation()
  const navigate = useNavigate()

  const [email, setEmail] = useState(location.state?.email || '')
  const [otp, setOtp] = useState('')
  const [error, setError] = useState('')
  const [info, setInfo] = useState('')
  const [submitting, setSubmitting] = useState(false)

  const handleVerify = async (e) => {
    e.preventDefault()
    setError('')
    setInfo('')
    setSubmitting(true)
    try {
      await apiRequest('/api/auth/verify-email', {
        method: 'POST',
        body: { email, otp },
      })
      navigate('/login', {
        state: {
          email,
          message: 'Email verified! You can now sign in.',
        },
      })
    } catch (err) {
      setError(err.message)
    } finally {
      setSubmitting(false)
    }
  }

  const handleResend = async () => {
    setError('')
    setInfo('')
    try {
      const resp = await apiRequest('/api/auth/resend-otp', {
        method: 'POST',
        body: { email },
      })
      setInfo(resp.message)
    } catch (err) {
      setError(err.message)
    }
  }

  return (
    <div className="mx-auto max-w-md rounded-2xl border border-slate-800 bg-slate-900 p-6 shadow-xl">
      <h1 className="text-2xl font-bold text-white">Verify Your Email</h1>
      <p className="mt-1 text-sm text-slate-400">
        Enter the 6-digit OTP sent to your email address (expires in 10 minutes).
      </p>

      <form onSubmit={handleVerify} className="mt-5 space-y-4">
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
          <label className="block text-sm font-medium text-slate-300">6-Digit OTP</label>
          <input
            type="text"
            required
            maxLength={6}
            pattern="\d{6}"
            placeholder="123456"
            value={otp}
            onChange={(e) => setOtp(e.target.value)}
            className="mt-1 w-full rounded-xl border border-slate-700 bg-slate-950 px-3 py-2 font-mono text-lg tracking-widest text-white focus:border-indigo-500 focus:outline-none"
          />
        </div>

        {info && (
          <p className="rounded-xl border border-emerald-500/40 bg-emerald-500/10 px-3 py-2 text-sm text-emerald-300">
            {info}
          </p>
        )}

        {error && (
          <p className="rounded-xl border border-rose-500/40 bg-rose-500/10 px-3 py-2 text-sm text-rose-300">
            {error}
          </p>
        )}

        <button
          type="submit"
          disabled={submitting}
          className="w-full rounded-xl bg-indigo-600 py-2.5 text-sm font-semibold text-white hover:bg-indigo-500 disabled:opacity-60"
        >
          {submitting ? 'Verifying...' : 'Verify Email'}
        </button>
      </form>

      <button
        type="button"
        onClick={handleResend}
        disabled={!email}
        className="mt-4 w-full rounded-xl border border-slate-700 py-2 text-xs font-medium text-slate-300 hover:bg-slate-800 disabled:opacity-50"
      >
        Resend OTP
      </button>
    </div>
  )
}
