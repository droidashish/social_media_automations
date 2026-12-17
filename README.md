# Content Intelligence

A modular personal research assistant that collects public content, ranks and analyses it, then emails a daily briefing. The service targets Python 3.12+, PostgreSQL with pgvector, and a small Ubuntu VPS.

## Current implementation

Milestones 1–4 are implemented: RSS/Hacker News/GitHub ingestion, OpenRouter analysis, quality ranking and clustering, daily brief generation, responsive HTML, and Resend delivery with duplicate-send safeguards. See [PROJECT_STATUS.md](PROJECT_STATUS.md) for verification and remaining work.

## Quick start

1. Copy `.env.example` to `.env` and set a strong `POSTGRES_PASSWORD` for deployment.
2. Start the app and database:

   ```sh
   docker compose up --build -d
   ```

   The app container applies Alembic migrations before starting FastAPI. Check `http://localhost:8000/health`; it returns `{"status":"ok"}`.

The health endpoint does not need third-party credentials. Startup logs list enabled integrations with missing credentials. Collection works without OpenRouter, X, LinkedIn, news, or email credentials.

## Run collection

```sh
docker compose exec app python -m scripts.run_pipeline
```

Feeds and GitHub queries are configured in `config/sources.yaml`. Failed feeds or searches are logged and do not block other sources. PostgreSQL deduplicates by source ID, canonical URL, and exact title/text fingerprint.

## Configure OpenRouter and analyze

Create an OpenRouter API key, then set these values in `.env`:

```env
LLM_PROVIDER=openrouter
OPENROUTER_API_KEY=your-openrouter-key
OPENROUTER_MODEL=provider/model-id
OPENROUTER_CLASSIFICATION_MODEL=provider/model-id
```

The classification model defaults to `OPENROUTER_MODEL` if left blank. Choose a model/provider route that supports JSON Schema structured outputs; support differs by model and provider. OpenRouter has limited free model requests subject to current account and model quotas; check its [pricing and rate limits](https://openrouter.ai/pricing/). The app does not hardcode model prices. Optional `LLM_INPUT_COST_PER_MILLION` and `LLM_OUTPUT_COST_PER_MILLION` settings let it estimate cost if the provider response does not report it.

Restart Compose so the container reads the new environment, then analyze content already collected:

```sh
docker compose up --build -d app
docker compose exec app python -m scripts.test_openrouter
docker compose exec app python -m scripts.analyze_content
```

The first command makes two small live API requests using synthetic text, validates both structured response types, and prints the actual models and usage. It does not read or write your database. The analysis command logs each classification batch and synthesis stage while running. It classifies up to `LLM_MAX_CANDIDATES` pending items, then summarizes up to `LLM_SUMMARY_LIMIT` top-ranked items. Defaults are 400 candidates, batch size 10, and 15 summaries; set `LLM_MAX_CANDIDATES=10` temporarily for a smaller analysis run. The model timeout defaults to 120 seconds. Analysis stores scores, editorial notes, story clusters, token use, and any available/configured cost in PostgreSQL.

## Generate and send the daily briefing

Set a Resend API key, a sender address on a verified sending domain, and the recipient in `.env`:

```env
RESEND_API_KEY=re_your_key
EMAIL_FROM="Ideas worth your attention <brief@your-verified-domain.example>"
EMAIL_TO=you@example.com
```

Rebuild the app to apply migration `0003` and load configuration, then send a test email to `EMAIL_TO`:

```sh
docker compose up --build -d app
docker compose exec app python -m scripts.send_test_email
```

After the test arrives, build and send today’s briefing immediately:

```sh
docker compose exec app python -m scripts.generate_brief
docker compose exec app python -m scripts.run_daily_brief
```

The brief selects up to 15 analyzed items discovered today and creates source-linked themes, ideas, and post angles. Resend delivery uses a stable per-date idempotency key; a database row lock prevents concurrent duplicate sends. `run_daily_brief` runs immediately; it does not wait for 7 PM.

## Automatic daily schedule

The app can collect at 6:00 AM, 9:00 AM, noon, 3:00 PM, 5:00 PM, and 5:30 PM, then starts analysis and email delivery at `BRIEFING_TIME` (default 7:00 PM) in `TIMEZONE` (default `Asia/Kolkata`). The evening job analyzes pending content first, so the message can arrive later than 7:00 PM if analysis or Resend takes time. If analysis fails, it does not send a made-up briefing.

To enable it, make sure `RESEND_API_KEY`, `EMAIL_TO`, `EMAIL_FROM`, and your LLM settings work. `EMAIL_FROM` must use a domain verified in Resend; the `onboarding@resend.dev` test sender is not a production sender for arbitrary recipients. After a successful test email, add these to `.env` (or copy the scheduler setting from `.env.example`):

```env
TIMEZONE=Asia/Kolkata
BRIEFING_TIME=19:00
ENABLE_SCHEDULER=true
```

Then restart the app so it loads the settings:

```sh
docker compose up --build -d app
docker compose logs -f app
```

The app must remain running for scheduled jobs to execute. Run a single app instance to avoid duplicate schedulers; the database and Resend idempotency safeguards also protect daily sends. A laptop only schedules while Docker and the laptop are on, so use an always-on VPS for unattended daily delivery. To send today’s actual analysis now, run `docker compose exec app python -m scripts.run_daily_brief`; it starts right away and uses the same daily duplicate-send protection.

## Configuration and integrations

See `.env.example`. RSS and the official Hacker News API need no credentials. Public GitHub REST access works without a token, with lower rate limits; a token is optional. X requires official API access and a suitable plan. OpenRouter is used for AI analysis; Resend requires an API key and a verified sender domain. LinkedIn collection must use approved official APIs or permitted public sources; the app does not automate account login or scrape personal accounts.

For a different compatible provider, set `LLM_PROVIDER=openai` and configure `OPENAI_API_KEY` and `OPENAI_MODEL`. News-provider credentials are only needed if a permitted news adapter is selected and enabled.

## Development and tests

Use Python 3.12+:

```sh
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
pytest
```

To run against a local PostgreSQL instance, set `DATABASE_URL` to its async URL and run `alembic upgrade head`. Docker Compose runs the app and database together.

## Deployment

On an Ubuntu VPS, install Docker Engine and Compose, configure `.env` with a strong database password and provider credentials, set `ENABLE_SCHEDULER=true`, then run `docker compose up --build -d`. Keep the database volume backed up and put a TLS reverse proxy in front of any public API endpoints. The scheduler runs in the app process; keep one app instance running.
