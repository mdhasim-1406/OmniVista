# Synapse

> AI-powered incident root cause analysis. Errors go in, a 7-stage reasoning
> pipeline finds the cause, and the system learns for next time.

![Dashboard](docs/screenshots/dashboard.png)

---

## What It Does

Synapse receives error logs, classifies their severity using a fast cheap LLM,
gathers context from GitHub commits and past fix history, generates and verifies
root cause hypotheses using a reasoning LLM, and stores confirmed fixes for
future retrieval. Every step is tracked — which model, how many tokens, how
much it cost, and what the AI was thinking.

## Watch It Work

```
🔍 Submitting error to Synapse...
📋 Incident created: 6daef602-9f04-47a3-a686-30cbd7ebaec4
🚀 Investigation started: f5313315-abf0-4561-b2ad-dcae176426f8

⏳ CLASSIFICATION
   ├── Model: meta-llama/llama-3.3-70b-instruct:free
   ├── Action: Classified error severity and category
   ├── Cost: $0.0001
   └── Duration: 3578ms

⏳ MEMORY_LOOKUP
   ├── Model: fallback
   ├── Action: Found 4 similar past incidents for reference
   ├── Cost: $0.0000
   └── Duration: 888ms

⏳ CONTEXT_GATHERING
   ├── Model: fallback
   ├── Action: Context gathering degraded: repository data unavailable
   ├── Cost: $0.0000
   └── Duration: 545ms

⏳ HYPOTHESIS_GENERATION
   ├── Model: meta-llama/llama-3.3-70b-instruct:free
   ├── Action: Generated 3 hypotheses
   ├── Cost: $0.0001
   └── Duration: 11680ms

⏳ HYPOTHESIS_VERIFICATION
   ├── Model: meta-llama/llama-3.3-70b-instruct:free
   ├── Action: Verified hypothesis #1: confirmed
   ├── Cost: $0.0001
   └── Duration: 3774ms

⏳ HYPOTHESIS_VERIFICATION
   ├── Model: meta-llama/llama-3.3-70b-instruct:free
   ├── Action: Verified hypothesis #2: inconclusive
   ├── Cost: $0.0001
   └── Duration: 4160ms

⏳ HYPOTHESIS_VERIFICATION
   ├── Model: meta-llama/llama-3.3-70b-instruct:free
   ├── Action: Verified hypothesis #3: inconclusive
   ├── Cost: $0.0001
   └── Duration: 3360ms

⏳ ROOT_CAUSE_SYNTHESIS
   ├── Model: meta-llama/llama-3.3-70b-instruct:free
   ├── Action: Determined root cause
   ├── Cost: $0.0001
   └── Duration: 4122ms

⏳ LEARNING
   ├── Model: fallback
   ├── Action: Learning degraded: indexing failed
   ├── Cost: $0.0000
   └── Duration: 12ms

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
📊 Investigation Complete
   ├── Root Cause: Legacy adapter deprecation
   ├── Fix: Update the legacy adapter to a supported version
   ├── Confidence: 80.0%
   ├── Total Cost: $0.0005
   ├── Duration: 32145ms
   ├── Models Used: 1
   └── Trace Steps: 9
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
```

## The Reasoning Trace

This is the core showcase. Every investigation produces a step-by-step trace
of the AI's reasoning — visible in both the API and the dashboard.

![Reasoning Trace](docs/screenshots/reasoning_trace.png)

Each step shows:
- Which AI model was used
- What it decided and why
- How much it cost (down to $0.0001)
- How long it took (in milliseconds)

## How the Pipeline Works

```
Error In
  │
  ▼
┌──────────────────┐
│ 1. CLASSIFY      │  Fast model (Llama 3.3 70B) — $0.0001
│    Severity +    │  Determines: severity, category, language
│    category      │
└────────┬─────────┘
         ▼
┌──────────────────┐
│ 2. MEMORY LOOKUP │  ChromaDB vector search — $0.00
│    Search past   │  "Have we seen this before?"
│    fixes         │  If yes (>85% match) → skip to end
└────────┬─────────┘
         ▼
┌──────────────────┐
│ 3. CONTEXT       │  GitHub API — $0.00
│    Pull recent   │  Last 10 commits, diffs, dependency
│    commits       │  changes, config changes, risk scores
└────────┬─────────┘
         ▼
┌──────────────────┐
│ 4. HYPOTHESIZE   │  Reasoning model (DeepSeek R1) — $0.0001
│    Generate 3    │  Each with evidence, confidence score,
│    ranked causes │  affected files, reasoning chain
└────────┬─────────┘
         ▼
┌──────────────────┐
│ 5. VERIFY        │  Verification model — $0.0003
│    Test each     │  Cross-reference hypothesis against
│    hypothesis    │  actual code diffs: confirm/reject
└────────┬─────────┘
         ▼
┌──────────────────┐
│ 6. VERDICT       │  Reasoning model — $0.0001
│    Root cause +  │  Final synthesis: what broke, how to
│    fix suggestion│  fix it, confidence score
└────────┬─────────┘
         ▼
┌──────────────────┐
│ 7. LEARN         │  ChromaDB — $0.00
│    Store for     │  Index this fix so future similar
│    future        │  errors resolve instantly
└──────────────────┘
```

## What Makes This Different

