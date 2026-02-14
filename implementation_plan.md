SECTION 0: PROJECT IDENTITY & GUIDING PRINCIPLES
------------------------------------------------

### 0.1 What Synapse Is

Synapse is an automated contextual incident triage and root cause analysis system. It receives error logs from multiple sources (API, webhooks, polling), classifies their severity using a cheap fast LLM, gathers contextual evidence from GitHub commits and past fix history, generates and verifies root cause hypotheses using reasoning-capable LLMs, and learns from confirmed resolutions to improve future investigations. It exposes a REST API, a WebSocket for real-time investigation streaming, and a React dashboard for visualization.

### 0.2 Non-Negotiable Engineering Principles

-   Every external call must be protected. Circuit breakers on OpenRouter. Circuit breakers on GitHub. Retry with exponential backoff everywhere. Never let an external failure crash the system.
-   Every LLM call must produce structured output. Raw text is never acceptable as a final result. Every LLM response must be parsed into a Pydantic model. If parsing fails, the self-correction loop retries with error feedback. If all retries fail, a fallback model is tried. If everything fails, the failure is logged with full diagnostic data and the pipeline stage is marked as failed.
-   Cost awareness is mandatory. Every LLM call must be tracked: model used, input tokens, output tokens, cost in cents. The model router must always pick the cheapest model capable of the task. Monthly budget limits must be enforced.
-   Every investigation produces a trace. Every decision the system makes must be logged as a trace step: what stage, what action, what model, what the AI reasoned, what it concluded, how many tokens, how much it cost. This trace is the primary showcase feature.
-   Async everywhere. All I/O operations must be async. Database queries, HTTP calls, Redis operations --- all async. No blocking calls in the request path.
-   Separation of concerns is strict. API layer never contains business logic. Services never import from API layer. Repositories never contain business logic. Integrations never import from services. Dependencies flow inward only.

### 0.3 Dependency Flow (Who Can Import Whom)

text

```
api/ → services/ → repositories/ → models/
api/ → schemas/
services/ → integrations/
services/ → llm/
services/ → schemas/
llm/ → integrations/openrouter/
workers/ → services/
core/ → (imported by everyone)
utils/ → (imported by everyone)

NEVER: models/ → services/
NEVER: repositories/ → services/
NEVER: integrations/ → services/
NEVER: api/ → repositories/ (must go through services)
```

* * * * *

SECTION 1: PROJECT SCAFFOLDING
------------------------------

### 1.1 Root Files

File: `pyproject.toml`

