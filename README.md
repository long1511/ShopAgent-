# ShopAgent: e-commerce back office with an AI sales assistant

![CI](https://github.com/long1511/ShopAgent-/actions/workflows/ci.yml/badge.svg)
![Python](https://img.shields.io/badge/Python-3.12-3776AB)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115-009688)
![React](https://img.shields.io/badge/React-18_+_TypeScript-61DAFB)

A full-stack web app: a **FastAPI** REST API over **PostgreSQL**, a **React + TypeScript** frontend, and an
**AI agent** that answers customer questions by calling the shop's own tools (catalog search, stock check,
order lookup) through **LLM function calling**, and answers policy questions with **RAG** over the shop's
documents, citing the section it used. Admins can also ask the model to draft product descriptions and
image alt text, which are saved only after a human reviews them.

The point of the project is the engineering around the model: permissions, validation of model output,
step budgets, rate limiting, audit logs and tests that do not need an API key.

---

## Features

**Customers**: sign up / log in (JWT), browse and filter products, cart, checkout, order history, cancel a
pending order, chat with the assistant ("Any phone under 5 million?", "Where is order SA…?",
"How long is the laptop warranty?" → answered from the policy documents with a source).

**Admins**: product management, order status workflow, AI-drafted descriptions and alt text (review → save),
log of every assistant run (question, tools called, answer).

## Tech stack

| Area | Choice |
| --- | --- |
| Backend | Python 3.12, FastAPI, SQLAlchemy 2.0, Pydantic v2, Alembic |
| Database | PostgreSQL 16 (SQLite for local dev and fast tests) |
| Auth | JWT bearer tokens, bcrypt, role-based access (admin / customer) |
| AI | OpenAI Chat Completions with tool calling, behind a provider interface |
| Frontend | React 18, TypeScript, React Router, Vite |
| Testing | pytest (40 tests, SQLite **and** PostgreSQL in CI), Vitest + Testing Library (8 tests) |
| Delivery | Docker (multi-stage), docker compose, nginx, GitHub Actions |

---

## Architecture

```
backend/app/
├── api/            routers: auth, catalog, orders, ai  (+ deps: current user, admin guard)
├── services/       business logic, no HTTP inside
│   ├── catalog.py, orders.py
│   └── ai/
│       ├── llm.py      LLMClient protocol · OpenAIClient · FakeLLM
│       ├── tools.py    tool registry: schema + permission-aware handlers
│       ├── agent.py    tool-calling loop with a step budget, audit log
│       ├── rag.py      policy documents → section chunks → embeddings → top-k with a score floor
│       ├── embeddings.py  OpenAI embeddings · deterministic hashing embedder for tests
│       └── content.py  product description / alt text, output validation
├── models.py       SQLAlchemy models, order state machine
└── schemas.py      Pydantic request/response models
frontend/src/
├── lib/            typed API client, cart reducer, session context
└── pages/          products, cart, orders, assistant chat, admin
```

Routers stay thin; rules live in services so they can be tested without HTTP.

### Use cases

```mermaid
flowchart LR
    C([Customer]) --- U1[Browse & search products]
    C --- U2[Place / cancel order]
    C --- U3[Ask the AI assistant]
    A([Admin]) --- U4[Manage products]
    A --- U5[Move order through workflow]
    A --- U6[Generate & approve AI content]
    A --- U7[Audit assistant runs]
    U3 -.uses.-> T[Tools: search, stock, order status]
```

### Data model

```mermaid
erDiagram
    users ||--o{ orders : places
    users ||--o{ agent_runs : asks
    categories ||--o{ products : contains
    orders ||--|{ order_items : contains
    products ||--o{ order_items : "sold as"
```

- Money is an **integer amount of VND**, never a float.
- `order_items` stores a **snapshot** (name, SKU, unit price): later edits never change past orders.
- Indexes follow real queries: `(is_active, category_id)`, `(user_id, created_at)`.
- Check constraints keep `price` and `stock` non-negative even if application code has a bug.

### Agent loop (sequence)

```mermaid
sequenceDiagram
    participant UI as React UI
    participant API as FastAPI /api/ai/chat
    participant AG as Agent loop
    participant LLM as LLM (OpenAI / Fake)
    participant T as Tools (DB)
    UI->>API: message + last 10 turns (JWT)
    API->>API: auth, rate limit (20/min/user)
    API->>AG: run_agent(user, message)
    loop at most 5 steps
        AG->>LLM: messages + tool schemas
        alt model asks for tools
            LLM-->>AG: tool_calls
            AG->>T: validate args (Pydantic), run with the user's permissions
            T-->>AG: result or {"error": ...}
        else model answers
            LLM-->>AG: text
        end
    end
    AG->>AG: save AgentRun (question, tools, answer)
    AG-->>UI: answer + tools used
```

### Service classes

```mermaid
classDiagram
    class LLMClient {
      <<protocol>>
      +name: str
      +chat(messages, tools, json_mode) LLMResponse
    }
    class OpenAIClient
    class FakeLLM
    LLMClient <|.. OpenAIClient
    LLMClient <|.. FakeLLM
    class Tool {
      +name: str
      +args_model: BaseModel
      +handler(db, user, args) dict
      +spec() dict
    }
    class Agent {
      +run_agent(db, user, llm, message) AgentResult
    }
    Agent --> LLMClient
    Agent --> Tool
```

## AI design decisions

| Risk | What the code does |
| --- | --- |
| The model leaks another customer's order | Tools run **with the caller's permissions**; an order of someone else looks exactly like a missing one (404). Tested. |
| The model invents policies | Policy answers come only from retrieved sections of `app/knowledge/*.md`, each cited (`bao-hanh#Thời gian bảo hành`); below a similarity floor the assistant says it has no information. Tested with an off-topic question. |
| The model invents prices or stock | The system prompt forbids it and every fact comes from a tool result; inactive products are never returned. |
| Bad tool arguments / unknown tools | Arguments are validated with Pydantic; errors are sent **back to the model as data**, never raised to the user. |
| Infinite tool loops, runaway cost | Step budget (5), history capped at 10 turns, per-user rate limit, API timeout and retries. |
| Malformed model output | Content generation uses JSON mode and the result is parsed and validated; invalid output → 502, nothing saved. |
| Wrong content published | AI content is a **suggestion**; the admin edits it and saves explicitly (human in the loop). |
| Debugging what the assistant did | Every run is stored (`agent_runs`) with the tools called and their arguments. |
| Tests depending on a paid API | `LLMClient` is an interface; `FakeLLM` is deterministic, so the whole loop is tested offline. `OpenAIClient` is tested against a stubbed SDK. |

To use a real model: `LLM_PROVIDER=openai` and `OPENAI_API_KEY=...`.

---

## REST API

Base `/api`, JSON, `Authorization: Bearer <token>`. Interactive docs at `/docs` (OpenAPI).

| Method | Path | Access |
| --- | --- | --- |
| POST | `/auth/register`, `/auth/login` | public |
| GET | `/auth/me` | user |
| GET | `/categories`, `/products?q=&category_id=&max_price=&sort=&page=`, `/products/{id}` | public |
| POST / GET | `/orders`, `/orders/{code}` | user (own orders) |
| POST | `/orders/{code}/cancel` | owner (pending) / admin |
| POST | `/ai/chat` | user, 20/min |
| POST / PATCH / DELETE | `/admin/products`, `/admin/products/{id}` | admin |
| POST | `/admin/products/{id}/ai-content?apply=false` | admin |
| PATCH | `/admin/orders/{code}/status` | admin |
| GET | `/admin/agent-runs` | admin |

Errors: `401`, `403`, `404`, `409`, `422` (validation or business rule), `429`, `502`/`503` (AI provider).

## Running

**Docker** (PostgreSQL + API + nginx serving the React build):

```bash
docker compose up --build        # http://localhost:8080
```

**Local**:

```bash
cd backend
python -m venv .venv && . .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env
alembic upgrade head && python -m app.seed
uvicorn app.main:app --reload                  # http://localhost:8000/docs

cd ../frontend
npm install && npm run dev                     # http://localhost:5173 (proxies /api)
```

Demo accounts (password `password123`): `customer@shopagent.test`, `admin@shopagent.test`.

## Tests

```bash
cd backend && pytest          # 40 tests
cd frontend && npm test       # 8 tests
```

CI runs: ruff (lint + format), pytest on SQLite, Alembic migrations + pytest on PostgreSQL, ESLint,
TypeScript, Vitest, production build, then builds the Docker images, starts the stack and smoke-tests
login and the assistant through nginx. A test also checks that the hand-written migration matches the models.

## License

MIT
