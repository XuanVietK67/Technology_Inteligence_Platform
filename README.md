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
Prefect is available at http://localhost:4200. The migrations define the five tables
`documents`, `source_records`, `metric_snapshots`, `document_relations` and
`checkpoints`, with key normalization and upsert helpers in `techintel`.

To run the GitHub, Hacker News, HF Daily Papers, HF Hub, arXiv and engineering
blog collectors, add `GITHUB_TOKEN` to `backend/.env`, apply the migrations above,
then from `backend/` run:

```sh
export PREFECT_API_URL=http://localhost:4200/api
export PREFECT_LOGGING_EXTRA_LOGGERS=techintel
uv run python -m techintel.flows
```

Keep this process running to serve all eight deployments. GitHub discovery runs
every six hours at 00:00, 06:00, 12:00 and 18:00 UTC; refresh runs at 03:00, 09:00,
15:00 and 21:00 UTC. The `hackernews-collect` deployment runs every 15 minutes and shares
`GITHUB_TOKEN` for resolving GitHub repository URLs. It discovers up to 500 top
stories and refreshes tracked stories' points and comments until 48 hours after
posting. The `hf-papers-collect` deployment runs every four hours at minute 30 UTC
(`30 */4 * * *`) and shares `GITHUB_TOKEN` for GitHub repository resolution. It
collects seven UTC days of upvotes and comments, enriches new papers through
arXiv ID lookup, and links code repositories with `has_code` relations.
The `arxiv-category-collect` deployment runs at 06:10 UTC Monday–Friday
(`10 6 * * 1-5`), after the midnight US Eastern feed update, and shares
`GITHUB_TOKEN` for code repository resolution. It reads RSS for cs.AI, cs.LG,
cs.CL, cs.CV, cs.SE and stat.ML, merges cross-lists, and fetches metadata by ID.
Each category's checkpoint advances only when all its accepted papers are stored.
RSS and metadata requests run sequentially with three seconds between requests.
The `arxiv-backfill` deployment has no schedule: run it manually in the Prefect UI
with `from_date`, `until_date` (inclusive metadata datestamp dates), and optional
`categories` (defaults to the six categories above). It checkpoints each OAI-PMH
page; rerunning an interrupted window resumes from the saved page token.
Rerunning a completed window scans all OAI pages again (about 4 MB per 1,300
records) to fill missing papers, skipping metadata lookups for papers already stored.
A Failed run reporting "missing papers" means the window needs to be rerun.
Backfills can take hours; avoid running around 06:10 UTC Monday–Friday because
`arxiv-category-collect` shares the same arXiv request limit.
The `hf-hub-collect` deployment runs daily at 02:00 UTC (`0 2 * * *`). For each
kind (models and datasets), it collects the union of the top 1,000 by likes and
the top 1,000 by downloads, plus up to five models and five datasets by likes for
each paper currently tracked on HF Daily Papers. HF requests are paced one second
apart to respect the shared limit of 500 requests per five minutes. The first run
looks up approximately 1,400 cited papers on arXiv and creates `cites` relations.
Items leaving the collected lists stop tracking; returning items resume. Trending
uses likes, with signals appearing from the second run except for items created
inside the selected window, whose baseline is zero.
The `blogs-collect` deployment runs hourly at minute 20 UTC (`20 * * * *`).
It reads the 52 curated RSS/Atom feeds in `techintel/blogs.py` sequentially,
using conditional GET with ETag and Last-Modified validators. It stores article
titles, summaries of at most 500 characters, and author metadata; full text is
never stored. Links in feed summaries/content create `mentions` relations to
GitHub repositories and arXiv papers; mentioned repositories enter tracking.
Existing blog articles are skipped. A feed error logs a warning and collection
continues; all feeds failing makes the run fail. A GitHub error skips the article
and keeps the feed checkpoint for the next run. Missing paper metadata is skipped
without a later retry for that article. The first run imports approximately
4,500 articles and adds about 400 GitHub repositories to tracking.
`PREFECT_LOGGING_EXTRA_LOGGERS=techintel` sends collector warnings to flow run logs;
the production worker sets it automatically.
All deployments can also be triggered manually in the Prefect UI.
GitHub discovery accepts `days` (30) and `min_stars` (50); GitHub refresh accepts
`stop_threshold` (10). Search pages and GraphQL batches retry three times with
exponential backoff. Repeated runs upsert the same records and write metric snapshots
only when values change.

Copy `web/.env.example` to `web/.env`, then from `web/` run `npm ci` and
`npm run dev`. Open http://localhost:3000. The server fetches the API on every
request using `API_URL` (default `http://localhost:8000`).
`GET /documents` supports search, source, topic and date filters with pagination, available on the web app's `/documents` page.
`GET /documents/{id}` returns the document, its source records with latest metrics,
and relations in both directions. The web page `/documents/<id>` opens from the
"Details" link on `/documents` and `/trending`.
`GET /trending?window=24h|7d` ranks documents by growth over the selected window
(default `24h`), with source and topic filters and pagination; the web page is
`/trending`. Source filters select matching documents while retaining all their
signals and their full score. The `trending_scores` materialized view refreshes
at the end of each of the eight collection flows, after their clients close.
New collection data appears in trending after the next successful refresh.

