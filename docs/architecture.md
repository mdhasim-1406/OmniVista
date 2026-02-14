# Synapse Architecture

Synapse is a layered async system:

- API (`src/api`) receives incidents and serves investigation/trace/metrics endpoints.
- Services (`src/services`) hold orchestration logic (ingestion, triage, investigation, knowledge, notification).
- Repositories (`src/repositories`) encapsulate async SQLAlchemy database access.
- Integrations (`src/integrations`) isolate OpenRouter and GitHub external calls.
- LLM layer (`src/llm`) enforces structured outputs, retries, and fallback behavior.
- Core (`src/core`) provides settings, logging, middleware, Redis/event bus, and dependencies.

## Infrastructure

- PostgreSQL: Supabase hosted (or any PostgreSQL 15+)
- Redis: Local native install
- ChromaDB: Embedded Python client with local persistence

## Pipeline

1. Classification
2. Memory Lookup
3. Context Gathering
4. Hypothesis Generation
5. Hypothesis Verification
6. Root Cause Synthesis
7. Learning
