# AI Agent Demo - Cloudflare Worker

Minimal FastAPI proof-of-deployment for Cloudflare Python Workers. This worker is intentionally isolated from the main Themis agent so the runtime can be validated before migrating any business logic.

## Endpoints

- `GET /` returns the service name and online status.
- `GET /health` returns `{ "status": "ok" }`.

## Local run

Requires `uv` 0.12.3 or newer. If the system uv binary is older, run through a temporary newer uv:

```bash
uv run pywrangler dev
```

The local Worker is served at `http://localhost:8787`.

## Deploy

Authenticate with Wrangler, then deploy from this directory:

```bash
npx wrangler login
uv run pywrangler deploy
```

The first deployment intentionally contains only the health-checked FastAPI surface. Agent orchestration, model calls, Neo4j access and secrets should be added only after this baseline is live.

## Configuration note

`wrangler.jsonc` uses `python_workers` and a compatibility date supported by the current Wrangler runtime. Update the date when a newer runtime is available.