## Deploy (Coolify)

Create a resource from the public repository
`https://github.com/XuanVietK67/Technology_Inteligence_Platform.git`, branch `main`,
with the **Docker Compose** build pack and compose path `/docker-compose.prod.yml`.
Set `GITHUB_TOKEN` in Coolify. Coolify generates `SERVICE_PASSWORD_POSTGRES`,
`SERVICE_PASSWORD_PREFECT`, and the `SERVICE_URL_API_8000`,
`SERVICE_URL_WEB_3000`, `SERVICE_URL_PREFECT_4200` domain variables (including
`SERVICE_URL_PREFECT`). Keep the generated passwords in Coolify; never commit
secrets. Route web, API and Prefect to ports 3000, 8000 and 4200 respectively;
the compose file publishes no host ports. This server's wildcard domain is
`http://100.104.122.100.sslip.io`, reachable through Tailscale.

Deploy the resource, then sign in to the Prefect UI with username `admin` and
the value of `SERVICE_PASSWORD_PREFECT`. The worker registers `github-discovery`,
`github-refresh`, `hackernews-collect`, `hf-papers-collect`,
`hf-hub-collect`, `arxiv-category-collect`, `arxiv-backfill` and `blogs-collect`.
It serves the UTC schedules described above; `arxiv-backfill` runs manually without a schedule.
Run history is available in the Prefect UI. API startup
applies `alembic upgrade head`; the worker waits for both the API and Prefect to be
healthy.

Postgres persists in `postgres-data`; Prefect's SQLite data persists in
`prefect-data`. The backup service immediately creates a PostgreSQL custom-format
dump, repeats daily, and deletes dumps older than seven days. Dumps live in the
`postgres-backups` volume as `/backups/techintel-<UTC timestamp>.dump`. To restore,
use the resource UUID to list its containers. Coolify names them
`<service>-<uuid>-<timestamp>`; copy the actual names into the commands below,
stop writers, and select a dump from the backup container:

```sh
docker ps --filter "label=com.docker.compose.project=<uuid>"
docker stop "api-<uuid>-<timestamp>" "worker-<uuid>-<timestamp>" "web-<uuid>-<timestamp>"
docker exec "postgres-backup-<uuid>-<timestamp>" sh -c 'pg_restore --clean --if-exists --no-owner --exit-on-error -d "$PGDATABASE" "/backups/techintel-<UTC timestamp>.dump"'
```

After the restore, restart the resource in the **Coolify UI → Restart**.
Never run `docker compose up -d` with the repository compose file against the
Coolify project. Its project name is the resource UUID, and its containers use
Coolify's generated compose with environment values and Traefik labels. Using
the repository file could recreate them with empty passwords and no routing.

Auto-deploy uses polling because this server is Tailscale-only behind NAT;
GitHub cannot reach a webhook. Create `$HOME/techintel-secrets/coolify.env`
outside the repository (directory mode 700, file mode 600) with `COOLIFY_TOKEN`
(a Coolify API token) and `COOLIFY_APP_UUID` (the resource UUID):

```sh
COOLIFY_TOKEN='<id>|<secret>'
COOLIFY_APP_UUID='<uuid>'
```

The single quotes are required: the script sources this file, and an unquoted
`|` in a token is interpreted as a shell pipe. Optionally set
`COOLIFY_URL`; it defaults to `http://127.0.0.1:8000`, Coolify's host API port.
Install the script on the host:

```sh
install -D -m 0755 deploy/coolify-autodeploy.sh "$HOME/.local/bin/techintel-autodeploy"
mkdir -p "$HOME/.local/state"
```

Add this line with `crontab -e` for the user who owns that secrets file. Cron
runs in UTC on this server; polling checks `main` every five minutes and requests
a deploy via POST `/api/v1/deploy` when its SHA differs from
`$HOME/.local/state/techintel-autodeploy.sha`:

```cron
*/5 * * * * $HOME/.local/bin/techintel-autodeploy >> $HOME/.local/state/techintel-autodeploy.log 2>&1
```

For a local smoke run, export `GITHUB_TOKEN` from `backend/.env` and set the
`SERVICE_*` variables by hand: `SERVICE_PASSWORD_POSTGRES`,
`SERVICE_PASSWORD_PREFECT`, `SERVICE_URL_PREFECT=http://localhost:4200`,
`SERVICE_URL_PREFECT_4200=http://localhost:4200`,
`SERVICE_URL_API_8000=http://localhost:8000`, and
`SERVICE_URL_WEB_3000=http://localhost:3000`. Use
`docker compose -p techintel-smoke -f docker-compose.prod.yml build`, then
`docker compose -p techintel-smoke -f docker-compose.prod.yml up -d --wait`.
With no host ports published, check services using
`docker compose -p techintel-smoke -f docker-compose.prod.yml exec`;
the local Prefect URL is only a placeholder. Finish with
`docker compose -p techintel-smoke -f docker-compose.prod.yml down -v` to remove
the smoke containers and volumes.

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
