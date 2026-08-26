# Configuration and Environment Policy

## Configuration model

`app/config.py` loads typed settings with `pydantic-settings`.

1. Environment variables are the source of truth in every environment.
2. A local `.env` file is only a developer convenience; it is ignored by Git.
3. `.env.example` documents every required setting using safe placeholder values.
4. The application calls `get_settings().require_runtime_secrets()` at startup before it accepts public requests.

The configuration model rejects `APP_DEBUG=true` in production and requires `NEO4J_URI` there. It also constrains ports, top-k, request length, vector dimensions, and dependency timeouts.

## Environment separation

| Environment | Intended use | Configuration source | Database | Deployment rule |
|---|---|---|---|---|
| `local` | Development and tests | Untracked `.env` copied from `.env.example` | Docker Compose Neo4j or isolated dev Aura instance | May use mock/provider development credentials; never shared production data. |
| `staging` | Deployment and integration verification | CI/CD or hosting secret store | Isolated staging database/index | Same container image as production; run smoke tests and fixed evaluation sample. |
| `production` | Public Chainlit demo | Hosting secret store only | Production AuraDB through `neo4j+s://` | `APP_DEBUG=false`, read-only serving credential, monitored deployment. |

Set `APP_ENV` explicitly in every deployment. Never infer the environment from a URI, hostname, or branch name.

## Required runtime variables

| Variable | Secret | Notes |
|---|---|---|
| `APP_ENV` | No | One of `local`, `staging`, `production`. |
| `NEO4J_URI` | No | Use encrypted `neo4j+s://` for AuraDB. |
| `NEO4J_USERNAME` | Usually no | Use a read-only user for the public query service. |
| `NEO4J_PASSWORD` | Yes | Store only in local `.env` or a platform secret manager. |
| `LLM_API_KEY` | Yes | Server-side only. |
| `LLM_MODEL` | No | Version/pin the chosen deployment model. |
| `EMBEDDING_API_KEY` | Yes, if distinct | Leave empty only when the LLM provider key is intentionally reused by code. |
| `EMBEDDING_MODEL` | No | Must match the graph's vector-index dimension. |
| `EMBEDDING_DIMENSIONS` | No | Must match the selected embedding model and Neo4j vector index. |

## Secret-handling rules

- Never commit `.env`, provider credentials, Neo4j passwords, datasets containing credentials, or copied hosting settings.
- Use separate credentials and databases for local, staging, and production.
- Do not print `Settings`, `SecretStr` values, request headers, or connection strings containing passwords in logs.
- Rotate a secret after accidental exposure; removing it from Git history alone is insufficient.
- CI runs a secret scan before a release. Deployments receive secrets from the target platform, not the repository.

## Local setup

```powershell
Copy-Item .env.example .env
```

Replace placeholder values in `.env`. The file remains untracked. Before starting the public application, validate settings and Neo4j connectivity; do not rely on a successful import as a health check.
