import { useState } from 'react'
import type { FormEvent } from 'react'
import { login } from './api'

type Props = { onLogin: (token: string) => void }

export default function Login({ onLogin }: Props) {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [slow, setSlow] = useState(false)

  async function submit(e: FormEvent) {
    e.preventDefault()
    setError('')
    setBusy(true)
    // Free hosting sleeps when idle; tell people why the first login is slow.
    const timer = setTimeout(() => setSlow(true), 4000)
    try {
      onLogin(await login(email.trim(), password))
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not reach the server')
    } finally {
      clearTimeout(timer)
      setSlow(false)
      setBusy(false)
    }
  }

  return (
    <form className="card login" onSubmit={submit}>
      <h1>Customer Support Agent</h1>
      <p className="muted">Sign in to chat with the store's AI assistant.</p>

      <label>
        Email
        <input type="email" value={email} onChange={(e) => setEmail(e.target.value)} required autoFocus />
      </label>
      <label>
        Password
        <input
          type="password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          required
        />
      </label>

      {error && <p className="error">{error}</p>}
      {slow && <p className="muted">Waking the server up, this can take up to a minute…</p>}

      <button type="submit" disabled={busy}>
        {busy ? 'Signing in…' : 'Sign in'}
      </button>

      <p className="muted hint">
        Demo customer: <code>meera@example.com</code> / <code>demo1234</code>{' '}
        <button
          type="button"
          className="link"
          onClick={() => {
            setEmail('meera@example.com')
            setPassword('demo1234')
          }}
        >
          fill in
        </button>
      </p>
    </form>
  )
}
