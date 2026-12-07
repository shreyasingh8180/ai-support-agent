import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { AuthError, fetchHistory, streamChat } from './api'
import type { ChatEvent, Step } from './api'

type ChatMessage = {
  role: 'user' | 'assistant'
  content: string
  steps: Step[]
  failed?: boolean
}

type Props = { token: string; onAuthError: () => void }

const SUGGESTIONS = [
  'What is your refund policy?',
  "Can I cancel an order that hasn't shipped?",
  'How long does shipping take?',
]

function StepList({ steps }: { steps: Step[] }) {
  if (steps.length === 0) return null
  return (
    <details className="steps">
      <summary>Agent steps ({steps.length})</summary>
      <ol>
        {steps.map((s, i) => (
          <li key={i}>
            {s.type === 'tool_call' ? (
              <>
                <code>{s.tool}</code>({JSON.stringify(s.args)})
              </>
            ) : (
              <>↳ {s.result}</>
            )}
          </li>
        ))}
      </ol>
    </details>
  )
}

export default function Chat({ token, onAuthError }: Props) {
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [loaded, setLoaded] = useState(false)
  const [input, setInput] = useState('')
  const [busy, setBusy] = useState(false)
  const bottomRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    let cancelled = false
    fetchHistory(token)
      .then((items) => {
        if (!cancelled) setMessages(items.map((m) => ({ ...m, steps: [] })))
      })
      .catch((err) => {
        if (err instanceof AuthError) onAuthError()
      })
      .finally(() => {
        if (!cancelled) setLoaded(true)
      })
    return () => {
      cancelled = true
    }
  }, [token, onAuthError])

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  async function send(text: string) {
    const message = text.trim()
    if (!message || busy || !loaded) return
    setInput('')
    setBusy(true)
    setMessages((prev) => [
      ...prev,
      { role: 'user', content: message, steps: [] },
      { role: 'assistant', content: '', steps: [] },
    ])

    // Changes the newest message (the assistant reply that is being streamed in).
    const updateLast = (change: (m: ChatMessage) => ChatMessage) =>
      setMessages((prev) => prev.map((m, i) => (i === prev.length - 1 ? change(m) : m)))

    const handle = (e: ChatEvent) => {
      switch (e.event) {
        case 'token': {
          const text = e.data.text
          updateLast((m) => ({ ...m, content: m.content + text }))
          break
        }
        case 'step': {
          const step = e.data
          updateLast((m) => ({ ...m, steps: [...m.steps, step] }))
          break
        }
        case 'done': {
          const reply = e.data.reply // the final text replaces the streamed draft
          updateLast((m) => ({ ...m, content: reply }))
          break
        }
        case 'error': {
          const text = e.data.message
          updateLast((m) => ({ ...m, content: text, failed: true }))
          break
        }
      }
    }

    try {
      await streamChat(token, message, handle)
    } catch (err) {
      if (err instanceof AuthError) {
        onAuthError()
        return
      }
      const text = err instanceof Error ? err.message : 'Could not reach the server.'
      updateLast((m) => ({ ...m, content: text, failed: true }))
    } finally {
      setBusy(false)
    }
  }

  function submit(e: FormEvent) {
    e.preventDefault()
    void send(input)
  }

  return (
    <section className="chat">
      <div className="messages">
        {loaded && messages.length === 0 && (
          <div className="empty">
            <p className="muted">Ask about an order or a store policy.</p>
            <div className="chips">
              {SUGGESTIONS.map((s) => (
                <button key={s} type="button" className="chip" onClick={() => void send(s)}>
                  {s}
                </button>
              ))}
            </div>
          </div>
        )}

        {messages.map((m, i) => {
          const waiting = busy && i === messages.length - 1 && m.content === ''
          return (
            <div key={i} className={`bubble ${m.role}${m.failed ? ' failed' : ''}`}>
              {waiting ? <span className="muted">Working on it…</span> : m.content}
              <StepList steps={m.steps} />
            </div>
          )
        })}
        <div ref={bottomRef} />
      </div>

      <form className="composer" onSubmit={submit}>
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Type your message…"
          maxLength={1000}
          disabled={busy || !loaded}
        />
        <button type="submit" disabled={busy || !loaded || !input.trim()}>
          Send
        </button>
      </form>
    </section>
  )
}