-   Project name: `shadow-flow`
-   Python version: requires 3.11+
-   Dependencies (production):
    -   `fastapi` (latest stable) --- web framework
    -   `uvicorn[standard]` --- ASGI server
    -   `sqlalchemy[asyncio]` --- ORM with async support
    -   `asyncpg` --- PostgreSQL async driver
    -   `alembic` --- database migrations
    -   `pydantic` --- data validation (comes with FastAPI but pin it)
    -   `pydantic-settings` --- settings from env vars
    -   `httpx` --- async HTTP client for OpenRouter and GitHub
    -   `redis[hiredis]` --- Redis client with C speedup, use `redis.asyncio`
    -   `chromadb` --- vector store for fix history
    -   `structlog` --- structured JSON logging
    -   `python-dotenv` --- env file loading
    -   `tenacity` --- retry logic
    -   `tiktoken` --- token counting for OpenAI-compatible models
    -   `websockets` --- WebSocket support (FastAPI's built-in uses this)
-   Dependencies (dev):
    -   `pytest` --- testing
    -   `pytest-asyncio` --- async test support
    -   `pytest-cov` --- coverage
    -   `httpx` --- also used as test client for FastAPI (via `ASGITransport`)
    -   `factory-boy` --- test factories
    -   `ruff` --- linting and formatting
    -   `mypy` --- type checking
    -   `pre-commit` --- git hooks

File: `.env.example`

-   Document every required environment variable with comments explaining each:
    -   `DATABASE_URL` --- PostgreSQL connection string, format: `postgresql+asyncpg://user:pass@host:port/dbname`
    -   `REDIS_URL` --- Redis connection string, format: `redis://host:port/db_number`
    -   `OPENROUTER_API_KEY` --- API key from OpenRouter
    -   `OPENROUTER_BASE_URL` --- default `https://openrouter.ai/api/v1`
    -   `GITHUB_TOKEN` --- GitHub personal access token (optional, increases rate limits)
    -   `GITHUB_DEFAULT_REPO` --- default repo to analyze, format `owner/repo`
    -   `CHROMADB_PERSIST_DIR` --- directory for ChromaDB persistence, default `./chromadb_data`
    -   `LOG_LEVEL` --- logging level, default `INFO`
    -   `ENVIRONMENT` --- `development`, `staging`, or `production`
    -   `MONTHLY_BUDGET_CENTS` --- maximum monthly LLM spend in cents, default `1000` (10 dollars)
    -   `CORS_ORIGINS` --- comma-separated allowed origins, default `http://localhost:3000`
    -   `API_KEY` --- optional API key for protecting endpoints in production

File: `Makefile`

-   Define these targets:
    -   `make install` --- install dependencies using pip or poetry
    -   `make run` --- start FastAPI with uvicorn, reload enabled
    -   `make worker` --- start background worker process
    -   `make docker-up` --- docker compose up -d for infrastructure services
    -   `make docker-down` --- docker compose down
    -   `make migrate` --- run alembic upgrade head
    -   `make migration` --- create new alembic migration with autogenerate, accept a `name` variable
    -   `make test` --- run pytest with coverage
    -   `make test-unit` --- run only unit tests
    -   `make test-integration` --- run only integration tests
    -   `make lint` --- run ruff check and mypy
    -   `make format` --- run ruff format
    -   `make clean` --- remove pycache, coverage files, build artifacts
    -   `make seed` --- run a seed script that populates sample data for demo

File: `docker-compose.yml`

-   Define three infrastructure services:
    -   `postgres`: PostgreSQL 16 Alpine. Expose 5432. Volume for data persistence. Health check using `pg_isready`. Set database name, user, and password matching `.env.example`.
    -   `redis`: Redis 7 Alpine. Expose 6379. Volume for data persistence. Health check using `redis-cli ping`.
    -   `chromadb`: Use the official chroma image if available, OR skip this and use ChromaDB's embedded Python client with a volume mount. Decision: use embedded Python client (simpler). Just mount a volume `chromadb_data` for persistence.
-   Optionally define `app` and `worker` services that build from Dockerfile, depend on postgres and redis, mount source code for development.

File: `Dockerfile`

-   Multi-stage build. Stage 1: install dependencies. Stage 2: copy source, set working directory, expose 8000, run uvicorn.
-   Use `python:3.12-slim` as base.
-   Install system dependencies needed by `asyncpg` and `chromadb` (build-essential, libpq-dev if needed).
-   Copy `pyproject.toml` first, install dependencies, then copy source --- this optimizes Docker layer caching.

File: `alembic.ini`

-   Standard alembic config. Set `sqlalchemy.url` to empty (will be overridden by env config in `alembic/env.py`). Set `script_location` to `alembic`.

File: `alembic/env.py`

-   Import the SQLAlchemy `Base` from `src.models.base` so autogenerate can detect models.
-   Import all model files so they register with Base's metadata.
-   Read `DATABASE_URL` from environment. Replace `postgresql://` with `postgresql+asyncpg://` if needed.
-   Configure for async migrations using `run_async_migrations` pattern with `connectable = create_async_engine(url)`.

* * * * *

SECTION 2: CORE FOUNDATION LAYER (`src/core/`)
----------------------------------------------

This layer provides cross-cutting concerns used by every other layer.

### 2.1 Configuration (`src/core/config.py`)

Create a `Settings` class using `pydantic_settings.BaseSettings`.

Fields with their types, defaults, and validation:

-   `database_url`: `str`, no default, required. Add a validator that ensures it starts with `postgresql`.
-   `redis_url`: `str`, default `redis://localhost:6379/0`.
-   `openrouter_api_key`: `str`, no default, required. Mark as `SecretStr` type.
-   `openrouter_base_url`: `str`, default `https://openrouter.ai/api/v1`.
-   `github_token`: `str | None`, default `None`.
-   `github_default_repo`: `str | None`, default `None`.
-   `chromadb_persist_dir`: `str`, default `./chromadb_data`.
-   `log_level`: `str`, default `INFO`. Add a validator that uppercases it and checks it's one of DEBUG, INFO, WARNING, ERROR.
-   `environment`: `str`, default `development`. Validate it's one of development, staging, production.
-   `monthly_budget_cents`: `float`, default `1000.0`.
-   `cors_origins`: `list[str]`, default `["http://localhost:3000"]`. Accept as comma-separated string in env, parse in validator.
-   `api_key`: `str | None`, default `None`.

Add model_config with `env_file = ".env"`, `env_file_encoding = "utf-8"`, `case_sensitive = False`.

Create a module-level function `get_settings()` that uses `lru_cache` to return a singleton Settings instance.

### 2.2 Structured Logging (`src/core/logging.py`)

Configure `structlog` for structured JSON logging.

Create a `setup_logging(log_level: str)` function that:

-   Configures structlog processors chain: add log level, add timestamp (ISO format), add caller info, format for development (colored console) or production (JSON lines) based on environment.
-   Sets up stdlib logging integration so third-party library logs also go through structlog.
-   Returns nothing --- just configures the global logging state.

The processor chain should include:

1.  `structlog.contextvars.merge_contextvars` --- allows injecting context (like correlation_id) from middleware
2.  `structlog.processors.add_log_level`
3.  `structlog.processors.StackInfoRenderer`
4.  `structlog.processors.TimeStamper(fmt="iso")`
5.  `structlog.processors.format_exc_info`
6.  In development: `structlog.dev.ConsoleRenderer(colors=True)`
7.  In production: `structlog.processors.JSONRenderer()`

### 2.3 Exception Hierarchy (`src/core/exceptions.py`)

Define a clean exception hierarchy. Every exception class has `message: str` and optionally `details: dict`.

text

```
ShadowFlowError (base)
├── ConfigurationError
├── DatabaseError
├── ExternalServiceError
│   ├── OpenRouterError
│   │   ├── ModelNotAvailableError
│   │   ├── RateLimitError
│   │   ├── InsufficientBudgetError
│   │   └── InvalidResponseError
│   ├── GitHubError
│   │   ├── RepoNotFoundError
│   │   ├── AuthenticationError
│   │   └── RateLimitError (GitHub-specific)
│   └── CircuitOpenError
├── PipelineError
│   ├── PipelineStageError (includes stage_name)
│   └── PipelineAbortError (graceful stop)
├── StructuredOutputError
│   ├── JsonParsingError
│   ├── SchemaValidationError
│   └── MaxRetriesExceededError
├── IngestionError
│   ├── UnsupportedLogFormatError
│   └── DuplicateIncidentError (not really an error, but a signal)
└── NotFoundError
    ├── IncidentNotFoundError
    └── InvestigationNotFoundError
```

Each exception should carry:

-   `message` (human readable)
-   `error_code` (machine readable string like `OPENROUTER_RATE_LIMIT`)
-   `details` (optional dict with context)
-   `status_code` (HTTP status code for API responses, default 500)

### 2.4 Database Setup (`src/core/database.py`)

Create async SQLAlchemy engine and session management.

-   Create `async_engine` using `create_async_engine()` with the `database_url` from settings. Configure pool: `pool_size=10`, `max_overflow=20`, `pool_pre_ping=True`, `pool_recycle=3600`.
-   Create `async_session_factory` using `async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)`.
-   Create an async context manager `get_db_session()` that yields a session, commits on success, rollbacks on exception, and always closes.
-   Create a `check_db_health()` async function that executes `SELECT 1` and returns True/False.

### 2.5 Redis Setup (`src/core/redis.py`)

-   Create a `RedisManager` class that manages the connection pool.
-   Method `connect()`: creates an `redis.asyncio.from_url()` connection with `decode_responses=True`.
-   Method `disconnect()`: closes the connection pool.
-   Method `get_client()`: returns the redis client instance.
-   Method `health_check()`: sends PING, returns True/False.
-   Method `publish(channel, message)`: publish to a Redis pub/sub channel. Serialize message as JSON.
-   Method `subscribe(channel)`: subscribe and return an async iterator of messages.
-   Create a module-level `redis_manager` singleton instance.

### 2.6 Event Bus (`src/core/events.py`)

Build a simple in-process + Redis pub/sub event bus.

-   Define an `Event` base dataclass with fields: `event_type: str`, `data: dict`, `timestamp: str` (ISO), `correlation_id: str | None`.
-   Define specific event types as string constants:
    -   `INCIDENT_CREATED = "incident.created"`
    -   `INCIDENT_UPDATED = "incident.updated"`
    -   `INVESTIGATION_STARTED = "investigation.started"`
    -   `INVESTIGATION_STAGE_COMPLETED = "investigation.stage_completed"`
    -   `INVESTIGATION_COMPLETED = "investigation.completed"`
    -   `INVESTIGATION_FAILED = "investigation.failed"`
    -   `RESOLUTION_CREATED = "resolution.created"`
-   Create an `EventBus` class:
    -   Stores a dict of `event_type -> list[callable]` for local handlers.
    -   Method `subscribe_local(event_type, handler)`: register a local async handler.
    -   Method `emit(event)`: calls all local handlers for that event type AND publishes to Redis channel `shadowflow:events:{event_type}`.
    -   Method `start_redis_listener()`: background task that subscribes to `shadowflow:events:*` pattern and dispatches to local handlers. This is for the worker process to receive events from the API process.

### 2.7 Middleware (`src/core/middleware/`)

File: `correlation.py` --- Correlation ID Middleware

-   On every incoming request, check for `X-Correlation-ID` header. If present, use it. If not, generate a UUID4.
-   Store the correlation_id in `structlog.contextvars` so every log line automatically includes it.
-   Add it to the response headers as `X-Correlation-ID`.
-   Store it in `request.state.correlation_id` so endpoints can access it.

File: `error_handler.py` --- Global Exception Handler

-   Register exception handlers for:
    -   `ShadowFlowError` (and all subclasses): return JSON `{"error": {"code": error_code, "message": message, "details": details}}` with the appropriate HTTP status code.
    -   `RequestValidationError` (Pydantic/FastAPI validation): return 422 with formatted field errors.
    -   `Exception` (catch-all): log the full traceback, return 500 with generic message. In development, include the traceback in the response. In production, hide it.

File: `timing.py` --- Request Timing Middleware

-   Record `time.perf_counter()` at request start.
-   After response, calculate duration in milliseconds.
-   Log it with structlog: `request_completed`, include method, path, status_code, duration_ms.
-   Add `X-Response-Time-Ms` header to response.

File: `rate_limiter.py` --- Rate Limiting Middleware

-   Use Redis to implement a sliding window rate limiter.
-   Rate limit key: based on client IP (or API key if present).
-   Default limit: 100 requests per minute for general endpoints, 10 per minute for incident creation (to prevent abuse).
-   When rate limited, return 429 with `Retry-After` header.
-   Create a `rate_limit(limit: int, window_seconds: int)` dependency that can be applied per-endpoint.

### 2.8 Dependencies (`src/core/dependencies.py`)

Define FastAPI `Depends()` factories:

-   `get_db()` --- yields an async database session. Uses `get_db_session()` from database module.
-   `get_redis()` --- returns the Redis client from `redis_manager`.
-   `get_settings()` --- returns cached Settings instance.
-   `get_unit_of_work()` --- yields a `UnitOfWork` instance (described in repositories section).
-   `get_event_bus()` --- returns the global EventBus instance.
-   `verify_api_key()` --- if `settings.api_key` is set, check `X-API-Key` header matches. If not set, allow all requests. Return 401 if key is invalid.

* * * * *

SECTION 3: DATA LAYER (`src/models/`)
-------------------------------------

### 3.1 Base Model (`src/models/base.py`)

-   Create a `Base` using SQLAlchemy's `DeclarativeBase`.
-   Create a `TimestampMixin` that adds `created_at` (DateTime, default utcnow, not nullable) and `updated_at` (DateTime, default utcnow, onupdate utcnow, not nullable) to any model that uses it.
-   Create an `IDMixin` that adds `id` (UUID, primary key, default uuid4).
-   All models should inherit from `Base` and use both mixins.

### 3.2 Enums (`src/models/enums.py`)

Define Python enums (also used as SQLAlchemy enum types):

-   `Severity`: `LOW`, `MEDIUM`, `HIGH`, `CRITICAL`
-   `IncidentStatus`: `OPEN`, `INVESTIGATING`, `RESOLVED`, `DISMISSED`
-   `InvestigationStatus`: `QUEUED`, `RUNNING`, `COMPLETED`, `FAILED`, `ABORTED`
-   `StepType`: `CLASSIFICATION`, `MEMORY_LOOKUP`, `CONTEXT_GATHERING`, `HYPOTHESIS_GENERATION`, `HYPOTHESIS_VERIFICATION`, `ROOT_CAUSE_SYNTHESIS`, `LEARNING`
-   `TaskType`: `CLASSIFICATION`, `HYPOTHESIS_GENERATION`, `HYPOTHESIS_VERIFICATION`, `ROOT_CAUSE_SYNTHESIS`, `FIX_SUGGESTION`
-   `LogSource`: `API`, `WEBHOOK_GITHUB`, `WEBHOOK_CUSTOM`, `POLL`

### 3.3 Incident Model (`src/models/incident.py`)

Table name: `incidents`

Columns:

-   `id`: UUID, primary key, default uuid4
-   `fingerprint`: String(64), indexed, not nullable. Used for deduplication. Two errors with same fingerprint are the same error.
-   `title`: String(500), not nullable. Short description auto-generated from the error.
-   `raw_error`: Text, not nullable. The full original error text as received.
-   `parsed_error`: JSON, nullable. Structured parse of the error (extracted exception type, message, file, line number, stack frames).
-   `source`: SQLAlchemy Enum(LogSource), not nullable.
-   `severity`: SQLAlchemy Enum(Severity), nullable (set during triage).
-   `status`: SQLAlchemy Enum(IncidentStatus), default OPEN, not nullable.
-   `language`: String(50), nullable. Programming language detected from the error.
-   `framework`: String(100), nullable. Framework detected.
-   `repo_url`: String(500), nullable.
-   `branch`: String(200), nullable.
-   `occurrence_count`: Integer, default 1. Incremented on dedup.
-   `first_seen_at`: DateTime, default utcnow.
-   `last_seen_at`: DateTime, default utcnow. Updated on dedup.
-   `metadata_`: JSON, default empty dict. Flexible field for any additional context.

Relationships:

-   `investigations`: one-to-many to Investigation. Cascade all, delete-orphan.
-   `resolutions`: one-to-many to Resolution. Cascade all, delete-orphan.

Indexes:

-   Index on `fingerprint`.
-   Index on `severity`.
-   Index on `status`.
-   Index on `created_at` descending.
-   Composite index on `(status, severity)` for common filter queries.

### 3.4 Investigation Model (`src/models/investigation.py`)

Table name: `investigations`

Columns:

-   `id`: UUID, primary key, default uuid4
-   `incident_id`: UUID, foreign key to incidents.id, not nullable, indexed
-   `correlation_id`: String(36), indexed, not nullable. Ties all logs and traces together.
-   `status`: SQLAlchemy Enum(InvestigationStatus), default QUEUED
-   `root_cause`: Text, nullable. Final root cause determination.
-   `fix_suggestion`: Text, nullable. Suggested fix.
-   `confidence`: Float, nullable. 0.0 to 1.0 confidence in the root cause.
-   `total_cost_cents`: Float, default 0.0. Total LLM cost for this investigation.
-   `total_tokens`: Integer, default 0. Total tokens consumed.
-   `models_used`: JSON, default empty list. List of model IDs used.
-   `duration_ms`: Integer, nullable. Total investigation time.
-   `hypothesis_count`: Integer, default 0. How many hypotheses were generated.
-   `commits_analyzed`: Integer, default 0. How many commits were examined.
-   `similar_incidents_found`: Integer, default 0. How many past incidents matched.
-   `from_cache`: String(10), default "false". Values: "full" (entire resolution from cache), "partial" (some stages cached), "false" (no cache used).
-   `started_at`: DateTime, nullable.
-   `completed_at`: DateTime, nullable.
-   `error_message`: Text, nullable. If status is FAILED, the error message.

Relationships:

-   `incident`: many-to-one to Incident.
-   `trace_steps`: one-to-many to TraceStep. Cascade all, delete-orphan. Order by `sequence` ascending.
-   `hypotheses`: one-to-many to Hypothesis. Cascade all, delete-orphan.

### 3.5 TraceStep Model (`src/models/trace_step.py`)

Table name: `trace_steps`

This is the most important model for the showcase. Each row represents one step in the AI's reasoning process.

Columns:

-   `id`: UUID, primary key, default uuid4
-   `investigation_id`: UUID, foreign key to investigations.id, not nullable, indexed
-   `sequence`: Integer, not nullable. Order of execution (1, 2, 3...).
-   `stage`: SQLAlchemy Enum(StepType), not nullable. Which pipeline stage this belongs to.
-   `action`: String(200), not nullable. Human-readable action description. Examples: "Classifying error severity", "Searching fix history for similar errors", "Analyzing commit abc123 for dependency changes", "Generated hypothesis: likely caused by package upgrade".
-   `input_summary`: Text, nullable. Summary of what was sent to the LLM (not the full prompt --- that could be huge --- just a summary).
-   `result_summary`: Text, nullable. Short text summary of the result.
-   `result_data`: JSON, nullable. Full structured result data.
-   `model_used`: String(100), nullable. Which LLM model was used (null if no LLM call).
-   `tokens_used`: Integer, default 0.
-   `cost_cents`: Float, default 0.0.
-   `reasoning`: Text, nullable. The AI's chain-of-thought reasoning. This is the key field --- it shows WHY the AI made a decision.
-   `duration_ms`: Integer, nullable.
-   `was_cached`: Boolean, default False. Whether this result came from cache.
-   `self_correction_attempts`: Integer, default 0. How many times the self-correction loop ran.

Relationships:

-   `investigation`: many-to-one to Investigation.

### 3.6 Hypothesis Model (`src/models/hypothesis.py`)

Table name: `hypotheses`

Columns:

-   `id`: UUID, primary key, default uuid4
-   `investigation_id`: UUID, foreign key to investigations.id, not nullable, indexed
-   `rank`: Integer, not nullable. 1 = most likely, 2, 3...
-   `title`: String(500), not nullable. Short hypothesis statement.
-   `description`: Text, not nullable. Full explanation.
-   `confidence`: Float, not nullable. 0.0 to 1.0.
-   `evidence`: JSON, not nullable. List of evidence items: `[{"type": "commit", "id": "abc123", "relevance": "Changed database config"}, ...]`
-   `affected_files`: JSON, default empty list. List of file paths suspected.
-   `verification_status`: String(20), default "pending". Values: "pending", "confirmed", "rejected", "inconclusive".
-   `verification_reasoning`: Text, nullable. Why it was confirmed or rejected.

### 3.7 Resolution Model (`src/models/resolution.py`)

Table name: `resolutions`

Columns:

-   `id`: UUID, primary key, default uuid4
-   `incident_id`: UUID, foreign key to incidents.id, not nullable, indexed
-   `investigation_id`: UUID, foreign key to investigations.id, nullable
-   `root_cause`: Text, not nullable. The confirmed root cause.
-   `fix_applied`: Text, not nullable. What was done to fix it.
-   `fix_category`: String(100), nullable. Categorization of the fix type (e.g., "dependency_update", "config_change", "code_fix", "rollback").
-   `was_ai_correct`: String(10), nullable. "yes", "partial", "no" --- human feedback on AI accuracy.
-   `human_notes`: Text, nullable.
-   `resolved_at`: DateTime, default utcnow.
-   `indexed_in_vector_store`: Boolean, default False. Whether this resolution has been embedded and stored in ChromaDB.

### 3.8 CommitContext Model (`src/models/commit_context.py`)

Table name: `commit_contexts`

Caches GitHub commit data to avoid re-fetching.

Columns:

-   `id`: UUID, primary key, default uuid4
-   `investigation_id`: UUID, foreign key to investigations.id, nullable, indexed
-   `repo`: String(500), not nullable.
-   `commit_sha`: String(40), not nullable, indexed.
-   `author`: String(200), nullable.
-   `message`: String(1000), nullable.
-   `committed_at`: DateTime, nullable.
-   `files_changed`: JSON, default empty list. List of `{"filename": str, "status": str, "additions": int, "deletions": int}`.
-   `diff_summary`: Text, nullable. LLM-generated summary of the diff.
-   `has_dependency_change`: Boolean, default False. Whether requirements.txt, package.json, etc. changed.
-   `has_config_change`: Boolean, default False. Whether config files changed.
-   `raw_diff`: Text, nullable. The actual diff text (truncated if too long).

* * * * *

SECTION 4: PYDANTIC SCHEMAS (`src/schemas/`)
--------------------------------------------

### 4.1 Incident Schemas (`src/schemas/incident.py`)

-   `IncidentCreate`: For POST /incidents. Fields: `raw_error` (str, required, min_length=10), `source` (str, optional, default "api"), `repo_url` (str, optional), `branch` (str, optional), `metadata` (dict, optional, default empty dict).
-   `IncidentResponse`: Full incident representation for API responses. All fields from the model, plus computed fields: `investigation_count` (int), `latest_investigation_status` (str or null). Datetime fields serialized as ISO strings.
-   `IncidentListResponse`: `incidents: list[IncidentResponse]`, `total: int`, `page: int`, `page_size: int`.
-   `IncidentSummary`: Lightweight version for list views. Just id, title, severity, status, occurrence_count, last_seen_at.

### 4.2 Investigation Schemas (`src/schemas/investigation.py`)

-   `InvestigationResponse`: All investigation fields plus nested `trace_steps: list[TraceStepResponse]` and `hypotheses: list[HypothesisResponse]`.
-   `TraceStepResponse`: All trace step fields. The `reasoning` field is the key one.
-   `HypothesisResponse`: All hypothesis fields.
-   `InvestigationSummary`: id, incident_id, status, confidence, total_cost_cents, duration_ms, from_cache.

### 4.3 LLM Schemas (`src/schemas/llm.py`)

These are the schemas that enforce structured output from LLMs.

-   `ClassificationResult`: `severity` (Severity enum), `category` (str --- one of "runtime_error", "import_error", "syntax_error", "type_error", "connection_error", "timeout", "memory", "permission", "configuration", "unknown"), `language` (str), `framework` (str or null), `error_type` (str --- the specific exception class like "ValueError"), `one_line_summary` (str --- max 100 chars).

-   `HypothesisList`: `hypotheses: list[HypothesisItem]` where `HypothesisItem` has: `rank` (int, 1-3), `title` (str), `description` (str), `confidence` (float, 0-1), `evidence` (list[EvidenceItem]), `affected_files` (list[str]), `reasoning` (str --- the AI's chain of thought for this hypothesis).

-   `EvidenceItem`: `type` (str --- "commit", "log_pattern", "dependency_change", "config_change", "stack_trace"), `reference` (str --- commit SHA, file path, etc.), `relevance` (str --- why this evidence matters).

-   `VerificationResult`: `hypothesis_rank` (int), `status` (str --- "confirmed", "rejected", "inconclusive"), `reasoning` (str), `additional_evidence` (list[EvidenceItem]).

-   `RootCauseVerdict`: `root_cause` (str --- clear statement of what caused the error), `explanation` (str --- detailed explanation), `fix_suggestion` (str --- actionable fix), `confidence` (float, 0-1), `contributing_factors` (list[str] --- other factors that may have contributed), `prevention_advice` (str --- how to prevent this in future).

### 4.4 GitHub Schemas (`src/schemas/github.py`)

-   `CommitInfo`: `sha` (str), `message` (str), `author` (str), `timestamp` (str), `url` (str).
-   `DiffSummary`: `commit_sha` (str), `files_changed` (list[FileChange]), `has_dependency_change` (bool), `has_config_change` (bool), `total_additions` (int), `total_deletions` (int).
-   `FileChange`: `filename` (str), `status` (str --- added/modified/deleted), `additions` (int), `deletions` (int), `patch` (str or null --- the actual diff, truncated to 2000 chars).
-   `WebhookPayload`: fields for parsing GitHub webhook push events --- `ref` (str), `commits` (list), `repository` (dict with name, full_name, url).

### 4.5 API Schemas (`src/schemas/api.py`)

-   `HealthResponse`: `status` (str --- "healthy" or "degraded"), `checks` (dict with key per dependency: `{"postgres": "ok", "redis": "ok", "chromadb": "ok"}`), `version` (str), `uptime_seconds` (float).
-   `ErrorResponse`: `error` (dict with `code` (str), `message` (str), `details` (dict or null)).
-   `MetricsResponse`: `total_incidents` (int), `total_investigations` (int), `total_cost_cents` (float), `avg_investigation_duration_ms` (float), `model_usage` (dict --- model name to call count), `cache_hit_rate` (float), `investigations_by_status` (dict --- status to count).

* * * * *

SECTION 5: REPOSITORIES (`src/repositories/`)
---------------------------------------------

### 5.1 Base Repository (`src/repositories/base.py`)

Generic async CRUD repository. Parameterized by SQLAlchemy model type and Pydantic schema type.

Methods:

-   `__init__(self, session: AsyncSession)`: Store session.
-   `async get_by_id(id: UUID) -> Model | None`: Simple select by primary key.
-   `async get_all(skip: int = 0, limit: int = 50, order_by: str = "created_at", descending: bool = True) -> list[Model]`: Paginated list with ordering.
-   `async create(data: dict) -> Model`: Create from dict, add to session, flush (not commit --- UoW handles that), refresh to get DB-generated fields, return.
-   `async update(id: UUID, data: dict) -> Model | None`: Fetch, update fields from dict (skip None values), flush, refresh, return.
-   `async delete(id: UUID) -> bool`: Fetch and delete. Return True if found and deleted.
-   `async count(filters: dict | None = None) -> int`: Count with optional filters.
-   `async exists(filters: dict) -> bool`: Check if any record matches filters.

### 5.2 Incident Repository (`src/repositories/incident.py`)

Extends BaseRepository for Incident model.

Additional methods:

-   `async get_by_fingerprint(fingerprint: str) -> Incident | None`: Find existing incident by fingerprint for deduplication.
-   `async increment_occurrence(incident_id: UUID) -> Incident`: Increment `occurrence_count`, update `last_seen_at`, flush and return.
-   `async get_with_investigations(incident_id: UUID) -> Incident | None`: Eagerly load investigations relationship using selectinload.
-   `async get_open_incidents(skip, limit) -> list[Incident]`: Filter by status OPEN or INVESTIGATING, order by severity (CRITICAL first) then last_seen_at descending.
-   `async search(query: str, severity: Severity | None, status: IncidentStatus | None, skip, limit) -> tuple[list[Incident], int]`: Search by title or raw_error containing query. Return results and total count.

### 5.3 Investigation Repository (`src/repositories/investigation.py`)

Extends BaseRepository for Investigation model.

Additional methods:

-   `async get_with_traces(investigation_id: UUID) -> Investigation | None`: Eagerly load trace_steps and hypotheses.
-   `async get_latest_for_incident(incident_id: UUID) -> Investigation | None`: Get the most recent investigation for an incident.
-   `async get_by_correlation_id(correlation_id: str) -> Investigation | None`: Lookup by correlation ID.
-   `async update_status(investigation_id: UUID, status: InvestigationStatus, error_message: str | None = None)`: Update status, set completed_at if terminal status.
-   `async get_metrics() -> dict`: Aggregate queries for total count, avg duration, cost sum, status distribution.

### 5.4 Resolution Repository (`src/repositories/resolution.py`)

Extends BaseRepository for Resolution model.

Additional methods:

-   `async get_unindexed() -> list[Resolution]`: Get resolutions where `indexed_in_vector_store` is False. Used by the learning worker.
-   `async mark_indexed(resolution_id: UUID)`: Set `indexed_in_vector_store` to True.

### 5.5 Unit of Work (`src/repositories/unit_of_work.py`)

Implements the Unit of Work pattern to manage transactions across multiple repositories.

-   `UnitOfWork` class:
    -   `__init__(self, session_factory)`: Store session factory.
    -   Implements async context manager (`__aenter__`, `__aexit__`).
    -   On enter: create a new session, create repository instances passing the session: `self.incidents = IncidentRepository(session)`, `self.investigations = InvestigationRepository(session)`, `self.resolutions = ResolutionRepository(session)`.
    -   `async commit()`: commit the session.
    -   `async rollback()`: rollback the session.
    -   On exit: if exception occurred, rollback. Always close session.

* * * * *

SECTION 6: INTEGRATIONS (`src/integrations/`)
---------------------------------------------

### 6.1 OpenRouter Client (`src/integrations/openrouter/client.py`)

Async HTTP client for the OpenRouter API.

-   `OpenRouterClient` class:
    -   `__init__(self, api_key, base_url, timeout=60)`: Create an `httpx.AsyncClient` with base_url, auth header `Authorization: Bearer {api_key}`, timeout. Also create a `CircuitBreaker` instance for this client.
    -   `async complete(prompt, model, temperature=0.7, max_tokens=4096, system_prompt=None, correlation_id=None) -> LLMResponse`:
        -   Build the request payload: `{"model": model, "messages": [{"role": "system", "content": system_prompt}, {"role": "user", "content": prompt}], "temperature": temperature, "max_tokens": max_tokens}`.
        -   If system_prompt is None, omit the system message.
        -   Send POST to `/chat/completions` through the circuit breaker.
        -   Parse the response. Extract `choices[0].message.content`, `usage.prompt_tokens`, `usage.completion_tokens`.
        -   Return an `LLMResponse` dataclass with fields: `content` (str), `model_used` (str --- the actual model from response, which may differ from requested), `input_tokens` (int), `output_tokens` (int), `total_tokens` (int), `latency_ms` (int --- measured).
        -   Handle errors: 429 (rate limit) → raise RateLimitError with retry-after if available. 402 (payment) → raise InsufficientBudgetError. 503/502 (service down) → raise ModelNotAvailableError. Other errors → raise OpenRouterError.
        -   Log every call with structlog: model, tokens, latency, correlation_id.
    -   `async close()`: Close the httpx client.

### 6.2 Model Registry (`src/integrations/openrouter/models.py`)

-   Define `ModelSpec` as a frozen dataclass: `id` (str --- OpenRouter model ID), `name` (str --- display name), `cost_per_1k_input` (float --- dollars), `cost_per_1k_output` (float --- dollars), `context_window` (int), `supports_json_mode` (bool), `avg_latency_ms` (int), `reasoning_capability` (int --- 1-10 scale), `speed_tier` (str --- "fast", "medium", "slow").

-   Define the model registry as a dict mapping role names to ModelSpec:

    -   `"classifier"`: Llama 3.1 8B Instruct --- cheapest, fastest, good enough for classification.
    -   `"reasoner"`: DeepSeek R1 --- best reasoning, medium cost, slower.
    -   `"balanced"`: Claude 3.5 Sonnet --- good reasoning, JSON mode support, medium speed.
    -   `"fallback"`: Llama 3.1 70B Instruct --- mid-tier fallback.
-   Provide a function `get_model(role: str) -> ModelSpec` and `get_all_models() -> dict[str, ModelSpec]`.

### 6.3 Model Router (`src/integrations/openrouter/router.py`)

-   `ModelRouter` class:
    -   `__init__(self, monthly_budget_cents)`: Initialize with budget. Track `_total_spend_cents` (float), `_call_counts` (dict model_id → int), `_spend_log` (list of dicts).
    -   `select(task: TaskType, severity: Severity | None = None) -> ModelSpec`:
        -   Logic:
            -   CLASSIFICATION → always use "classifier" (cheapest)
            -   HYPOTHESIS_GENERATION → if severity is CRITICAL use "reasoner", else use "balanced"
            -   HYPOTHESIS_VERIFICATION → if severity is CRITICAL use "balanced", else use "classifier"
            -   ROOT_CAUSE_SYNTHESIS → always use "reasoner" (most important task)
            -   FIX_SUGGESTION → use "balanced"
        -   Before returning, check if budget allows it. If remaining budget < estimated cost for this call, downgrade to next cheaper model. If even cheapest model is too expensive, raise InsufficientBudgetError.
    -   `get_fallback_chain(primary: ModelSpec) -> list[ModelSpec]`: Return all other models ordered by reasoning_capability descending, excluding the primary.
    -   `record_spend(model: ModelSpec, input_tokens: int, output_tokens: int) -> float`: Calculate cost, add to total spend, append to spend log, log warning if budget is getting low (< 20% remaining), return cost in cents.
    -   `get_spend_summary() -> dict`: Total spend, remaining budget, per-model breakdown.

### 6.4 Fallback Chain (`src/integrations/openrouter/fallback_chain.py`)

-   `FallbackChain` class:
    -   `__init__(self, client: OpenRouterClient, models: list[ModelSpec])`: Store client and ordered list of models to try.
    -   `async execute(prompt, temperature, max_tokens, system_prompt, correlation_id) -> LLMResponse`:
        -   Try each model in order. If a model fails with a retryable error (rate limit, model unavailable, timeout), log the failure and try the next model.
        -   If a model fails with a non-retryable error (auth, payment), raise immediately.
        -   If all models fail, raise an error that includes all individual failures.
        -   Return the response from the first model that succeeds.
        -   The returned LLMResponse must indicate which model actually succeeded.

### 6.5 Cost Tracker (`src/integrations/openrouter/cost_tracker.py`)

-   `CostTracker` class:
    -   Uses Redis to persist cost data across restarts.
    -   `async record(investigation_id, model_id, input_tokens, output_tokens, cost_cents)`: Store in Redis hash `shadowflow:costs:{year}:{month}` and also append to a list `shadowflow:costs:log`.
    -   `async get_monthly_spend() -> float`: Sum all costs for current month from Redis.
    -   `async get_investigation_cost(investigation_id) -> float`: Sum costs for a specific investigation.
    -   `async get_model_usage() -> dict`: Per-model call count and total cost.

### 6.6 OpenRouter Rate Limiter (`src/integrations/openrouter/rate_limiter.py`)

-   Per-model rate limiter using Redis.
-   OpenRouter has different rate limits per model. Implement a token bucket or sliding window per model ID.
-   `async acquire(model_id: str) -> bool`: Check if we can make a call. If not, return False (or wait).
-   `async wait_and_acquire(model_id: str, timeout: float = 30.0)`: Wait until a slot is available or timeout.

### 6.7 GitHub Client (`src/integrations/github/client.py`)

-   `GitHubClient` class:
    -   `__init__(self, token: str | None, timeout=30)`: Create `httpx.AsyncClient` with base_url `https://api.github.com`, auth header if token provided, `Accept: application/vnd.github.v3+json`. Create a CircuitBreaker instance.
    -   `async get_recent_commits(repo: str, branch: str = "main", count: int = 10) -> list[CommitInfo]`: GET `/repos/{repo}/commits?sha={branch}&per_page={count}`. Parse into CommitInfo list.
    -   `async get_commit_diff(repo: str, sha: str) -> DiffSummary`: GET `/repos/{repo}/commits/{sha}`. Parse the files array into FileChange list. Determine `has_dependency_change` by checking if any changed file is in a set of known dependency files (requirements.txt, pyproject.toml, package.json, go.mod, Cargo.toml, pom.xml, Gemfile, etc.). Determine `has_config_change` by checking for known config files (.env, config.yaml, docker-compose.yml, nginx.conf, etc.). Truncate each file's patch to 2000 characters.
    -   `async get_file_content(repo: str, path: str, ref: str = "main") -> str`: GET `/repos/{repo}/contents/{path}?ref={ref}`. Decode base64 content.
    -   `async close()`: Close httpx client.
    -   Handle rate limiting: parse `X-RateLimit-Remaining` and `X-RateLimit-Reset` headers. If remaining is 0, wait until reset time or raise error.

### 6.8 GitHub Diff Analyzer (`src/integrations/github/diffs.py`)

Pure Python logic, no API calls.

-   `analyze_diff(diff_summary: DiffSummary) -> DiffAnalysis`:
    -   `DiffAnalysis` dataclass: `has_dependency_change` (bool), `dependency_changes` (list[str] --- which dependency files changed), `has_config_change` (bool), `config_changes` (list[str]), `has_migration` (bool --- looks for files in migrations/ or alembic/), `hotspot_files` (list[str] --- files with most changes), `change_categories` (list[str] --- "refactor", "feature", "fix", "dependency", "config", "test"), `risk_score` (float 0-1 --- heuristic based on number of files changed, dependency changes, config changes).
    -   Logic for risk_score: start at 0.1. Add 0.2 if dependencies changed. Add 0.2 if config changed. Add 0.1 per 5 files changed (cap at 0.3). Add 0.1 if migrations present. Cap total at 1.0.

### 6.9 GitHub Webhook Handler (`src/integrations/github/webhooks.py`)

-   `verify_signature(payload_body: bytes, signature_header: str, secret: str) -> bool`: Verify GitHub webhook HMAC-SHA256 signature.
-   `parse_push_event(payload: dict) -> WebhookPayload`: Extract relevant fields from GitHub push webhook payload.

* * * * *

SECTION 7: LLM ENGINEERING LAYER (`src/llm/`)
---------------------------------------------

### 7.1 Prompt Builder (`src/llm/prompt_builder.py`)

-   `PromptBuilder` class with static methods for constructing prompts.

-   `build_classification_prompt(raw_error: str) -> tuple[str, str]`: Returns (system_prompt, user_prompt).

    -   System prompt: "You are an error classification expert. You analyze software errors and classify them precisely. Always respond with valid JSON matching the provided schema."
    -   User prompt: Include the raw error text. Ask the AI to identify severity (LOW/MEDIUM/HIGH/CRITICAL), category, language, framework, error type, and a one-line summary. Include the JSON schema. Include rules for severity classification:
        -   CRITICAL: Data loss, security breach, entire service down, unhandled crash in production
        -   HIGH: Major feature broken, significant performance degradation, affecting multiple users
        -   MEDIUM: Feature partially broken, workaround exists, non-critical service degraded
        -   LOW: Cosmetic issue, deprecation warning, minor logging error, test failure
-   `build_hypothesis_prompt(raw_error: str, classification: dict, commits: list[dict], similar_fixes: list[dict]) -> tuple[str, str]`: Returns (system, user).

    -   System prompt: "You are a senior software engineer performing root cause analysis. You examine errors alongside recent code changes to identify what likely caused the issue. Think step by step. Consider multiple possibilities and rank them by likelihood."
    -   User prompt: Structure it with clear sections:
        -   "## Error" --- the raw error
        -   "## Classification" --- the classification result
        -   "## Recent Commits" --- for each commit: SHA, message, author, timestamp, files changed, whether it touched dependencies or config
        -   "## Similar Past Incidents" --- if any similar incidents were found and how they were resolved
        -   "## Task" --- Generate exactly 3 hypotheses ranked by likelihood. For each, provide evidence from the commits, affected files, confidence score, and your reasoning.
        -   Include the JSON schema.
-   `build_verification_prompt(hypothesis: dict, commit_diff: str, error: str) -> tuple[str, str]`:

    -   System prompt: "You are verifying a hypothesis about what caused a software error. You will be given the hypothesis, the specific code diff, and the error. Determine if the hypothesis is confirmed, rejected, or inconclusive."
    -   User prompt: Show the hypothesis, the actual diff content, and the error. Ask for a structured verification result.
-   `build_verdict_prompt(error: str, classification: dict, verified_hypotheses: list[dict], context: dict) -> tuple[str, str]`:

    -   System prompt: "You are delivering a final root cause analysis verdict. Synthesize all evidence and verification results into a clear, actionable conclusion."
    -   User prompt: All the evidence gathered so far. Ask for root cause, explanation, fix suggestion, confidence, contributing factors, and prevention advice.
-   `with_json_schema(prompt: str, schema_json: str) -> str`: Append the schema to any prompt with clear instructions: "Respond ONLY with valid JSON matching this exact schema. No markdown code blocks. No explanations before or after the JSON."

### 7.2 Structured Output Parser (`src/llm/structured_output.py`)

This is the self-correction loop. Detailed logic:

-   `StructuredOutputParser` class:
    -   `__init__(self, llm_client, max_retries=3, fallback_model=None)`.

    -   `async parse(prompt, system_prompt, schema: Type[T], model, correlation_id, temperature=0.1) -> tuple[T, ParseMetadata]`:

        -   `ParseMetadata` dataclass: `attempts` (int), `corrections` (list[dict]), `model_used` (str), `total_tokens` (int), `fell_back` (bool), `final_strategy` (str --- which extraction strategy worked: "direct", "code_block", "brace_extraction").

        -   Phase 1: Try primary model --- call `_try_parse_loop()` with primary model. If succeeds, return.

        -   Phase 2: Try fallback model --- if Phase 1 failed and fallback_model is set and different from primary, try `_try_parse_loop()` with fallback model.

        -   Phase 3: Raise --- if both fail, raise MaxRetriesExceededError with full diagnostic info (all corrections, all raw responses).

    -   `async _try_parse_loop(prompt, system_prompt, schema, model, temperature, correlation_id, meta) -> T | None`:

        -   Loop up to `max_retries` times:
            -   Call LLM with current prompt.
            -   Update meta.total_tokens.
            -   Call `_try_extract_and_validate(raw_text, schema)`. If succeeds, return the parsed object.
            -   If fails, generate correction prompt: include the validation errors and the raw response (truncated to 2000 chars). Set the correction prompt as the new prompt for next iteration.
            -   Log each correction attempt.
        -   Return None if all retries exhausted.
    -   `_try_extract_and_validate(raw: str, schema: Type[T]) -> tuple[T, str] | None`:

        -   Returns tuple of (parsed_object, strategy_name) or None.
        -   Strategy 1 "direct": Try `schema.model_validate_json(raw.strip())`.
        -   Strategy 2 "code_block": Use regex to find content between triple backticks (with or without "json" language tag). Try parsing that.
        -   Strategy 3 "brace_extraction": Find the first `{` in the raw text. Walk through the string tracking brace depth. When depth returns to 0, extract that substring. Try parsing it.
        -   Strategy 4 "partial_repair": If the JSON is almost valid (e.g., trailing comma, missing closing brace), try simple repairs: strip trailing commas before `}` or `]`, add missing closing braces. Try parsing.
        -   Each strategy is tried in order. First success wins. Return None if all fail.
    -   `_get_validation_errors(raw: str, schema: Type[T]) -> str`: Try to parse as JSON first. If valid JSON but fails schema validation, return the Pydantic validation error messages. If invalid JSON, return the JSON parse error. This detailed error message is sent back to the LLM for self-correction.

### 7.3 LLM Orchestrator (`src/llm/orchestrator.py`)

The high-level coordinator for all LLM interactions.

-   `LLMOrchestrator` class:
    -   `__init__(self, client: OpenRouterClient, router: ModelRouter, cost_tracker: CostTracker)`:

    -   `async classify(raw_error: str, correlation_id: str) -> tuple[ClassificationResult, TraceData]`:

        -   Use router to select model for CLASSIFICATION task.
        -   Build classification prompt.
        -   Use StructuredOutputParser to get ClassificationResult.
        -   Record spend via cost_tracker.
        -   Build TraceData (model used, tokens, cost, latency).
        -   Return (result, trace_data).
    -   `async generate_hypotheses(raw_error, classification, commits, similar_fixes, severity, correlation_id) -> tuple[HypothesisList, TraceData]`:

        -   Use router to select model for HYPOTHESIS_GENERATION (passing severity for routing decision).
        -   Build hypothesis prompt.
        -   Use StructuredOutputParser to get HypothesisList.
        -   Record spend. Build trace. Return.
    -   `async verify_hypothesis(hypothesis, commit_diff, raw_error, severity, correlation_id) -> tuple[VerificationResult, TraceData]`:

        -   Use router to select model for HYPOTHESIS_VERIFICATION.
        -   Build verification prompt.
        -   Parse. Record. Return.
    -   `async synthesize_verdict(raw_error, classification, verified_hypotheses, context, correlation_id) -> tuple[RootCauseVerdict, TraceData]`:

        -   Use router to select model for ROOT_CAUSE_SYNTHESIS.
        -   Build verdict prompt.
        -   Parse. Record. Return.
    -   For every method: wrap in try/except. On OpenRouterError, try fallback chain. On StructuredOutputError, log full diagnostics and re-raise. Always return trace data even on failure.

### 7.4 Token Counter (`src/llm/token_counter.py`)

-   `estimate_tokens(text: str, model: str = "gpt-4") -> int`: Use `tiktoken` to estimate token count. Different models use different tokenizers but tiktoken's cl100k_base is a reasonable approximation for most. If tiktoken doesn't have the exact model, use cl100k_base as default.
-   `will_fit_context(text: str, model: ModelSpec, reserved_for_output: int = 2000) -> bool`: Check if text + reserved output tokens fits within the model's context window.
-   `truncate_to_fit(text: str, max_tokens: int) -> str`: Truncate text to fit within max_tokens. Truncate from the middle, keeping the beginning and end (errors often have important info at both ends). Insert a `\n... [truncated] ...\n` marker in the middle.

### 7.5 Response Cache (`src/llm/response_cache.py`)

-   `ResponseCache` class using Redis:
    -   `async get(prompt_hash: str) -> str | None`: Check Redis key `shadowflow:llm_cache:{prompt_hash}`.
    -   `async set(prompt_hash: str, response: str, ttl_seconds: int = 3600)`: Store in Redis with TTL.
    -   `hash_prompt(prompt: str, model: str, temperature: float) -> str`: SHA256 hash of concatenated prompt + model + str(temperature). This ensures identical prompts to the same model with same temperature return cached results.
    -   Only cache classification results (which are deterministic). Never cache hypothesis generation or reasoning (which should consider fresh context each time).

### 7.6 Prompt Templates (`src/llm/prompts/`)

Each file contains the actual prompt template strings as module-level constants. Not f-strings --- use `.format()` or template strings with named placeholders so they can be tested.

File: `classify.py`

-   `CLASSIFY_SYSTEM_PROMPT`: The system prompt for classification.
-   `CLASSIFY_USER_PROMPT_TEMPLATE`: Template with placeholder `{raw_error}` and `{json_schema}`.

File: `hypothesize.py`

-   `HYPOTHESIZE_SYSTEM_PROMPT`
-   `HYPOTHESIZE_USER_PROMPT_TEMPLATE`: Placeholders for `{raw_error}`, `{classification}`, `{commits}`, `{similar_fixes}`, `{json_schema}`.

File: `verify.py`

-   `VERIFY_SYSTEM_PROMPT`
-   `VERIFY_USER_PROMPT_TEMPLATE`: Placeholders for `{hypothesis}`, `{diff}`, `{raw_error}`, `{json_schema}`.

File: `verdict.py`

-   `VERDICT_SYSTEM_PROMPT`
-   `VERDICT_USER_PROMPT_TEMPLATE`: Placeholders for `{raw_error}`, `{classification}`, `{verified_hypotheses}`, `{context_summary}`, `{json_schema}`.

File: `fix_suggest.py`

-   `FIX_SYSTEM_PROMPT`
-   `FIX_USER_PROMPT_TEMPLATE`: For generating fix suggestions.

* * * * *

SECTION 8: SERVICES (BUSINESS LOGIC) (`src/services/`)
------------------------------------------------------

### 8.1 Ingestion Service (`src/services/ingestion/`)

File: `service.py` --- IngestionService

-   `__init__(self, uow: UnitOfWork, event_bus: EventBus, parsers: list[BaseParser], fingerprinter: Fingerprinter, enricher: Enricher)`.

-   `async ingest(raw_error: str, source: LogSource, repo_url: str | None, branch: str | None, metadata: dict) -> tuple[Incident, bool]`:

    -   Returns (incident, is_new). If deduped against existing, is_new is False.
    -   Step 1: Parse --- Try each parser in order. Use the first one that successfully parses the error. If none succeed, use the generic parser (which just wraps the raw text in a minimal structure). The parse result is a `ParsedError` dataclass with fields: `error_type` (str), `error_message` (str), `file_path` (str or null), `line_number` (int or null), `stack_frames` (list[StackFrame] or null), `language_hint` (str or null).
    -   Step 2: Fingerprint --- Generate a fingerprint from the parsed error. The fingerprint should be stable (same error → same fingerprint) but not too broad (different errors → different fingerprints).
    -   Step 3: Dedup --- Check if an incident with this fingerprint already exists. If yes: increment occurrence_count, update last_seen_at, return (existing_incident, False). If no: continue.
    -   Step 4: Enrich --- Add any metadata the enricher can extract (normalize timestamps, detect language if not already detected, etc.).
    -   Step 5: Create --- Create new Incident record via UoW. Generate a title from the parsed error (format: `[{error_type}] {error_message[:100]}`).
    -   Step 6: Emit Event --- Emit INCIDENT_CREATED event with incident_id and severity=None (not yet triaged).
    -   Step 7: Return --- Return (new_incident, True).

File: `parsers/base.py` --- BaseParser

Abstract base class:

-   `def can_parse(self, raw_error: str) -> bool`: Check if this parser can handle this error format.
-   `def parse(self, raw_error: str) -> ParsedError`: Parse and return structured result.

File: `parsers/python_traceback.py`

-   `can_parse`: Check if the text contains "Traceback (most recent call last)" or matches Python traceback patterns.
-   `parse`: Use regex to extract:
    -   The exception type (last line before the error message, like "ValueError", "ImportError").
    -   The error message (the text after the exception type on the last line).
    -   Stack frames: each `File "...", line N, in function_name` entry. Extract file path, line number, function name, and the code line.
    -   Set `language_hint = "python"`.

File: `parsers/javascript_error.py`

-   `can_parse`: Check for patterns like `TypeError:`, `ReferenceError:`, `at Object.<anonymous>`, `at Module._compile`, common Node.js patterns, or browser console error patterns.
-   `parse`: Extract error type, message, and stack frames (format: `at functionName (file:line:col)`).
-   Set `language_hint = "javascript"`.

File: `parsers/generic_log.py`

-   `can_parse`: Always returns True. This is the fallback parser.
-   `parse`: Try to extract any error-like patterns. Look for common keywords (ERROR, FATAL, Exception, Error, FAILED). Extract the first line as the title. If no structure can be detected, set error_type to "UnknownError" and error_message to the first 200 characters.

File: `fingerprinter.py` --- Fingerprinter

-   `generate(parsed_error: ParsedError, raw_error: str) -> str`:
    -   Build a fingerprint string from stable error components:
        -   If we have error_type and error_message: use `{error_type}:{normalized_message}`.
        -   Normalize the message by: removing file-specific paths (replace absolute paths with just filenames), removing line numbers, removing memory addresses (0x...), removing timestamps, removing UUIDs, lowercasing.
        -   If we have stack frames: include the top 3 frame function names.
    -   SHA256 hash the fingerprint string. Return first 16 hex characters. This gives us collision-resistant 64-bit fingerprints.

File: `enricher.py` --- Enricher

-   `enrich(parsed_error: ParsedError, raw_error: str, metadata: dict) -> dict`:
    -   Detect language if parser didn't: look for language-specific patterns in the raw error.
    -   Detect framework: look for Django, Flask, FastAPI, Express, Next.js, React, Spring, Rails patterns in stack traces or error messages.
    -   Normalize any timestamps found in the error to UTC ISO format.
    -   Return enriched metadata dict.

### 8.2 Triage Service (`src/services/triage/`)

File: `service.py` --- TriageService

-   `__init__(self, uow: UnitOfWork, llm_orchestrator: LLMOrchestrator, rules_engine: RulesEngine, event_bus: EventBus)`.

-   `async triage(incident_id: UUID, correlation_id: str) -> ClassificationResult`:

    -   Step 1: Fetch the incident.
    -   Step 2: Rules-based pre-check --- Use the RulesEngine first (zero cost). If it can determine severity confidently (e.g., "OutOfMemoryError" is always CRITICAL, "DeprecationWarning" is always LOW), use that and skip LLM.
    -   Step 3: LLM Classification --- If rules engine returned inconclusive, call `llm_orchestrator.classify()`.
    -   Step 4: Update incident with severity, language, framework from classification.
    -   Step 5: Emit INCIDENT_UPDATED event.
    -   Step 6: If severity is HIGH or CRITICAL, automatically queue an investigation (emit INVESTIGATION_STARTED event or directly trigger via event bus).
    -   Step 7: Return classification result.

File: `rules_engine.py` --- RulesEngine

-   Hard-coded rules that don't need an LLM:
    -   `OutOfMemoryError`, `MemoryError` → CRITICAL
    -   `SegmentationFault`, `SIGSEGV` → CRITICAL
    -   `DatabaseError`, `OperationalError` (with connection keywords) → HIGH
    -   `ImportError`, `ModuleNotFoundError` → MEDIUM
    -   `DeprecationWarning`, `PendingDeprecationWarning` → LOW
    -   `SyntaxError` → HIGH (code is broken)
    -   `PermissionError`, `403` → HIGH
    -   `FileNotFoundError` → MEDIUM
    -   `TimeoutError`, `ConnectionTimeout` → HIGH
-   `evaluate(parsed_error: ParsedError, raw_error: str) -> Severity | None`: Returns severity if confidently determined, None if LLM should decide.

### 8.3 Investigation Service (`src/services/investigation/`)

File: `service.py` --- InvestigationService

The orchestrator for the entire investigation pipeline.

-   `__init__(self, uow, pipeline: InvestigationPipeline, event_bus, notification_service)`.

-   `async investigate(incident_id: UUID, correlation_id: str) -> Investigation`:

    -   Step 1: Fetch incident (with error if not found).
    -   Step 2: Update incident status to INVESTIGATING.
    -   Step 3: Create Investigation record in DB with status QUEUED.
    -   Step 4: Build initial StageContext with incident data.
    -   Step 5: Update investigation status to RUNNING. Record started_at.
    -   Step 6: Emit INVESTIGATION_STARTED event.
    -   Step 7: Run the pipeline: `ctx = await self._pipeline.run(ctx)`.
    -   Step 8: On success --- extract results from ctx, update Investigation record: root_cause, fix_suggestion, confidence, total_cost, total_tokens, models_used, hypothesis_count, commits_analyzed, similar_incidents_found, from_cache, duration_ms. Set status to COMPLETED, completed_at to now.
    -   Step 9: Persist all trace steps from ctx.trace_steps into TraceStep records.
    -   Step 10: Persist all hypotheses from ctx into Hypothesis records.
    -   Step 11: Emit INVESTIGATION_COMPLETED event (data includes investigation_id, confidence, cost).
    -   Step 12: Send real-time notification via WebSocket.
    -   Step 13: On failure (exception) --- set investigation status to FAILED, store error_message, emit INVESTIGATION_FAILED event.
    -   Step 14: Return the Investigation record.

File: `pipeline.py` --- InvestigationPipeline

Already described in architecture. Key implementation details:

-   Constructor receives an ordered list of BaseStage implementations.
-   The `run(ctx)` method executes stages sequentially.
-   Each stage can mutate the context and pass it forward.
-   If a stage's `should_execute()` returns False, it's skipped (logged as skipped).
-   If a stage raises `PipelineAbortError`, the pipeline stops gracefully (not an error --- the stage decided no further investigation is needed, e.g., memory lookup found a cached resolution).
-   If a stage raises any other exception: log it, call `stage.rollback(ctx)`, and for non-CRITICAL incidents continue to next stage. For CRITICAL incidents, raise `PipelineStageError` (which will cause the investigation to be marked as FAILED).
-   After each stage completes, emit INVESTIGATION_STAGE_COMPLETED event with stage name and summary.

File: `stages/base.py` --- BaseStage

Already described. Abstract methods: `name` (property), `should_execute(ctx)`, `execute(ctx)`, `rollback(ctx)`.

File: `stages/classify.py` --- ClassifyStage

-   `name`: "classification"
-   `should_execute`: Always True (unless classification already exists in context, which happens if triage already ran).
-   `execute`:
    -   Call `llm_orchestrator.classify(ctx.raw_error, ctx.correlation_id)`.
    -   Store classification in `ctx.classification`.
    -   Set `ctx.severity` from classification.
    -   Add trace step: stage="CLASSIFICATION", action="Classified error severity and category", result=classification dict, include model used, tokens, cost, and the AI's reasoning (if the model outputs thinking).
    -   Return ctx.
-   `rollback`: Nothing to rollback.

File: `stages/memory_lookup.py` --- MemoryLookupStage

-   `name`: "memory_lookup"
-   `should_execute`: Always True.
-   `execute`:
    -   Call `knowledge_service.search_similar(ctx.raw_error, ctx.classification)`.
    -   If a match is found with confidence > 0.85:
        -   Store the cached resolution in ctx.
        -   Set `ctx.root_cause` and `ctx.fix_suggestion` from the cached resolution.
        -   Add trace step: action="Found highly similar past incident with confirmed resolution", reasoning="This error matches incident #{id} with {similarity}% similarity. The confirmed fix was: {fix}".
        -   Raise `PipelineAbortError("Resolution found in fix history with high confidence")` --- this gracefully stops the pipeline. The investigation will be marked as completed with `from_cache = "full"`.
    -   If partial matches found (confidence 0.5-0.85):
        -   Store them in `ctx.similar_incidents`.
        -   Add trace step: action=f"Found {N} similar past incidents for reference", result=list of similar incident summaries.
    -   If no matches:
        -   Add trace step: action="No similar past incidents found in knowledge base".
    -   Return ctx.
-   `rollback`: Nothing.

File: `stages/context_gather.py` --- ContextGatherStage

-   `name`: "context_gathering"
-   `should_execute`: True only if `ctx.repo_url` or default repo is configured. If no repo, skip with trace step explaining "No repository configured, skipping commit analysis".
-   `execute`:
    -   Step 1: Fetch last 10 commits from GitHub via `github_client.get_recent_commits()`.
    -   Step 2: For each commit, get the diff summary via `github_client.get_commit_diff()`.
    -   Step 3: Use `DiffAnalyzer` to analyze each diff for dependency changes, config changes, risk score.
    -   Step 4: Store all commit data in `ctx.commits`.
    -   Step 5: Sort commits by risk_score descending. The commit most likely to cause issues goes first.
    -   Step 6: Add trace step for the overall context gathering: action="Gathered context from last {N} commits", result includes list of commits with their risk scores.
    -   Step 7: If any commit has dependency changes, add a specific trace step: action="Detected dependency change in commit {sha}", reasoning="Dependency changes in {files} are a common source of errors. Prioritizing this commit for analysis."
    -   Step 8: If any commit has config changes, add a similar trace step.
    -   Step 9: Store the commit contexts in DB (CommitContext records) for caching.
    -   Return ctx.
-   `rollback`: Nothing critical. Log that context gathering was incomplete.

File: `stages/hypothesize.py` --- HypothesizeStage

-   `name`: "hypothesis_generation"
-   `should_execute`: Always True (if pipeline reaches here).
-   `execute`:
    -   Build the hypothesis prompt using all accumulated context: raw error, classification, commits (with diffs), similar past incidents.
    -   Call `llm_orchestrator.generate_hypotheses()`.
    -   Store the hypotheses list in `ctx.hypotheses`.
    -   Set `ctx.hypothesis_count`.
    -   Add trace step for each hypothesis: action=f"Generated hypothesis #{rank}: {title}", result=hypothesis dict, reasoning=the AI's reasoning for this hypothesis.
    -   Return ctx.
-   `rollback`: Nothing.

File: `stages/verify.py` --- VerifyStage

-   `name`: "hypothesis_verification"
-   `should_execute`: True if ctx.hypotheses is not empty.
-   `execute`:
    -   For each hypothesis (up to top 3):
        -   Identify the most relevant commit for this hypothesis (from its evidence).
        -   Fetch the specific diff for that commit (may already be cached in ctx.commits).
        -   Call `llm_orchestrator.verify_hypothesis()` with the hypothesis, the diff, and the original error.
        -   Update hypothesis with verification result: status, reasoning.
        -   Add trace step: action=f"Verified hypothesis #{rank}: {status}", reasoning=verification reasoning, model_used.
    -   Store verified hypotheses in `ctx.verified_hypotheses`.
    -   Return ctx.
-   `rollback`: Nothing.

File: `stages/verdict.py` --- VerdictStage

-   `name`: "root_cause_synthesis"
-   `should_execute`: Always True if pipeline reaches here.
-   `execute`:
    -   Call `llm_orchestrator.synthesize_verdict()` with all accumulated evidence.
    -   Store root cause, fix suggestion, confidence in ctx.
    -   Add trace step: action="Determined root cause", result=verdict dict, reasoning=the AI's final synthesis reasoning.
    -   Return ctx.
-   `rollback`: Nothing.

File: `stages/learn.py` --- LearnStage

-   `name`: "learning"
-   `should_execute`: True if investigation completed successfully with confidence > 0.5.
-   `execute`:
    -   Store the error + root cause + fix as a new entry in the knowledge base vector store. This allows future similar errors to be resolved faster (via memory_lookup stage).
    -   The entry is stored as "pending" --- it will be confirmed when a human marks the resolution as correct.
    -   Add trace step: action="Indexed findings in knowledge base for future reference", reasoning=f"Stored with embedding. Future similar errors will benefit from this analysis."
    -   Return ctx.
-   `rollback`: Remove the vector store entry if it was added.

File: `context_engine.py` --- ContextEngine

A helper that aggregates context from multiple sources into a unified format for prompts.

-   `build_context_summary(commits, similar_incidents, classification, metadata) -> str`:
    -   Produce a clean, formatted string summarizing all available context.
    -   This string is included in LLM prompts.
    -   Format sections with headers, bullet points for commits, summarize similar incidents.
    -   Truncate if total length exceeds token limits.

File: `trace_builder.py` --- TraceBuilder

-   Helper class that manages building trace steps during an investigation.
-   `add_step(stage, action, result, model_used, tokens, cost, reasoning, duration_ms)`: Append to internal list, auto-increment sequence number.
-   `get_steps() -> list[dict]`: Return all steps.
-   `get_summary() -> str`: Generate a human-readable summary of the entire investigation trace.

### 8.4 Knowledge Service (`src/services/knowledge/`)

File: `service.py` --- KnowledgeService

-   `__init__(self, vector_store: VectorStore, resolution_repo: ResolutionRepository)`.

-   `async search_similar(raw_error: str, classification: dict | None, limit: int = 5) -> list[SimilarIncident]`:

    -   Generate an embedding for the error text (or a normalized version of it).
    -   Query ChromaDB for nearest neighbors.
    -   Return results with similarity scores.
    -   `SimilarIncident` dataclass: `incident_id`, `similarity_score` (float 0-1), `root_cause`, `fix_applied`, `was_verified` (bool --- whether a human confirmed the fix).
-   `async store_resolution(incident_id, raw_error, root_cause, fix_applied, classification)`:

    -   Generate embedding for `"{raw_error} | {root_cause}"`.
    -   Store in ChromaDB with metadata: incident_id, classification, fix_applied, timestamp.
    -   The combined text ensures both the error and the fix are searchable.
-   `async get_patterns(limit: int = 10) -> list[ErrorPattern]`:

    -   Query for the most commonly occurring error types/categories.
    -   Return patterns with occurrence count.

File: `vector_store.py` --- VectorStore

Wraps ChromaDB with proper abstraction.

-   `__init__(self, persist_dir: str, collection_name: str = "fix_history")`:

    -   Initialize ChromaDB persistent client.
    -   Get or create the collection.
-   `async add(id: str, text: str, metadata: dict)`:

    -   ChromaDB handles embedding generation internally (default embedding function).
    -   Add document to collection.
-   `async search(query: str, n_results: int = 5, where: dict | None = None) -> list[SearchResult]`:

    -   Query the collection.
    -   Return SearchResult list with: id, text, metadata, distance (similarity score).
-   `async delete(id: str)`:

    -   Remove document from collection.
-   `async count() -> int`:

    -   Return total documents in collection.

Note: ChromaDB operations are synchronous. Wrap them in `asyncio.to_thread()` to avoid blocking the event loop.

File: `embeddings.py`

-   If using ChromaDB's default embedding function (sentence-transformers), this file may just document the choice.
-   Alternative: use OpenRouter to generate embeddings via an embedding model. Define `generate_embedding(text: str) -> list[float]`. But for cost reasons, prefer local embeddings via ChromaDB's default.

### 8.5 Notification Service (`src/services/notification/`)

File: `service.py` --- NotificationService

-   `__init__(self, websocket_manager: WebSocketManager)`.
-   `async notify_investigation_update(investigation_id, event_type, data)`: Send to all WebSocket clients subscribed to this investigation.
-   `async notify_new_incident(incident)`: Broadcast to all connected clients.

File: `channels/websocket.py` --- WebSocketManager

-   Manages active WebSocket connections.
-   `connections`: dict mapping investigation_id to set of WebSocket connections.
-   `async connect(websocket, investigation_id)`: Accept WebSocket, add to connections.
-   `async disconnect(websocket, investigation_id)`: Remove from connections.
-   `async send_to_investigation(investigation_id, message: dict)`: Send JSON message to all connections for this investigation.
-   `async broadcast(message: dict)`: Send to all connected clients.

* * * * *

SECTION 9: API LAYER (`src/api/`)
---------------------------------

### 9.1 Router Setup (`src/api/router.py`)

-   Create a `v1_router` using `APIRouter(prefix="/api/v1")`.
-   Include all endpoint routers: incidents, investigations, knowledge, webhooks, health, metrics, ws.

### 9.2 Health Endpoint (`src/api/v1/health.py`)

-   `GET /health` --- returns HealthResponse.
    -   Check PostgreSQL: execute `SELECT 1`.
    -   Check Redis: PING.
    -   Check ChromaDB: try a heartbeat or count operation.
    -   If all pass: status "healthy". If any fail: status "degraded" with details about which check failed.
    -   Include app version (from settings or hardcoded), uptime (track app start time).

### 9.3 Incidents Endpoint (`src/api/v1/incidents.py`)

-   `POST /incidents` --- Create/ingest a new incident.

    -   Request body: `IncidentCreate` schema.
    -   Call `ingestion_service.ingest()`.
    -   If new incident: trigger triage as a background task. Return 201 with IncidentResponse.
    -   If duplicate: return 200 with existing IncidentResponse (with updated occurrence_count). Include `X-Deduplicated: true` header.
    -   After returning the response, the background task should:
        1.  Run triage (classify severity).
        2.  If severity is HIGH/CRITICAL, queue an investigation.
-   `GET /incidents` --- List incidents with filtering and pagination.

    -   Query params: `page` (int, default 1), `page_size` (int, default 20, max 100), `severity` (optional filter), `status` (optional filter), `search` (optional text search).
    -   Return `IncidentListResponse` with pagination metadata.
-   `GET /incidents/{incident_id}` --- Get incident detail.

    -   Include investigation count and latest investigation status.
    -   Return 404 if not found.
-   `POST /incidents/{incident_id}/investigate` --- Manually trigger an investigation.

    -   Generate a correlation_id.
    -   Start investigation as a background task.
    -   Return 202 Accepted with `{"investigation_id": uuid, "correlation_id": uuid, "message": "Investigation queued"}`.
-   `PATCH /incidents/{incident_id}` --- Update incident (e.g., change status to DISMISSED).

    -   Only allow updating: status, severity (manual override), metadata.

### 9.4 Investigations Endpoint (`src/api/v1/investigations.py`)

-   `GET /investigations/{investigation_id}` --- Get full investigation with trace.

    -   Include nested trace_steps and hypotheses.
    -   Return 404 if not found.
-   `GET /investigations/{investigation_id}/trace` --- Get just the reasoning trace.

    -   Return list of TraceStepResponse.
    -   This is the showcase endpoint --- each step shows what the AI decided and why.
-   `GET /incidents/{incident_id}/investigations` --- List all investigations for an incident.

    -   Return list of InvestigationSummary.

### 9.5 Knowledge Endpoint (`src/api/v1/knowledge.py`)

-   `POST /knowledge/resolutions` --- Submit a confirmed resolution (human feedback).

    -   Request body: `incident_id`, `root_cause`, `fix_applied`, `was_ai_correct` (optional), `human_notes` (optional).
    -   Create Resolution record.
    -   Trigger background task to index in vector store.
    -   Return 201.
-   `GET /knowledge/similar` --- Search for similar past errors.

    -   Query param: `error` (str) --- the error text to search for.
    -   Returns list of similar incidents with fixes.
-   `GET /knowledge/patterns` --- Get recurring error patterns.

    -   Returns aggregated patterns.

### 9.6 Webhooks Endpoint (`src/api/v1/webhooks.py`)

-   `POST /webhooks/github` --- Receive GitHub push webhooks.
    -   Verify signature (if webhook secret is configured).
    -   Parse the push event.
    -   This is informational --- when a push happens, the system could proactively check if any recent errors might be related to the new commits.
    -   For the MVP: just store the commit info and log it. In advanced mode: if there are any OPEN incidents, re-run context gathering with the new commits.
    -   Return 200.

### 9.7 Metrics Endpoint (`src/api/v1/metrics.py`)

-   `GET /metrics` --- System metrics and LLM cost tracking.
    -   Total incidents (by status breakdown).
    -   Total investigations (by status breakdown).
    -   Total LLM cost this month.
    -   Average investigation duration.
    -   Model usage breakdown (calls per model, cost per model).
    -   Cache hit rate.
    -   Top error categories.

### 9.8 WebSocket Endpoint (`src/api/v1/ws.py`)

-   `WebSocket /ws/investigations/{investigation_id}` --- Real-time investigation streaming.
    -   On connect: validate investigation exists. Add client to WebSocketManager.
    -   Stream messages as investigation progresses. Each message is a JSON object: `{"type": "stage_completed" | "investigation_completed" | "investigation_failed", "data": {...}}`.
    -   On disconnect: remove client from WebSocketManager.

* * * * *

SECTION 10: BACKGROUND WORKERS (`src/workers/`)
-----------------------------------------------

### 10.1 Worker Manager (`src/workers/manager.py`)

-   `WorkerManager` class:

    -   Subscribes to Redis events (INCIDENT_CREATED, INVESTIGATION_STARTED).
    -   When INCIDENT_CREATED: enqueue triage task.
    -   When INVESTIGATION_STARTED (or when severity is HIGH/CRITICAL after triage): enqueue investigation task.
    -   Can run as a separate process (`python -m src.workers.manager`).
    -   Has its own event loop and database connections.
    -   Implements graceful shutdown on SIGTERM/SIGINT.
-   Implementation approach: Use Redis Streams (XADD/XREAD) or simple Redis pub/sub for task communication between API process and worker process. Redis Streams is preferred because it has message acknowledgment and consumer groups, ensuring tasks aren't lost.

### 10.2 Task: Investigate (`src/workers/tasks/investigate.py`)

-   `async run_investigation(incident_id: UUID, correlation_id: str)`:
    -   Create all necessary service instances (with their dependencies).
    -   Call `investigation_service.investigate(incident_id, correlation_id)`.
    -   Handle any top-level errors, log them.

### 10.3 Task: Ingest (`src/workers/tasks/ingest.py`)

-   `async run_triage(incident_id: UUID, correlation_id: str)`:
    -   Call `triage_service.triage(incident_id, correlation_id)`.

### 10.4 Task: Learn (`src/workers/tasks/learn.py`)

-   `async index_resolution(resolution_id: UUID)`:
    -   Fetch the resolution and its incident.
    -   Call `knowledge_service.store_resolution()`.
    -   Mark resolution as indexed.

### 10.5 Scheduler (`src/workers/scheduler.py`)

-   Periodic tasks (use asyncio.sleep loops or a simple scheduler):
    -   Every 5 minutes: check for OPEN incidents that haven't been triaged (edge case recovery).
    -   Every hour: clean up old investigations in RUNNING status that have been stuck for > 30 minutes --- mark them as FAILED with "timed out" message.
    -   Every day: generate a summary of the day's incidents and costs.

* * * * *

SECTION 11: UTILITIES (`src/utils/`)
------------------------------------

### 11.1 Retry (`src/utils/retry.py`)

-   Use `tenacity` to create reusable retry decorators.
-   `retry_with_backoff(max_retries=3, initial_wait=1, max_wait=30, retryable_exceptions=(Exception,))`: Returns a tenacity retry decorator with exponential backoff, jitter, and specific exception filtering.
-   `async_retry_with_backoff(...)`: Async version.
-   Log each retry attempt.

### 11.2 Circuit Breaker (`src/utils/circuit_breaker.py`)

Already described in architecture section. Full implementation details:

-   Three states: CLOSED (normal), OPEN (rejecting), HALF_OPEN (testing).
-   Transition logic:
    -   CLOSED → OPEN: when `failure_count >= failure_threshold`.
    -   OPEN → HALF_OPEN: when `reset_timeout` seconds have passed since last failure.
    -   HALF_OPEN → CLOSED: when a test call succeeds.
    -   HALF_OPEN → OPEN: when a test call fails.
-   Thread-safe (use asyncio.Lock).
-   Log all state transitions.

### 11.3 Hashing (`src/utils/hashing.py`)

-   `fingerprint_error(text: str) -> str`: Normalize text (remove volatile parts) and return SHA256 hash.
-   `hash_prompt(prompt: str, model: str, temperature: float) -> str`: Hash for LLM response caching.

### 11.4 Time Utilities (`src/utils/time.py`)

-   `utc_now() -> datetime`: Timezone-aware UTC now.
-   `format_iso(dt: datetime) -> str`: Format as ISO 8601 string.
-   `elapsed_ms(start: float) -> int`: Calculate milliseconds elapsed from `time.perf_counter()` start.

### 11.5 Text Utilities (`src/utils/text.py`)

-   `truncate(text: str, max_length: int, suffix: str = "...") -> str`: Truncate with suffix.
-   `truncate_middle(text: str, max_length: int) -> str`: Keep beginning and end, insert `\n[...truncated...]\n` in middle.
-   `sanitize_for_prompt(text: str) -> str`: Remove any prompt injection attempts (characters that look like prompt delimiters), excessive whitespace, null bytes.
-   `extract_code_block(text: str) -> str | None`: Extract content from markdown code blocks.

* * * * *

SECTION 12: APP FACTORY (`src/main.py`)
---------------------------------------

Create a `create_app()` function (factory pattern for testability):

1.  Load settings via `get_settings()`.
2.  Call `setup_logging(settings.log_level)`.
3.  Create FastAPI app with title "Shadow-Flow", version "1.0.0", description.
4.  Add CORS middleware with settings.cors_origins.
5.  Add custom middleware: CorrelationMiddleware, TimingMiddleware, ErrorHandlerMiddleware.
6.  Add startup event handler:
    -   Initialize database engine. Run a health check query.
    -   Initialize Redis connection. Run a ping check.
    -   Initialize ChromaDB client.
    -   Initialize OpenRouter client.
    -   Initialize GitHub client.
    -   Log "Shadow-Flow started" with environment info.
7.  Add shutdown event handler:
    -   Close OpenRouter client.
    -   Close GitHub client.
    -   Close Redis connection.
    -   Dispose database engine.
    -   Log "Shadow-Flow shutdown".
8.  Include the v1_router.
9.  Return the app.

Store initialized services in `app.state` so they can be accessed via dependencies:

-   `app.state.db_session_factory`
-   `app.state.redis_manager`
-   `app.state.openrouter_client`
-   `app.state.github_client`
-   `app.state.event_bus`
-   `app.state.chromadb_client`

* * * * *

SECTION 13: FRONTEND (`frontend/`)
----------------------------------

### 13.1 Setup

-   React 18+ with TypeScript.
-   Vite for bundling.
-   Tailwind CSS for styling.
-   Zustand for state management (lightweight, no boilerplate).
-   React Router for navigation.
-   React Query (TanStack Query) for API data fetching and caching.

### 13.2 API Client (`frontend/src/api/`)

File: `client.ts`

-   Create an axios (or fetch-based) API client with base URL `http://localhost:8000/api/v1`.
-   Include request/response interceptors for error handling.
-   Methods mirroring backend endpoints: `getIncidents()`, `createIncident()`, `getInvestigation()`, `getTrace()`, `getMetrics()`, `getHealth()`, `submitResolution()`, `searchSimilar()`.

File: `types.ts`

-   TypeScript interfaces matching every Pydantic schema: `Incident`, `Investigation`, `TraceStep`, `Hypothesis`, `Resolution`, `HealthResponse`, `MetricsResponse`, etc.
-   Use the same field names as the Python schemas.

### 13.3 Pages

Dashboard Page (`pages/Dashboard.tsx`)

-   Top bar: health status indicator (green dot if healthy, yellow if degraded), total cost this month, active investigations count.
-   Main content: two columns.
    -   Left column (wider): Recent incidents list. Each incident card shows: severity badge (color-coded), title, status, occurrence count, time since last seen. Click to navigate to incident detail.
    -   Right column: Quick stats --- incidents by severity pie chart (use a simple library or just colored bars), top error categories, recent investigations with status.

Incident Detail Page (`pages/IncidentPage.tsx`)

-   Header: title, severity badge, status, occurrence count, first/last seen.
-   Actions: "Investigate" button (if no active investigation), "Dismiss" button, "Mark Resolved" button.
-   Tabs:
    -   "Raw Error" tab: show the full raw error in a monospace code block.
    -   "Investigations" tab: list of past investigations with status, confidence, cost.
    -   "Investigation Detail" (expanded): the reasoning trace (THE SHOWCASE --- described below).

Investigation Detail --- Reasoning Trace Component (`components/investigation/ReasoningTrace.tsx`)

-   This is the most important UI component. It shows the step-by-step AI reasoning.
-   Display as a vertical timeline. Each step is a card in the timeline.
-   Each step card shows:
    -   Step number and stage name (with an icon: magnifying glass for classification, brain for hypothesis, check for verification, etc.).
    -   Action description in bold.
    -   Model used (small badge).
    -   Tokens used and cost (small text).
    -   Duration.
    -   Expandable section: "Reasoning" --- shows the AI's chain-of-thought in a slightly styled text block.
    -   Expandable section: "Result Data" --- shows the structured result as formatted JSON.
-   Use subtle animation: steps appear one at a time as they complete (when using WebSocket for live updates).
-   Color-code steps: green for completed successfully, yellow for skipped, red for failed, blue for cached.

Hypothesis Cards (`components/investigation/HypothesisCard.tsx`)

-   Show each hypothesis as a card with:
    -   Rank badge (1, 2, 3).
    -   Title.
    -   Confidence bar (visual percentage bar).
    -   Verification status badge (confirmed ✓, rejected ✗, inconclusive ?).
    -   Expandable: evidence list, affected files, reasoning.

Commit Correlation (`components/investigation/CommitCorrelation.tsx`)

-   Show the commits that were analyzed.
-   Highlight commits that the AI identified as likely causes.
-   Show risk score as a colored indicator.
-   Link to GitHub commit page.

Knowledge Page (`pages/KnowledgePage.tsx`)

-   Search interface: paste an error, find similar past incidents.
-   List of confirmed resolutions.
-   Pattern display: most common error types, trends.

Metrics Page (or section in Dashboard)

-   Total LLM cost this month (prominently displayed).
-   Cost per investigation (average, min, max).
-   Model usage breakdown (bar chart).
-   Investigation success rate.
-   Average investigation duration.
-   Cache hit rate.

### 13.4 WebSocket Integration (`hooks/useWebSocket.ts`)

-   Custom hook that connects to `ws://localhost:8000/ws/investigations/{id}`.
-   Manages connection lifecycle (connect, reconnect on failure, disconnect on unmount).
-   Exposes: `isConnected`, `lastMessage`, `messages` (array of all received messages).
-   Used in the investigation detail page to show live trace updates.

### 13.5 State Management (`stores/incidentStore.ts`)

-   Zustand store for client-side state:
    -   `incidents: Incident[]`
    -   `selectedIncident: Incident | null`
    -   `activeInvestigation: Investigation | null`
    -   `liveTraceSteps: TraceStep[]` (populated via WebSocket)
    -   Actions: `setIncidents`, `addIncident`, `updateIncident`, `setActiveInvestigation`, `addTraceStep`.

* * * * *

SECTION 14: TESTING STRATEGY
----------------------------

### 14.1 Test Setup (`tests/conftest.py`)

-   Create a test PostgreSQL database (use a separate database name or use an in-memory SQLite for simpler tests --- but SQLite won't support all PostgreSQL features, so prefer a real test database).
-   Create fixtures:
    -   `db_session`: async database session that rolls back after each test.
    -   `test_client`: `httpx.AsyncClient` with the FastAPI app (using `ASGITransport`).
    -   `mock_openrouter`: Mock the OpenRouter client to return predetermined responses without making real API calls.
    -   `mock_github`: Mock the GitHub client.
    -   `sample_incident`: A pre-created incident in the test database.
    -   `sample_investigation`: A pre-created investigation with trace steps.
    -   `event_bus`: A test event bus that records emitted events.

### 14.2 Test Factories (`tests/factories.py`)

-   `IncidentFactory`: Generates realistic test incidents with different error types (Python traceback, JS error, generic).
-   `InvestigationFactory`: Generates investigations with configurable status, cost, etc.
-   `TraceStepFactory`: Generates trace steps.

### 14.3 Unit Tests

`test_parsers.py`

-   Test Python traceback parser with various traceback formats (single exception, chained exceptions, multiline error messages, syntax errors with caret indicator).
-   Test JavaScript error parser with Node.js and browser error formats.
-   Test generic parser with unstructured log text.
-   Test that parsers correctly report `can_parse()` for their formats and return False for others.

`test_fingerprinter.py`

-   Test that identical errors produce identical fingerprints.
-   Test that different errors produce different fingerprints.
-   Test that the same error with different file paths/line numbers produces the same fingerprint.
-   Test that the same error with different variable values produces the same fingerprint.

`test_structured_output.py`

-   Test direct JSON parsing.
-   Test extracting JSON from markdown code blocks.
-   Test extracting JSON with brace matching.
-   Test self-correction loop: mock LLM to return bad JSON first, then good JSON on retry.
-   Test all retries exhausted: verify MaxRetriesExceededError is raised with diagnostic info.
-   Test fallback to secondary model.

`test_fallback_chain.py`

-   Test successful first model.
-   Test first model fails, second succeeds.
-   Test all models fail.
-   Test non-retryable error stops the chain immediately.

`test_model_router.py`

-   Test each task type routes to expected model.
-   Test severity-based routing (CRITICAL vs LOW).
-   Test budget enforcement (insufficient budget downgrades to cheaper model).

`test_pipeline.py`

-   Test full pipeline with mocked stages.
-   Test stage skip (should_execute returns False).
-   Test pipeline abort (PipelineAbortError from memory lookup).
-   Test stage failure with rollback.
-   Test context flows through all stages correctly.

`test_circuit_breaker.py`

-   Test normal operation (CLOSED state).
-   Test transition to OPEN after threshold failures.
-   Test OPEN state rejects calls.
-   Test transition to HALF_OPEN after timeout.
-   Test recovery from HALF_OPEN to CLOSED.
-   Test re-opening from HALF_OPEN on failure.

`test_rules_engine.py`

-   Test each hardcoded rule matches expected severity.
-   Test unknown errors return None (defer to LLM).

`test_prompt_builder.py`

-   Test each prompt template produces valid output with all placeholders filled.
-   Test schema injection.
-   Test truncation when input is too long.

### 14.4 Integration Tests

`test_investigation_flow.py`

-   Test the full investigation flow end-to-end with mocked external services (OpenRouter and GitHub are mocked, but database and Redis are real).
-   Submit an error via API, verify incident is created, triage runs, investigation completes, trace steps are recorded.

`test_knowledge_service.py`

-   Test storing and searching resolutions in ChromaDB.
-   Test similarity search returns correct results.
-   Test that indexed fixes are found by memory lookup stage.

### 14.5 E2E Tests

`test_full_pipeline.py`

-   Complete test with a realistic Python error, mocked GitHub returning realistic commits, mocked OpenRouter returning realistic LLM responses.
-   Verify the full trace from classification through to root cause verdict.
-   Verify costs are tracked correctly.

`test_api_endpoints.py`

-   Test every API endpoint for correct response format, status codes, pagination, error handling.

* * * * *

SECTION 15: DOCUMENTATION
-------------------------

### 15.1 `README.md`

Structure:

1.  Project name, one-line description, badges (Python version, license).
2.  What It Does --- 3-sentence description with a screenshot or GIF of the dashboard.
3.  Architecture Diagram --- the ASCII diagram from earlier or a proper image.
4.  Key Features --- bullet list: multi-model orchestration, self-correction, RAG pipeline, reasoning trace, cost tracking, real-time streaming.
5.  Tech Stack --- table of technologies and why each was chosen.
6.  Quick Start --- step by step: clone, copy .env, docker compose up, make migrate, make run, open browser.
7.  API Documentation --- link to auto-generated FastAPI docs at /docs.
8.  Project Structure --- the folder tree with one-line descriptions.
9.  How the Investigation Pipeline Works --- the 7-stage pipeline description with a flow diagram.
10. Demo --- how to trigger a demo investigation with sample errors.

### 15.2 `docs/architecture.md`

-   Detailed architecture document.
-   Component descriptions.
-   Data flow diagrams.
-   Technology decisions and rationale.

### 15.3 `docs/investigation-pipeline.md`

-   Deep dive into each stage.
-   Example inputs and outputs for each stage.
-   How the context flows.

### 15.4 `docs/api-reference.md`

-   Every endpoint with request/response examples.
-   Or just point to FastAPI's auto-generated Swagger docs.

* * * * *

SECTION 16: DEMO AND SEED DATA
------------------------------

### 16.1 Seed Script (`scripts/seed.py`)

Create a script that populates the system with realistic demo data:

-   5-10 sample incidents with different error types:

    1.  A Python `ImportError` caused by a package upgrade (LOW → easy fix).
    2.  A Python `ConnectionRefusedError` for PostgreSQL (HIGH → database config issue).
    3.  A JavaScript `TypeError: Cannot read properties of undefined` (MEDIUM).
    4.  A Python `MemoryError` in a data processing script (CRITICAL).
    5.  A Python `KeyError` in a Django view (MEDIUM).
    6.  A generic application crash log (HIGH).
-   For 2-3 of these, create completed investigations with full trace steps. This way the dashboard has data to show immediately.

-   Store some resolutions in the knowledge base so the memory lookup stage has data to find.

### 16.2 Demo Script (`scripts/demo.py`)

A script that:

1.  Posts a new error to the API.
2.  Prints the investigation ID.
3.  Polls the investigation endpoint every 2 seconds, printing each new trace step as it appears.
4.  Shows the final root cause and confidence.
5.  Shows the total cost.

This script doubles as a showcase: run it in a terminal during a demo or screen recording.

* * * * *

SECTION 17: DEPLOYMENT CONFIGURATION
------------------------------------

### 17.1 Production Docker Compose

A separate `docker-compose.prod.yml` or override that:

-   Sets appropriate resource limits.
-   Uses production logging (JSON format).
-   Sets `ENVIRONMENT=production`.
-   May include a reverse proxy (Caddy or nginx) for HTTPS.

### 17.2 Environment Separation

-   `.env.development` --- local development settings, verbose logging.
-   `.env.production` --- production settings, JSON logging, tighter rate limits, lower budget.

* * * * *

SECTION 18: EXECUTION INSTRUCTIONS FOR AI AGENT
-----------------------------------------------

### How to use this plan

1.  Read the entire plan first before writing any code.
2.  Build in phase order (Sections 2 → 3 → 4 → 5 → 6 → 7 → 8 → 9 → 10 → 11 → 12 → 13).
3.  After each section, verify it works:
    -   After Section 2 (Core): the app should boot and `/health` should respond.
    -   After Section 5 (Repositories): unit tests for CRUD operations should pass.
    -   After Section 6 (Integrations): mock-based unit tests for OpenRouter and GitHub clients should pass.
    -   After Section 8 (Services): the full investigation pipeline should work with mocked externals.
    -   After Section 9 (API): all endpoints should respond correctly.
    -   After Section 13 (Frontend): the dashboard should display data.
4.  Never invent patterns not described here. If something is unclear, implement the simplest version that matches the description.
5.  Every file must include proper type hints. No `Any` types unless explicitly stated.
6.  Every async function must be truly async. No synchronous I/O calls inside async functions. Use `asyncio.to_thread()` for any synchronous library calls (like ChromaDB).
7.  Every external call must go through a circuit breaker or retry wrapper.
8.  Every LLM call must go through the StructuredOutputParser --- never parse raw LLM text manually.
9.  Log generously. Use `structlog.get_logger()` in every module. Log at INFO level for normal operations, WARNING for degradation, ERROR for failures. Always include `correlation_id` where available.
10. Handle errors explicitly. Never use bare `except:`. Always catch specific exceptions. Always log what went wrong. Always provide context in error messages.