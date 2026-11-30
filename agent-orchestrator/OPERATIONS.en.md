# Operations, Hosted Demo Deployment & Security Guide (`OPERATIONS.en.md`)

> English translation and operational reference for [`OPERATIONS.md`](OPERATIONS.md).

## 1. Hosted Public Demo Deployment (For Judges & Online Previews)

The embedded workbench supports a locked-down **`public_demo`** mode designed specifically for hosting the zero-key 5-stage showcase (`kiroween-demo.example.toml`) on cloud platforms with zero setup friction:

- **Hardened Safety Invariants in `public_demo` Mode**:
  - **Offline-Only Enforcement**: Server startup refuses `public_demo` if any registered config contains non-`fake` adapters (no cloud API keys, no live coding CLIs, no Docker host sockets).
  - **Host-Mutation Lockdown**: `POST /api/projects/register`, `POST /api/projects/<id>/remove`, `POST /api/projects/<id>/arena`, and `POST /api/projects/<id>/arena/apply` return `403`. `GET /api/models/catalog` returns an empty safe stub without probing host binaries.
  - **Same-Origin & Cookie Security**: `Host` header validation, `Origin` checks, `HttpOnly; SameSite=Strict` (plus `Secure` over HTTPS) session cookies, `X-Workbench-CSRF` verification, and strict CSP (`default-src 'self'; frame-ancestors 'none'`) remain active.
  - **Cloud Health Checks**: `GET /api/health` accepts loopback/private-network probe `Host` headers while continuing to reject untrusted external hosts (`403`).
  - **English + Kiroween Default**: Serving with `--lang en` and `PIPELINE_PUBLIC_DEMO=1` renders the UI in English and the `🎃 Kiroween` theme immediately on first load.

### Option A: One-Click Deploy on Render (`render.yaml`)

1. Open `https://dashboard.render.com/blueprint/new` and connect this GitHub repository.
2. Render automatically detects [`render.yaml`](../render.yaml), builds [`Dockerfile`](../Dockerfile), sets `PIPELINE_PUBLIC_DEMO=1` and `PIPELINE_LANG=en`, binds `$PORT` and `$RENDER_EXTERNAL_URL`, and monitors `/api/health`.
3. Once live, open `https://<your-service>.onrender.com` — judges land directly in the English Kiroween workbench and can run the full 5-stage loop with one click.

### Option B: Docker / Hugging Face Spaces / Fly.io / Cloud Run / Railway

Build and test the container locally:

```bash
docker build -t ai-pipeline:local .
# Local token-authenticated mode (loopback port publish only):
docker run --rm -p 127.0.0.1:8766:8766 ai-pipeline:local
```

Run in hosted `public_demo` mode on any Docker cloud host:

```bash
docker run --rm -p 8766:8766 \
  -e PIPELINE_PUBLIC_DEMO=1 \
  -e PIPELINE_LANG=en \
  -e PIPELINE_DASHBOARD_ORIGIN=https://your-demo-host.example \
  ai-pipeline:local
```

Supported environment variables:

| Variable | Purpose |
| --- | --- |
| `PIPELINE_PUBLIC_DEMO=1` | Enables sandboxed public demo mode (offline `fake` configs only). |
| `PIPELINE_LANG=en` | Defaults CLI, server errors, and browser workbench to English. |
| `PIPELINE_DASHBOARD_ORIGIN` | Explicit public `https://...` origin (auto-detected from `RENDER_EXTERNAL_URL`, `SPACE_HOST`, `RAILWAY_PUBLIC_DOMAIN`, or `FLY_APP_NAME` when `PIPELINE_PUBLIC_DEMO=1`). |
| `PIPELINE_DASHBOARD_PORT` / `PORT` | Overrides listen port (`PORT` is honored automatically in `public_demo` mode). |
| `PIPELINE_DASHBOARD_TOKEN` | Optional fixed bootstrap token (>= 12 chars) if you prefer token-gated judge access across container restarts instead of auto-session. |

---

## 2. Local Workbench Supervisor (`workbench_service`)

For persistent single-user local operation:

```bash
cd agent-orchestrator
python -m orchestrator.workbench_service run \
  --config workbench.example.toml \
  --database ../service-data/workbench.sqlite3 \
  --directory ../service-data/monitor \
  --port 8766
```

- Holds a lease lock, restarts crashed web subprocesses up to 3 times (`0..5` configurable), and writes the current tokenized URL only to the private monitor directory.
- Never auto-resumes live model tasks after restart; active managed runs block automatic restart for human review.
- Create a `stop` file inside the monitor directory to cleanly stop the web server without killing independently running pipeline tasks.

---

## 3. Hardened Docker Sandbox Adapters (`cli_grok` & `cli_doubao`)

Both container adapters verify Linux binary SHA-256 digests before launch, drop Linux capabilities (`--cap-drop=ALL`, `--security-opt=no-new-privileges`), mount read-only roots, restrict edits to declared allowlisted files (`autonomy.allowed_files` / `context_files`), and perform atomic host write-back only after verifying the host workspace baseline remained unchanged. See [`OPERATIONS.md`](OPERATIONS.md) for full TOML examples.

---

## 4. State Backup, Restore & Controlled Deployment

Stop active writers to a state root before running maintenance:

```bash
python -X utf8 -m orchestrator.cli --lang en state-check --state-dir /path/to/state
python -X utf8 -m orchestrator.cli --lang en state-backup --state-dir /path/to/state --output /path/to/backup
python -X utf8 -m orchestrator.cli --lang en state-restore --backup /path/to/backup --output /path/to/restored-state
```

Controlled deployments default to `--dry-run`; `--apply` requires verified `done` prerequisite stages, matching `--approve-hash`, and matching `--approve-commit`:

```bash
python -X utf8 -m orchestrator.cli --lang en deploy config.toml \
  --run-id <run_id> --require-stage acceptance --dry-run -- <fixed-deploy-argv>
```
