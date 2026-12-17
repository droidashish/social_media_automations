# Project status

## Completed

- Milestone 1 foundation: configuration validation, optional credential warnings, structured logging, FastAPI `/health`, shared Pydantic content schema, SQLAlchemy database models, initial Alembic migration, and Docker Compose PostgreSQL/pgvector service.
- Milestone 2 ingestion: RSS, Hacker News official Firebase API, and GitHub REST collectors; configurable feed/query registry; timeouts and transient retry handling; URL normalization, exact-text fingerprints, transaction-based persistence with conflict-safe deduplication; source and author persistence; collection run records; and a one-shot CLI.
- Milestone 3 intelligence: configurable OpenRouter/OpenAI-compatible structured-output client; batched classification constrained to configured taxonomy; weighted quality ranking with configurable source credibility and normalized engagement; source-grounded editorial summaries mapped by validated batch indexes; title-based story clustering; token and optional cost logging; and an analysis CLI.
- Added `scripts.test_openrouter` as a two-request live smoke test that uses synthetic content and does not touch PostgreSQL.
- Milestone 4 briefing and email: timezone-aware daily content selection, source-grounded synthesis for themes/ideas/post angles, responsive HTML rendering with escaped source content, Resend REST delivery with idempotency keys, locked delivery state, and test-email/run-brief CLIs.
- Daily scheduler: configurable collection cadence and daily analysis/brief/email job using `TIMEZONE` and `BRIEFING_TIME`; opt-in with `ENABLE_SCHEDULER=true`.
- Added implementation plan, setup documentation, and environment template.

## Remaining work

- Milestone 5: official X API adapter, compliant LinkedIn interface, optional news search.
- Milestone 5: official X API adapter, compliant LinkedIn interface, optional news search.
- Remaining operational work: admin API, metrics, backup script, production deployment hardening, and live end-to-end validation on the target VPS.

## Tests executed

- `.venv/bin/python -m pytest -q` — passed, 39 tests, including collector behavior, OpenRouter schemas, ranking, clustering, brief composition/rendering, Resend headers/error diagnostics, send-state idempotency, and empty optional environment values.
- `.venv/bin/python -m pytest -q` — passed, 41 tests, including scheduler timezone/cadence registration.
- `.venv/bin/alembic upgrade head --sql` — passed; generated PostgreSQL migration SQL through email delivery migration `0003`.
- `docker compose --env-file .env.example config --quiet` — passed.
- FastAPI `TestClient` `/health` smoke check — returned HTTP 200 with `{"status":"ok"}`.
- OpenRouter adapter tests use mocked responses; no paid or live LLM request was made.
- Live database migration and Resend delivery — not run in this environment; the Docker socket is unavailable and no Resend credentials were supplied.

## Known limitations

- Scheduler runs in the FastAPI app process and requires one always-on app instance; it is opt-in until `ENABLE_SCHEDULER=true` is set.
- The scheduled evening job starts analysis at the configured send time, so delivery can finish after that time.
- Live email delivery and PostgreSQL persistence of generated briefs were not end-to-end verified in this environment.
- Live OpenRouter analysis and PostgreSQL persistence of analysis results were not end-to-end verified in this environment.
- Live source collection and persistence were not end-to-end verified against a running PostgreSQL instance in this environment.
- Initial migration enables pgvector and creates the schema from current SQLAlchemy metadata. Future schema changes should use generated, immutable Alembic operations.
- Deployment guide is preliminary; backup automation and operational hardening remain for Milestone 6.

## Credentials still required

- OpenRouter API key and a model ID supporting JSON Schema structured outputs (or an OpenAI key with `LLM_PROVIDER=openai`).
- X API bearer token plus suitable API plan for X search.
- Resend API key and sender address on a verified sending domain for delivery.
- Optional GitHub token for higher public API limits.
- Optional news provider key if a provider is selected and enabled.
- Official LinkedIn API permissions if that source is to be activated.

## Next recommended implementation step

Milestone 5: add optional, permissioned X collection and LinkedIn/news provider interfaces. Before unattended operation, verify a real Resend sender domain and perform a live database-to-inbox run on the VPS.
