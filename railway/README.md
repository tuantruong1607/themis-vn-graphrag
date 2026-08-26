# Railway deployment

Railway deploys each entry in `docker-compose.yml` as a separate service. Create two services from this GitHub repository:

## Backend service

- Root directory: `/`
- Dockerfile path: `Dockerfile.backend`
- Healthcheck: `/api/health`
- Config template: `railway.backend.json`

Add these variables in Railway: `APP_ENV=production`, `LLM_API_KEY`, `LLM_MODEL`, `EMBEDDING_API_KEY`, `EMBEDDING_MODEL`, `NEO4J_URI`, `NEO4J_USERNAME`, `NEO4J_PASSWORD`, `NEO4J_DATABASE`, `CORPUS_RECORD_END_EXCLUSIVE=206`.

Generate a public domain for the backend service and verify `/api/health`.

## Frontend service

- Root directory: `/`
- Dockerfile path: `Dockerfile.frontend`
- Config template: `railway.frontend.json`
- Variable: `INTERNAL_API_URL=https://${{Backend.RAILWAY_PUBLIC_DOMAIN}}`

Generate a public domain for the frontend. Railway injects `PORT`; both Dockerfiles use it at runtime. Railway healthchecks wait for HTTP 200 before activating a deployment. See the official [Dockerfile](https://docs.railway.com/builds/dockerfiles), [monorepo](https://docs.railway.com/deployments/monorepo) and [healthcheck](https://docs.railway.com/deployments/healthchecks) documentation.

## Important data note

The repository includes the small evidence registry needed by the API. Runtime sessions/cache remain local and ephemeral unless you attach a Railway Volume or migrate them to a managed database.