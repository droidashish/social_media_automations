# Content Intelligence

A modular personal research assistant that collects public content, ranks and analyses it, then emails a daily briefing. The service is designed for Python 3.12+, PostgreSQL with pgvector, and a small Ubuntu VPS.

## Current implementation

Milestone 1 is implemented: FastAPI foundation, optional integration configuration, structured logging, validated shared content schema, SQLAlchemy 2 models, Alembic setup, Docker Compose with PostgreSQL/pgvector, and foundation tests. Collection and delivery adapters are scheduled for later milestones.

See [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md) for the staged plan and [PROJECT_STATUS.md](PROJECT_STATUS.md) for current status.

## Quick start

1. Install Docker Compose and copy `.env.example` to `.env`.
2. Set a strong `POSTGRES_PASSWORD` in `.env` for deployment. Compose defaults to a local development password otherwise.
3. Start the application and database:

   ```sh
   docker compose up --build
   ```

   The app container applies Alembic migrations before starting FastAPI.
4. Check `http://localhost:8000/health`.

The health endpoint does not require third-party credentials. Startup logs list enabled integrations with missing credentials. The service can start without X, LinkedIn, OpenAI, news, or email credentials.

## Configuration

See `.env.example`. RSS and the official Hacker News API need no credentials. Public GitHub REST access also works without a token, with lower rate limits; a token is optional. X requires an official X API bearer token and a plan that permits the requested recent search. OpenAI is required for AI analysis, Resend requires an API key and verified sender for email delivery, and a news search key is needed only if a future news adapter is enabled. LinkedIn integrations must use approved official APIs or permitted public sources; no account login or scraping is supported.

Model names and provider settings are configurable. No model pricing is assumed. News provider pricing must be evaluated before enabling one.

## Development and tests

The target runtime is Python 3.12+. Create a virtual environment and install dependencies:

```sh
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pytest
```

To run against local PostgreSQL, set `DATABASE_URL` to a PostgreSQL async URL and run `alembic upgrade head`. The system Python on the initial development host was 3.9.6 and cannot execute the target stack; use Python 3.12 or Docker.

## Deployment

For an Ubuntu VPS, install Docker Engine and Compose, clone this repository, configure `.env` with a strong database password and required service credentials, then run `docker compose up --build -d`. Keep the Compose database volume backed up. Terminate TLS with a reverse proxy before exposing administrative API endpoints publicly. Scheduled jobs and the remaining API routes are added in later milestones.
