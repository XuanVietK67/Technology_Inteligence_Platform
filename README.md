# Technology Intelligence Platform

Monorepo with Python 3.13, FastAPI, Pydantic, synchronous SQLAlchemy 2,
Alembic, Prefect and httpx in `backend/`, and Next.js with TypeScript in `web/`.
Development infrastructure is PostgreSQL 18 and a Prefect server.

## Development

From the repository root, run `docker compose up -d`. This starts infrastructure;
run the API and web app on the host. The Postgres initialisation script creates
`techintel_test` only when the database volume is empty. Host ports default to
5432 and 4200; override `PG_PORT` or `PREFECT_PORT` if necessary, and update the
backend database URLs if the Postgres port changes.

Copy `backend/.env.example` to `backend/.env`, then from `backend/` run:

```sh
uv sync --locked
uv run alembic upgrade head
uv run uvicorn techintel.api.main:app --reload
```

`GET http://localhost:8000/health` checks Postgres and returns
`{"status":"ok"}` (200) or `{"status":"error"}` (503).
Prefect is available at http://localhost:4200. The migrations define the four tables
`documents`, `source_records`, `metric_snapshots` and `document_relations`, with key
normalization and upsert helpers in `techintel`.

To run the GitHub collector, add `GITHUB_TOKEN` to `backend/.env`, apply the
migrations above, then from `backend/` run:

```sh
export PREFECT_API_URL=http://localhost:4200/api
uv run python -m techintel.flows
```

Keep this process running to serve both deployments. Discovery runs every six
hours at 00:00, 06:00, 12:00 and 18:00 UTC; refresh runs at 03:00, 09:00, 15:00 and
21:00 UTC. Both can also be triggered manually in the Prefect UI. Discovery accepts
`days` (30) and `min_stars` (50); refresh accepts `stop_threshold` (10). Search pages
and GraphQL batches retry three times with exponential backoff. Repeated runs
upsert the same records and write metric snapshots only when values change.

Copy `web/.env.example` to `web/.env`, then from `web/` run `npm ci` and
`npm run dev`. Open http://localhost:3000. The server fetches the API on every
request using `API_URL` (default `http://localhost:8000`).
`GET /documents` supports search, source, topic and date filters with pagination, available on the web app's `/documents` page.

## Checks

From `backend/`:

```sh
uv run ruff check .
uv run ruff format --check .
uv run pyright
uv run pytest -q
uv run python -m techintel.openapi openapi.json
git diff --exit-code openapi.json
```

Tests require real PostgreSQL and `TEST_DATABASE_URL` from the environment or
`backend/.env`. The database name must end in `_test`; the session fixture
drops and recreates its `public` schema, applies migrations, and isolates each
test in a transaction. Use a dedicated test database.

From `web/`:

```sh
npm run lint
npm run typecheck
npm test
npm run gen:api
git diff --exit-code src/lib/api/schema.d.ts
```

Regenerate `backend/openapi.json` before generating web API types. Both generated
files are versioned, and CI checks their drift on every PR and push to `main`.
OpenAPI generation works without a `.env` file or a running database.
