# AI Customer Support Agent

An AI support agent that answers customer questions using real order data and store policies, and can **request refunds, but never approve them**. A human admin makes the final decision in a dashboard.

**Live demo:** `https://ai-support-agent-frontend-three.vercel.app/` (free hosting: the first load can take about a minute while the server wakes up)
**Demo login:** `meera@example.com` / `demo1234` , `sara@example.com` / `demo1234`(fake data)

## What it does

- **Customer chat** with streaming replies and a live "Agent steps" panel that shows which tools the agent called and what they returned
- **Three tools:** check an order, search store policies (RAG), request a refund
- **Refund rules enforced in code, not in the prompt:** own orders only, delivered orders only, one open request per order, and refund windows measured from the delivery date (7 days for damaged items, 15 for unused returns)
- **Human-in-the-loop:** the agent can only file a request. An admin approves or rejects it, and the server records who decided and when
- **Login with roles** (customer and admin), JWT tokens and bcrypt-hashed passwords
- **Conversation memory:** the last 10 messages are given to the agent, and history reloads when the page opens

## Architecture

```mermaid
flowchart LR
    UI[React app] -->|JWT + streamed events| API[FastAPI]
    ADMIN[Admin dashboard] -->|approve / reject| API
    API --> AGENT[LangGraph agent]
    AGENT <-->|chat model| GROQ[Groq API]
    AGENT --> T1[check_order]
    AGENT --> T2[search_policies]
    AGENT --> T3[request_refund]
    T2 -->|embed query| GEM[Gemini embeddings]
    T1 --> DB[(Postgres + pgvector)]
    T2 --> DB
    T3 --> DB
    API --> DB
```

The agent is built per request with the logged-in customer's ID fixed in code, so the model cannot choose to look at another customer's data, whatever the prompt says.

## Tech stack

| Part | Technology |
|---|---|
| Frontend | React, TypeScript, Vite, plain CSS |
| Backend | Python, FastAPI, SQLAlchemy |
| Agent | LangGraph, Groq (`openai/gpt-oss-120b` by default) |
| Retrieval | Postgres with pgvector, Gemini embeddings (`gemini-embedding-001`, 768 dimensions) |
| Auth | JWT (PyJWT), bcrypt |
| Tests | pytest, FastAPI TestClient |
| Hosting | Render (API), Vercel (frontend), Neon (database), GitHub Actions (demo data refresh) |

## Safety and design decisions

| Decision | Why |
|---|---|
| Eligibility rules live in `refunds.py`, not the prompt | A model can be talked into anything. Code cannot |
| `customer_id` comes from the login token, never from the request | A customer cannot choose someone else's account |
| Someone else's order returns the same 404 as a missing one | Order IDs cannot be probed |
| Same error for unknown email and wrong password | Emails cannot be probed |
| Roles are read from the database on each request | Changing a role takes effect immediately |
| Approvals use a row lock and return 409 if already decided | Two admins cannot decide the same request |
| Dates and window maths are computed by the server and passed to the agent | The model does not do date arithmetic, and customer-stated dates are not evidence |
| Errors shown to users are generic, details go to the server log | No leaking of internals |
| Approval queue is a database table, not a paused graph | The state survives restarts without a checkpointer |

## Run it locally

You need Python 3.12, Node.js (LTS), and free accounts at Neon (database), Groq and Google AI Studio (API keys).

### Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # Windows: copy .env.example .env
```

Fill in `backend/.env`:

| Variable | What it is |
|---|---|
| `DATABASE_URL` | Neon connection string |
| `GROQ_API_KEY` | Groq key |
| `GROQ_MODEL` | Optional. A Groq model that supports tool calling |
| `GEMINI_API_KEY` | Google AI Studio key, used for embeddings |
| `JWT_SECRET` | A long random string: `python -c "import secrets; print(secrets.token_urlsafe(48))"` |
| `FRONTEND_URL` | The frontend's address, for CORS. Defaults to `http://localhost:5173` |
| `ADMIN_PASSWORD` | Optional. Password for the seeded admin. Defaults to `admin1234`, so change it |