| Feature | Typical "AI wrapper" | Synapse |
|---------|---------------------|---------|
| LLM usage | One model, one prompt | Multi-model routing by task + severity |
| Error handling | Crash on bad response | Self-correction loop with 3 retries + model fallback |
| Memory | None | RAG pipeline — past fixes retrieved via vector similarity |
| Cost control | Unlimited spend | Per-token tracking, monthly budget, auto-downgrade |
| Reliability | No protection | Circuit breakers on every external call |
| Observability | Raw text response | Full reasoning trace with per-step cost/duration |
| Output | Unstructured text | Enforced Pydantic schemas with validation |

## Architecture

```
┌─────────────────────────────────────────────────────┐
│                      Synapse                        │
│                                                     │
│  REST API ──→ Ingestion ──→ Triage ──→ Pipeline     │
│    ↕              ↕           ↕          ↕          │
│  WebSocket     Parsers     Rules +    7 Stages      │
│                Dedup        LLM         ↕           │
│                Fingerprint           Knowledge      │
│                                     (ChromaDB)      │
│                                                     │
│  External: OpenRouter (LLM)  │  GitHub (context)    │
│  Storage:  Supabase (PG)     │  Redis (cache/events)│
└─────────────────────────────────────────────────────┘
```

## Tech Stack

| Layer | Technology | Why |
|-------|-----------|-----|
| API | FastAPI | Async-native, auto-generated docs, Pydantic integration |
| Database | PostgreSQL (Supabase) | Reliable, hosted free tier, zero setup |
| Cache & Events | Redis | Response caching, pub/sub for real-time events, rate limiting |
| Vector Store | ChromaDB | Local embeddings for fix history, zero API cost |
| LLM Gateway | OpenRouter | Multi-model access through single API, free tier models |
| Frontend | React + TypeScript + Tailwind | Type-safe, fast development, modern UI |
| Logging | structlog | Structured JSON logs with correlation IDs |

## Screenshots

### Dashboard
![Dashboard](docs/screenshots/dashboard.png)

### Incident Detail
![Incident Detail](docs/screenshots/incident_detail.png)

### AI Reasoning Trace
![Reasoning Trace](docs/screenshots/reasoning_trace.png)

## Quick Start

### Prerequisites
- Python 3.12+
- Redis (`sudo apt install redis-server`)
- Node.js 18+ (for frontend)
- Free accounts: [Supabase](https://supabase.com) • [OpenRouter](https://openrouter.ai)

### Setup
```bash
git clone <repo-url> && cd synapse
cp .env.example .env
# Edit .env: add your Supabase DATABASE_URL and OPENROUTER_API_KEY

pip install -e ".[dev]"
make migrate
make seed
make run
```

Frontend (separate terminal):
```bash
cd frontend && npm install && npm run dev
```
Open http://localhost:5173

### Try It
```bash
# Submit an error
curl -X POST http://localhost:8001/api/v1/incidents \
  -H "Content-Type: application/json" \
  -d '{"raw_error":"psycopg2.OperationalError: connection refused"}'

# Trigger investigation
curl -X POST http://localhost:8001/api/v1/incidents/{id}/investigate

# Watch the AI reason step by step
curl http://localhost:8001/api/v1/investigations/{id}/trace | python3 -m json.tool
```

### API Documentation
Start the server and visit http://localhost:8001/docs for interactive Swagger docs.

## Project Structure

```
synapse/
├── src/
│   ├── api/v1/              # REST endpoints + WebSocket
│   ├── core/                # Config, database, Redis, middleware, exceptions
│   ├── models/              # SQLAlchemy ORM models
│   ├── schemas/             # Pydantic request/response schemas
│   ├── repositories/        # Data access layer + Unit of Work
│   ├── services/
│   │   ├── ingestion/       # Error parsing, fingerprinting, dedup
│   │   ├── triage/          # Rules engine + LLM classification
│   │   ├── investigation/   # 7-stage pipeline + trace builder
│   │   ├── knowledge/       # ChromaDB vector store + RAG
│   │   └── notification/    # WebSocket manager
│   ├── integrations/
│   │   ├── openrouter/      # LLM client, model router, fallback chain, cost tracker
│   │   └── github/          # Commit fetching, diff analysis, webhooks
│   ├── llm/                 # Orchestrator, structured output parser, prompts
│   └── workers/             # Background tasks + scheduler
├── frontend/                # React + TypeScript + Tailwind dashboard
├── tests/                   # 66 tests (unit + integration)
├── scripts/                 # seed.py, demo.py
├── docs/                    # Architecture, API reference, screenshots
└── alembic/                 # Database migrations
```

## Tests

```bash
make test          # 66 tests, <1 second
make test-unit     # Unit tests only
make lint          # Ruff + mypy
```

## Current Model Registry

| Role | Model | Cost | Used For |
|------|-------|------|----------|
| Classifier | meta-llama/llama-3.3-70b-instruct | Free | Error classification, severity |
| Reasoner | deepseek/deepseek-r1-0528 | Free | Hypothesis generation, root cause synthesis |
| Fallback | meta-llama/llama-3.3-70b-instruct | Free | Fallback for any failed model call |

---

Built as a demonstration of AI engineering: multi-model orchestration,
structured output enforcement, cost-aware routing, RAG retrieval,
circuit breaker resilience, and full observability — not just an API wrapper.