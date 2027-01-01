# Deployment

## Public demo

[Open the demo](https://lakshman-77.github.io/RepoGraph-AI/) in a modern browser with WebAssembly enabled. GitHub Pages serves static assets. Questions run in a web worker using Pyodide. No application server, GitHub credentials or model keys are shipped to the browser.

The [import worker](../deploy/import/index.mjs) handles public repository downloads from GitHub codeload. The browser reads the archive in memory and uses its commit ID for citations. Reloading a repository checks its current default branch. The preloaded sample stays pinned. The hosted analyzer limits archives to 16 MiB compressed, 10,000 entries, 500 Python files and 5 MiB of Python source. Individual Python files are limited to 512 KiB. Browser graphs support up to 3,000 symbols and 10,000 call sites.

The backend is deployed separately as a Cloudflare Worker. To self-host, deploy the ES module in `deploy/import/index.mjs`, set its allowed origin to your Pages origin and update the backend URL in `web/src/pages.ts`. The worker requires no secrets. It only serves downloads and health information. Do not expose the local Docker API to the internet.

The [Pages workflow](../.github/workflows/pages.yml) builds the UI with the project URL prefix, downloads the revision in `repograph/sample.json`, runs static analysis, packages the source with its license and tests the browser engine before deployment. To redeploy, run **Live demo** in GitHub Actions. Forks must enable GitHub Pages with GitHub Actions and adjust the base path if the repository name changes.

## Local deployment

Use a current Docker installation with the Compose plugin, a POSIX shell and OpenSSL. The build targets Linux CPU wheels for ARM64 and x86-64. Allow several GB of disk space for image layers and models. The Compose app has a 4 GB memory limit. Use a trusted, single-user host.

## Choose a local chat model

After starting a model, select **Allow experimental AI drafts** in the Source assistant to enable generation for browser questions.

The chat profile runs one llama.cpp service. The helper selects a verified GGUF file and mounts its directory read-only. Use one of the following commands from the project root.

| Command | Weights | Download size |
| --- | --- | ---: |
| `sh scripts/start.sh --chat` | Qwen2.5 3B Instruct Q4_K_M | 1.93 GB |
| `sh scripts/start.sh --coder` | Qwen2.5 Coder 7B Instruct Q4_K_M | 4.68 GB |

Allow additional memory for the context, embeddings and database. The downloader temporarily needs about twice the model file size while assembling chunks. Completed models are stored in separate ignored directories. To prepare only the coding model, use `python3 scripts/download-model.py --coder`. For direct Compose commands set `REPOGRAPH_MODEL_DIR=coder` with the chat profile to keep selecting that model. Running the helper with `--chat` switches back to the small model. A model change recreates the inference container and can interrupt an active response.

## Start and verify

Run `sh scripts/start.sh` for graph and excerpt mode or `sh scripts/start.sh --chat` to download and verify the local model. The script requires Python 3.9+ and chat also requires curl. For a separate import and restore check run `python3 scripts/smoke.py --repository https://github.com/pallets/markupsafe`.

To run the individual steps manually from the checkout root, use

```sh
sh scripts/configure.sh
docker compose config --quiet
docker compose up --build --detach --wait
docker compose ps
python3 scripts/smoke.py --demo
```

The script creates a private .env only if it does not exist. Keep it with the deployment. The database initializes its roles the first time an empty volume is mounted. Editing .env later does not change existing database passwords. Do not share rendered Compose configuration because it contains credentials.

| Setting | Purpose |
| --- | --- |
| REPOGRAPH_PORT | Host port, default 8780 on 127.0.0.1 |
| POSTGRES_PASSWORD | Generated database administrator credential used by the database container |
| APP_PASSWORD | Generated login for the repograph role. The container passes it to libpq via PGPASSWORD |
| REPOGRAPH_DATABASE_URL | Database connection string inside the app. Compose targets db. Native runs default to local PGlite on port 55439 |
| HF_HOME | Container cache at /cache/huggingface backed by the models volume |

The app runs as UID 10001 with a read-only root, temporary storage and a writable model cache. PostgreSQL is not published to the host. It stores snippets and embeddings in the database volume. The sample and model need network access on first use.

## Operations

- GET /healthz reports the app version and process liveness. It does not load models.
- GET /readyz checks the frontend build and runs a vector query. Search requests can wait up to 30 seconds for the single search slot. A longer wait can still return HTTP 503. Retry when idle.
- `python3 scripts/smoke.py` checks readiness and entry assets. Add `--demo` for the pinned call graph and semantic search. Change ports with `--base http://127.0.0.1:8781`.
- `docker compose logs --tail=80 app` and `docker compose logs --tail=80 db` show startup failures. Redact credentials and source before sharing logs.
- `docker compose --profile chat down` stops the stack including any active local chat service and retains the volumes. Removing the volumes permanently deletes the stored database and models. Back up anything you need first.

## Troubleshooting

If port 8780 is busy, change REPOGRAPH_PORT in .env and recreate the app. For a connection failure confirm Docker Desktop or the Docker daemon is running. Check that the original .env matches the database volume. On a fresh deployment, the database must finish initializing before the app can connect.

For a first-run download failure, check access to GitHub, Hugging Face and their file hosts. A 413 or 422 on a large repository can be an ingestion limit. Try the pinned demo to separate model setup from repository-specific problems. See [the API guide](usage.md) for those limits.

## Hosting boundary

The included configuration is for local development and private demonstrations. Do not expose it on a public interface as-is. See [security and privacy](../SECURITY.md) for gaps including authentication, request limits, isolation and retention.

## Optional remote generation

The default provider is local. To opt in to an operator-controlled Chat Completions service, supply these environment variables to Compose. The service must support bearer authentication and the JSON schema request used in [chat.py](../repograph/chat.py). Compatibility varies. The local tests use a mocked endpoint.

| Environment variable | Value |
| --- | --- |
| REPOGRAPH_PROVIDER | compatible |
| REPOGRAPH_REMOTE_URL | Full HTTPS chat completions URL without query parameters or embedded credentials |
| REPOGRAPH_REMOTE_MODEL | Model identifier accepted by that endpoint |
| REPOGRAPH_REMOTE_KEY | Secret bearer token supplied at runtime |

After the normal first-time setup, run `docker compose up -d --no-deps --force-recreate app` with those variables exported. A generated reply is labeled **remote AI**. The provider receives the current and previous questions, selected code or documentation excerpts, identifiers and syntax observations. A revision can send a second request. Only enable this for data you are authorized to share. Check costs and retention first. Never commit secrets or share expanded Compose configuration. Credentials in the container environment are visible to Docker administrators.

To return to local mode, unset the four variables, remove any matching entries from the Compose environment file and run `sh scripts/start.sh --chat`. Remote errors use the normal evidence fallback. RepoGraph never chooses an external provider on its own.
