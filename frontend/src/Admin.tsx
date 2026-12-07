import { useEffect, useState } from 'react'
import { AuthError, decideApproval, fetchApprovals } from './api'
import type { Approval, ApprovalStatus } from './api'

type Props = { token: string; onAuthError: () => void }

const TABS: { status: ApprovalStatus; label: string }[] = [
  { status: 'pending', label: 'Pending' },
  { status: 'approved', label: 'Approved' },
  { status: 'rejected', label: 'Rejected' },
]

// Amounts have no currency in the database; change 'INR' here to show another one.
const money = new Intl.NumberFormat('en-IN', { style: 'currency', currency: 'INR' })

function when(iso: string | null): string {
  return iso ? new Date(iso).toLocaleString('en-IN', { dateStyle: 'medium', timeStyle: 'short' }) : ''
}

export default function Admin({ token, onAuthError }: Props) {
  const [tab, setTab] = useState<ApprovalStatus>('pending')
  const [result, setResult] = useState<{ status: ApprovalStatus; items: Approval[] } | null>(null)
  const [loadError, setLoadError] = useState<{ status: ApprovalStatus; message: string } | null>(null)
  const [reloadKey, setReloadKey] = useState(0)
  const [pendingCount, setPendingCount] = useState<number | null>(null)
  const [working, setWorking] = useState<number | null>(null)
  const [actionError, setActionError] = useState('')

  useEffect(() => {
    let cancelled = false
    fetchApprovals(token, tab)
      .then((items) => {
        if (cancelled) return
        setResult({ status: tab, items })
        setLoadError(null)
        if (tab === 'pending') setPendingCount(items.length)
      })
      .catch((err) => {
        if (cancelled) return
        if (err instanceof AuthError) onAuthError()
        else setLoadError({ status: tab, message: err instanceof Error ? err.message : 'Could not load' })
      })
    return () => {
      cancelled = true
    }
  }, [token, tab, reloadKey, onAuthError])

  // Only show data that belongs to the selected tab, so there is no flash of the wrong list.
  const items = result?.status === tab ? result.items : null
  const error = loadError?.status === tab ? loadError.message : ''

  async function decide(a: Approval, decision: 'approved' | 'rejected') {
    if (decision === 'approved' && !window.confirm(`Approve a refund of ${money.format(a.amount)} for order ${a.order_id}?`)) {
      return
    }
    setActionError('')
    setWorking(a.approval_id)
    try {
      await decideApproval(token, a.approval_id, decision)
      setResult((r) => (r ? { ...r, items: r.items.filter((i) => i.approval_id !== a.approval_id) } : r))
      setPendingCount((c) => (c === null ? c : Math.max(0, c - 1)))
    } catch (err) {
      if (err instanceof AuthError) {
        onAuthError()
        return
      }
      setActionError(err instanceof Error ? err.message : 'Could not save the decision')
      setReloadKey((k) => k + 1) // another admin may have decided it already: refresh the list
    } finally {
      setWorking(null)
    }
  }

  return (
    <section className="admin">
      <div className="toolbar">
        <div className="tabs" role="tablist">
          {TABS.map((t) => (
            <button
              key={t.status}
              type="button"
              role="tab"
              aria-selected={tab === t.status}
              className={`tab${tab === t.status ? ' active' : ''}`}
              onClick={() => setTab(t.status)}
            >
              {t.label}
              {t.status === 'pending' && pendingCount !== null ? ` (${pendingCount})` : ''}
            </button>
          ))}
        </div>
        <button type="button" className="secondary" onClick={() => setReloadKey((k) => k + 1)}>
          Refresh
        </button>
      </div>

      {actionError && <p className="error">{actionError}</p>}
      {error && <p className="error">{error}</p>}
      {!items && !error && <p className="muted">Loading…</p>}
      {items && items.length === 0 && (
        <p className="muted">{tab === 'pending' ? 'No requests waiting for review.' : `No ${tab} requests yet.`}</p>
      )}

      <div className="requests">
        {items?.map((a) => (
          <article key={a.approval_id} className="card request">
            <div className="request-head">
              <strong>
                {a.item} · order #{a.order_id}
              </strong>
              <span className="amount">{money.format(a.amount)}</span>
            </div>
            <p className="muted small">
              {a.customer} · requested {when(a.requested_at)}
            </p>
            <p className="reason">“{a.reason}”</p>

            {a.decision === 'pending' ? (
              <div className="actions">
                <button type="button" disabled={working !== null} onClick={() => void decide(a, 'approved')}>
                  {working === a.approval_id ? 'Saving…' : 'Approve'}
                </button>
                <button
                  type="button"
                  className="secondary"
                  disabled={working !== null}
                  onClick={() => void decide(a, 'rejected')}
                >
                  Reject
                </button>
              </div>
            ) : (
              <p className={`pill ${a.decision}`}>
                {a.decision} by {a.decided_by ?? 'unknown'} · {when(a.decided_at)}
              </p>
            )}
          </article>
        ))}
      </div>
    </section>
  )
}