Then create the data (run once, in this order):

```bash
python -m app.seed               # tables, 10 customers, 30 orders
python -m app.ingest             # policy documents -> embeddings
python -m app.seed_users         # logins: customers use name@example.com / demo1234, plus admin@example.com
python -m app.refresh_demo       # delivery dates relative to today
uvicorn app.main:app --reload
```

If your database was created before delivery dates existed, add the column first:

```sql
ALTER TABLE orders ADD COLUMN IF NOT EXISTS delivered_at TIMESTAMP;
```

API docs: http://127.0.0.1:8000/docs (use **Authorize** to log in).

### Frontend

```bash
cd frontend
npm install
cp .env.example .env             # VITE_API_URL=http://127.0.0.1:8000
npm run dev
```

### Tests

```bash
cd backend && pytest             # uses an in-memory database, never your real one
cd frontend && npm run lint && npm run build
```

Watch the stream in a terminal: `python scripts/try_stream.py meera@example.com "Where is my order 3?"`

## Demo data

Delivery dates must stay recent for refunds to be possible, so `python -m app.refresh_demo` re-dates every order relative to today. Add `--reset` to also clear refund requests, approvals and chat history. A GitHub Action (`.github/workflows/refresh-demo.yml`) can run this daily; it needs a `DATABASE_URL` repository secret.

Handy test orders after a refresh:

| Customer | Order | Damaged (7 days) | Unused return (15 days) |
|---|---|---|---|
| Meera | 3, 13, 23 | Open | Open |
| Arjun | 14 | Closed | Open |
| Sara | 9, 29 | Closed | Closed |
| Sara | 19 | Closed | Open |

## API

| Endpoint | Who | Purpose |
|---|---|---|
| `POST /auth/login` | Anyone | Email and password for a token |
| `GET /me` | Logged in | Current user |
| `POST /chat/stream` | Customer | Streamed events: `step`, `token`, `done`, `error` |
| `POST /chat` | Customer | Same, as one response |
| `GET /chat/history` | Customer | Last 50 messages |
| `GET /orders/{id}` | Owner or admin | One order |
| `GET /customers/{id}/orders` | Owner or admin | A customer's orders |
| `GET /policies/search?q=` | Logged in | Vector search over policies |
| `GET /admin/approvals?status=` | Admin | Pending, approved or rejected requests |
| `POST /admin/approvals/{id}` | Admin | Approve or reject |
| `GET /health` | Anyone | Health check |

## Deployment

- **API on Render:** Web Service, root directory `backend`, build `pip install -r requirements.txt`, start `uvicorn app.main:app --host 0.0.0.0 --port $PORT`, health check `/health`. Set `PYTHON_VERSION=3.12.10` and the environment variables above, with a fresh `JWT_SECRET` and `FRONTEND_URL` set to the Vercel address (no trailing slash).
- **Frontend on Vercel:** root directory `frontend`, with `VITE_API_URL` set to the Render address (no trailing slash). Redeploy after changing it, since Vite bakes it in at build time.
- **Database on Neon:** run `CREATE EXTENSION vector;` once (the ingest script also does this).

## Project structure

```
backend/
  app/
    main.py            routes for orders, wiring, CORS
    auth.py            hashing, tokens, current-user checks
    agent.py           LangGraph agent and its three tools
    refunds.py         refund rules, windows, approval logic
    chat_routes.py     chat, streaming events, history
    admin_routes.py    approval queue for admins
    policy.py          pgvector search over policy chunks
    ingest.py          loads policies into the database
    seed.py, seed_users.py, refresh_demo.py, set_password.py
  policies/            the four policy documents
  tests/               auth, refunds, admin and streaming tests
  scripts/try_stream.py
frontend/src/          App, Login, Chat, Admin, api.ts
.github/workflows/     demo data refresh
```

