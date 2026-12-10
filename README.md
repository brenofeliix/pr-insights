# PR Insights

[![CI](https://github.com/brenofeliix/pr-insights/actions/workflows/ci.yml/badge.svg)](https://github.com/brenofeliix/pr-insights/actions/workflows/ci.yml)

A REST API that ingests pull requests from any public GitHub repository into PostgreSQL
and reports code review metrics: merge rate, time to first review, time to merge,
merges without review, and the most active authors.

**Stack:** Python 3.13 · FastAPI · SQLAlchemy 2 · PostgreSQL · httpx · pytest · Ruff · Docker · GitHub Actions

## Motivation

While teaching software engineering, I ran a lab where more than 40 developers worked in parallel teams on a shared codebase. Every change went through a fork + pull request workflow with automated checks in GitHub Actions, and I reviewed every pull request (130+ merged commits). I kept wanting numbers I did not have: how long pull requests waited for a first review, how long they took to merge, and how many were merged without anyone looking at them. PR Insights answers those questions for any public GitHub repository.

## Quick start

```bash
cp .env.example .env          # optionally add a GITHUB_TOKEN
docker compose up --build
```

The API runs at http://localhost:8000 and the interactive docs at http://localhost:8000/docs.

```bash
# Ingest the 50 most recent pull requests of a repository
curl -X POST "http://localhost:8000/repos/psf/requests/sync?limit=50"

# Review metrics
curl http://localhost:8000/repos/psf/requests/metrics
```

Example response:

```json
{
  "repository": "psf/requests",
  "total_pull_requests": 40,
  "open": 3,
  "merged": 17,
  "closed_without_merge": 20,
  "merge_rate": 0.459,
  "median_hours_to_merge": 0.7,
  "median_hours_to_first_review": 1.0,
  "unreviewed_merges": 0,
  "top_authors": [
    {
      "author": "dependabot[bot]",
      "pull_requests": 17,
      "merged": 15
    },
    {
      "author": "yashmahamulkar",
      "pull_requests": 3,
      "merged": 0
    },
    {
      "author": "Hamidkarimi-h",
      "pull_requests": 2,
      "merged": 0
    },
    {
      "author": "NullLabTests",
      "pull_requests": 2,
      "merged": 0
    },
    {
      "author": "yamac-kurtulus",
      "pull_requests": 2,
      "merged": 1
    }
  ]
}
```

Real output for the 40 most recent pull requests of psf/requests, synced on 2026-12-09.

## API

| Method | Path | Description |
| --- | --- | --- |
| GET | `/health` | Liveness check |
| POST | `/repos/{owner}/{name}/sync?limit=50` | Fetch the latest pull requests and their reviews from GitHub and upsert them |
| GET | `/repos` | Repositories already synced |
| GET | `/repos/{owner}/{name}/pulls?state=open\|closed\|merged&author=` | Stored pull requests, filterable |
| GET | `/repos/{owner}/{name}/metrics` | Review metrics |

## Design decisions

- **Ingest first, query later.** GitHub is called only on `sync`; every read endpoint is served
  from PostgreSQL. This keeps reads fast and avoids the 60 requests/hour unauthenticated limit.
- **Idempotent sync.** Pull requests are upserted on `(repository, number)`, so running a sync
  twice never duplicates data.
- **What counts as a review.** The first review is the earliest *submitted* review by someone other
  than the author. Self-comments and pending reviews are ignored.
- **SQL for counting, Python for medians.** Counts and per-author aggregates run in SQL; medians are
  computed in Python to stay portable between PostgreSQL and SQLite.
- **No network in tests.** The GitHub client takes an `httpx.Client`, so tests inject an
  `httpx.MockTransport` that serves JSON fixtures.

## Development

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
pytest --cov=app          # in-memory SQLite
ruff check . && ruff format --check .
```

To run the suite against PostgreSQL, set `TEST_DATABASE_URL`
(for example `postgresql+psycopg://user:pass@localhost:5432/test`).

## Continuous integration

`.github/workflows/ci.yml` runs on every push and pull request:

1. Ruff lint and format check, then pytest with coverage.
2. The same tests against a PostgreSQL 17 service container.
3. A Docker image build.

## Roadmap

- [ ] Database migrations with Alembic
- [ ] Background sync (the endpoint currently waits for GitHub)
- [ ] Metrics per week to show trends
- [ ] Respect GitHub rate-limit headers and retry

---

### Resumen en español

API REST en Python (FastAPI + PostgreSQL) que importa los pull requests de un repositorio de
GitHub y calcula métricas de code review: tasa de merge, tiempo hasta la primera revisión, tiempo
hasta el merge y merges sin revisión. Incluye tests con pytest, Docker Compose y CI con GitHub Actions.
