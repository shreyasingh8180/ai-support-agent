import { useCallback, useEffect, useState } from 'react'
import { AuthError, fetchMe, loadToken, saveToken } from './api'
import type { User } from './api'
import Chat from './Chat'
import Login from './Login'

export default function App() {
  const [token, setToken] = useState<string | null>(loadToken)
  const [user, setUser] = useState<User | null>(null)
  const [error, setError] = useState('')

  const logout = useCallback(() => {
    saveToken(null)
    setToken(null)
    setUser(null)
    setError('')
  }, [])

  function handleLogin(newToken: string) {
    saveToken(newToken)
    setToken(newToken)
  }

  useEffect(() => {
    if (!token) return
    let cancelled = false
    fetchMe(token)
      .then((u) => {
        if (!cancelled) setUser(u)
      })
      .catch((err) => {
        if (cancelled) return
        if (err instanceof AuthError) logout()
        else setError('Cannot reach the server. Please refresh in a moment.')
      })
    return () => {
      cancelled = true
    }
  }, [token, logout])

  if (!token) {
    return (
      <main className="center">
        <Login onLogin={handleLogin} />
      </main>
    )
  }

  if (!user) {
    return (
      <main className="center">
        <p className={error ? 'error' : 'muted'}>{error || 'Loading… the server may be waking up.'}</p>
        {error && (
          <button type="button" onClick={logout}>
            Back to sign in
          </button>
        )}
      </main>
    )
  }

  return (
    <div className="app">
      <header>
        <strong>Support Agent</strong>
        <span className="spacer" />
        <span className="muted">{user.email}</span>
        <span className="badge">{user.role}</span>
        <button type="button" className="secondary" onClick={logout}>
          Log out
        </button>
      </header>

      {user.role === 'customer' ? (
        <Chat token={token} onAuthError={logout} />
      ) : (
        <main className="center">
          <p className="muted">The admin approvals dashboard arrives on day 9.</p>
        </main>
      )}
    </div>
  )
}
