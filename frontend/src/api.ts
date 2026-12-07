const API_URL = import.meta.env.VITE_API_URL as string

export class AuthError extends Error {}

export type User = { email: string; role: 'customer' | 'admin'; customer_id: number | null }

export type Step =
  | { type: 'tool_call'; tool: string; args: Record<string, unknown> }
  | { type: 'tool_result'; tool: string; result: string }

export type ChatEvent =
  | { event: 'step'; data: Step }
  | { event: 'token'; data: { text: string } }
  | { event: 'done'; data: { reply: string; tools_used: string[] } }
  | { event: 'error'; data: { message: string } }

export type HistoryItem = { role: 'user' | 'assistant'; content: string }

const TOKEN_KEY = 'support_agent_token'

export function loadToken(): string | null {
  try {
    return localStorage.getItem(TOKEN_KEY)
  } catch {
    return null // storage can be blocked; the app still works, you just log in again
  }
}

export function saveToken(token: string | null): void {
  try {
    if (token) localStorage.setItem(TOKEN_KEY, token)
    else localStorage.removeItem(TOKEN_KEY)
  } catch {
    /* storage unavailable */
  }
}

async function errorText(res: Response): Promise<string> {
  try {
    const body: { detail?: unknown } = await res.json()
    if (typeof body.detail === 'string') return body.detail
  } catch {
    /* response was not JSON */
  }
  return `Request failed (${res.status})`
}

async function getJson<T>(path: string, token: string): Promise<T> {
  const res = await fetch(`${API_URL}${path}`, { headers: { Authorization: `Bearer ${token}` } })
  if (res.status === 401) throw new AuthError('Session expired')
  if (!res.ok) throw new Error(await errorText(res))
  return (await res.json()) as T
}

export async function login(email: string, password: string): Promise<string> {
  // The backend uses the standard OAuth2 form format, not JSON.
  const res = await fetch(`${API_URL}/auth/login`, {
    method: 'POST',
    body: new URLSearchParams({ username: email, password }),
  })
  if (res.status === 401) throw new Error('Incorrect email or password')
  if (!res.ok) throw new Error(await errorText(res))
  const body = (await res.json()) as { access_token: string }
  return body.access_token
}

export const fetchMe = (token: string) => getJson<User>('/me', token)
export const fetchHistory = (token: string) => getJson<HistoryItem[]>('/chat/history', token)

function parseBlock(block: string): ChatEvent | null {
  let event = ''
  let data = ''
  for (const line of block.split('\n')) {
    if (line.startsWith('event:')) event = line.slice(6).trim()
    else if (line.startsWith('data:')) data += line.slice(5).trim()
  }
  if (!event || !data) return null
  const parsed: unknown = JSON.parse(data)
  return { event, data: parsed } as ChatEvent
}

// EventSource can't send POST bodies or an Authorization header, so we read the stream by hand.
export async function streamChat(
  token: string,
  message: string,
  onEvent: (event: ChatEvent) => void,
): Promise<void> {
  const res = await fetch(`${API_URL}/chat/stream`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
    body: JSON.stringify({ message }),
  })
  if (res.status === 401) throw new AuthError('Session expired')
  if (!res.ok || !res.body) throw new Error(await errorText(res))

  const reader = res.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  for (;;) {
    const { value, done } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })
    const blocks = buffer.split('\n\n') // events end with a blank line
    buffer = blocks.pop() ?? '' // the last piece may be incomplete: keep it for next time
    for (const block of blocks) {
      const parsed = parseBlock(block)
      if (parsed) onEvent(parsed)
    }
  }
}

export type ApprovalStatus = 'pending' | 'approved' | 'rejected'

export type Approval = {
  approval_id: number
  refund_id: number
  customer: string
  order_id: number
  item: string
  amount: number
  reason: string
  decision: ApprovalStatus
  requested_at: string | null
  decided_by: string | null
  decided_at: string | null
}

export const fetchApprovals = (token: string, status: ApprovalStatus) =>
  getJson<Approval[]>(`/admin/approvals?status=${status}`, token)

export async function decideApproval(
  token: string,
  approvalId: number,
  decision: 'approved' | 'rejected',
): Promise<void> {
  const res = await fetch(`${API_URL}/admin/approvals/${approvalId}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${token}` },
    body: JSON.stringify({ decision }),
  })
  if (res.status === 401) throw new AuthError('Session expired')
  if (!res.ok) throw new Error(await errorText(res))
}
