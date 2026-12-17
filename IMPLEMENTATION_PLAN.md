# Implementation plan

## Current state

The workspace was empty and had no Git repository. The application targets Python 3.12. RSS, Hacker News, and GitHub ingestion are implemented. LLM analysis uses a configurable OpenRouter-compatible API; API keys are configured by the operator in `.env`.

## Milestones

1. **Foundation (current):** initialize the repository; add configuration, structured logging, shared validated content schema, SQLAlchemy models/session, Alembic migration setup, FastAPI health route, PostgreSQL/pgvector Compose service, and foundation tests.
2. **Ingestion:** implement RSS, official Hacker News Firebase API, and GitHub REST adapters; URL/text deduplication and persistence; collector tests.
3. **Intelligence (implemented):** add configurable OpenRouter/OpenAI-compatible structured classification, ranking, summaries, clustering, and token/cost accounting; test with mocked provider responses.
4. **Brief and email:** generate validated editorial briefs and responsive HTML, then add Resend delivery and duplicate-send protection.
5. **Additional sources:** add optional X API and a LinkedIn provider interface that never automates login or scraping; add permitted news provider adapter.
6. **Operations:** implement idempotent scheduled collection/brief delivery, API administration, observability, backup instructions, and VPS deployment documentation.

Each milestone should leave the application runnable, update `README.md` and `PROJECT_STATUS.md`, and include tests for the components introduced. External credentials remain optional at startup; provider-specific operations report unavailable configuration clearly.

## Credential and access requirements

- **No paid credentials:** RSS, Hacker News official Firebase API, and public GitHub API work without tokens, subject to provider limits.
- **Optional GitHub token:** raises REST API limits.
- **OpenRouter API key and model ID:** classification/summarization; free model quotas are limited and structured output support depends on the chosen model/provider. OpenAI is also supported via `LLM_PROVIDER=openai`.
- **X bearer token:** official X API access and plan-dependent search permissions.
- **Resend API key and verified sender:** real email delivery. Recipient and sender are environment settings.
- **News API key:** only needed if a selected paid/current-affairs provider is enabled; provider and pricing must be evaluated before enabling.
- **LinkedIn:** requires an officially approved API application/permissions; otherwise the adapter remains unavailable and the pipeline continues.

## First vertical slice

Milestone 1 establishes the package and database contract without requiring any external API credentials. Docker Compose uses Python 3.12 and PostgreSQL with pgvector. Local verification uses static compilation and pytest when an appropriate Python environment is available; this machine's system Python 3.9 cannot run the target Python 3.12 application directly.
