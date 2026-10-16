import { useAtomValue } from 'jotai'
import { type FormEvent, useState } from 'react'
import { Navigate, useLocation } from 'react-router'
import { supabase } from '@/lib/supabase'
import { sessionAtom } from '@/state/auth'

export function SignInPage() {
  const session = useAtomValue(sessionAtom)
  const location = useLocation()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [message, setMessage] = useState<{ kind: 'error' | 'info'; text: string } | null>(null)
  const [busy, setBusy] = useState(false)

  const from = (location.state as { from?: { pathname: string } } | null)?.from?.pathname ?? '/'
  if (session) return <Navigate to={from} replace />

  async function submit(mode: 'sign-in' | 'sign-up') {
    setBusy(true)
    setMessage(null)
    const { data, error } =
      mode === 'sign-in'
        ? await supabase.auth.signInWithPassword({ email, password })
        : await supabase.auth.signUp({ email, password })
    setBusy(false)
    if (error) setMessage({ kind: 'error', text: error.message })
    else if (mode === 'sign-up' && !data.session)
      setMessage({ kind: 'info', text: 'Check your email to confirm your account.' })
  }

  return (
    <form
      className="mx-auto flex max-w-sm flex-col gap-3"
      onSubmit={(e: FormEvent<HTMLFormElement>) => {
        e.preventDefault()
        void submit('sign-in')
      }}
    >
      <h1 className="mb-2 text-center font-display text-3xl text-amber-400">Sign in</h1>
      <input
        type="email"
        required
        autoComplete="email"
        placeholder="Email"
        value={email}
        onChange={(e) => setEmail(e.target.value)}
        className="rounded border border-stone-700 bg-stone-900 px-3 py-2"
      />
      <input
        type="password"
        required
        autoComplete="current-password"
        placeholder="Password"
        value={password}
        onChange={(e) => setPassword(e.target.value)}
        className="rounded border border-stone-700 bg-stone-900 px-3 py-2"
      />
      <div className="flex gap-2">
        <button
          type="submit"
          disabled={busy}
          className="flex-1 rounded bg-amber-500 px-3 py-2 font-semibold text-stone-950 hover:bg-amber-400 disabled:opacity-50"
        >
          Sign in
        </button>
        <button
          type="button"
          disabled={busy}
          onClick={() => void submit('sign-up')}
          className="flex-1 rounded px-3 py-2 text-stone-300 hover:bg-stone-800 disabled:opacity-50"
        >
          Create account
        </button>
      </div>
      {message && (
        <p className={message.kind === 'error' ? 'text-red-400' : 'text-stone-300'}>
          {message.text}
        </p>
      )}
    </form>
  )
}
