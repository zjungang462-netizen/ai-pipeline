# AI Pipeline — Evidence-First Multi-Agent Workbench

> **Kiroween 2026 Submission (`Frankenstein` Category)** · **Live Hosted English Workbench: [`https://ai-pipeline-workbench.onrender.com`](https://ai-pipeline-workbench.onrender.com)** (zero login / zero API keys) · [Judge Quickstart (`START-HERE.md`)](START-HERE.md) · [Demo Video English Translation](docs/demo-video-translation.en.md) · [中文文档 (Chinese)](README.zh-CN.md)

**AI Pipeline** (`agent-orchestrator`, **v0.5.10**) stitches heterogeneous cloud LLM APIs, local authenticated coding CLIs, hardened Docker sandboxes, deterministic OS test processes, non-executing AST/JSON reviews, and hash-locked human approval gates into one verifiable multi-agent engineering workbench—with **zero third-party Python runtime dependencies (`0` `pip install` packages)**.

---

## Core Highlights

- **10-Runtime Frankenstein Adapter Layer**: Orchestrates `openai_compat` HTTP/SSE APIs, local coding CLIs (`cli_claude`, `cli_codex`, `cli_qwen`, `cli_qoder`, `cli_agy`, `cli_dsh`), hardened non-root Docker sandboxes (`cli_grok`, `cli_doubao`), and deterministic offline `fake` adapters for zero-key verification.
- **Evidence Over Model Self-Report**: An agent exiting with code `0` never marks a stage complete. `code` stages require non-empty Git net diffs within allowlisted files; `test` stages invoke fixed OS `argv` commands directly without LLM involvement and feed failure evidence back to `coding` within bounded repair rounds and stall circuit-breakers.
- **SHA-256 Sealed Artifacts & Human Approval Gates**: Every attempt archives input fingerprints, `manifest.json`, red/green Git diffs, and structured `review_verdict.json`. Human `approve`, checkpoint `resume`, and controlled `deploy` strictly verify artifact hashes and Git commit SHAs.
- **Real-Time Collaborative Workbench (`🎃 Kiroween` Theme + English/Chinese Toggle)**: Embedded zero-dependency HTTP/SSE UI featuring live task rooms, red/green diff viewers, read-only multi-agent roundtables, isolated Git worktree Best-of-N dual-model Arena, and empirical route recommendations.
- **Spec-Driven Engineering with Kiro (`/.kiro`)**: Full requirements/design/task specs in [`.kiro/specs/`](.kiro/specs/), always-on constraints in [`.kiro/steering/architecture-standards.md`](.kiro/steering/architecture-standards.md), and automated `PostFileSave` verification hooks in [`.kiro/hooks/verify-orchestrator-tests.json`](.kiro/hooks/verify-orchestrator-tests.json).

---

## Try It in 60 Seconds (Zero API Keys, Zero `pip install`)

**Prerequisites:** Python `3.11+` and `git` on `PATH`.

### 1. One-Command Automated Verification (~5 seconds)

From the repository root, run:

```bash
python -X utf8 agent-orchestrator/scripts/verify_judge_demo.py
```

Expected output:

```text
Judge demo passed: test 1 -> 0, two coding attempts, review passed, approval completed.
```

This executes [`kiroween-demo.example.toml`](agent-orchestrator/kiroween-demo.example.toml) in an isolated temporary directory:
1. **Intentional Failure & Real OS Test Gate**: Coding attempt `#1` writes an unnormalized `return value`; real Python assertions exit with code `1` (`AssertionError`), and the engine persists a `test_feedback` event.
2. **Bounded Repair Loop**: Coding attempt `#2` reads the persisted failure and writes `'-'.join(value.lower().split())`; the exact same Python assertion command re-runs and exits with code `0`.
3. **Non-Executing AST Review**: The `acceptance` stage parses `coding_output.py` via Python's `ast` module without executing untrusted code, writes `review_verdict.json` (`"verdict": "pass"`), seals SHA-256 manifests, and pauses at the human approval gate (**CLI exit code `11`**).
4. **Hash-Verified Approval & Idempotent Resume**: `approve --stage acceptance` verifies hashes to finish all 5 stages (**exit code `0`**), and `resume` confirms completed stages are never re-run.

### 2. Interactive Browser Workbench (English UI + `🎃 Kiroween` Theme)

Launch the local workbench directly in English:

```bash
cd agent-orchestrator
python -X utf8 -m orchestrator.cli --lang en dashboard --config kiroween-demo.example.toml --port 8766 --open
```

> If port `8766` is occupied, choose any free port (for example `--port 8776`) and open the printed `http://127.0.0.1:<port>/?lang=en#token=...` URL.

Inside the workbench:
1. Click **`◐ Light`** twice in the top bar for the **`🎃 Kiroween`** theme (hosted public demos start in English + Kiroween theme automatically).
2. Click **`⚡ Load the five-stage demo template`** -> **`Create & start`**.
3. Inspect **Test verification (`#1` failed -> `#2` passed)**, click **`View code diff ↗`** on **Implementation**, open `review_verdict.json` in **Artifact archive**, and click **`Review & approve this artifact`** on **Human acceptance**.

### 3. Hosted Cloud Demo & Docker Deployment

Build and run locally with Docker:

```bash
docker build -t ai-pipeline:local .
docker run --rm -p 127.0.0.1:8766:8766 ai-pipeline:local
```

For a **publicly hosted read-only sandbox demo** (offline fake-adapter showcase only—project registration, host binary discovery, and live arena CLIs are automatically disabled, while CSRF, `Origin`, `Host`, and `HttpOnly; SameSite=Strict; Secure` session cookies remain enforced):

- **Render (1-Click Blueprint)**: Deploy directly from this repository using [`render.yaml`](render.yaml) (auto-configures `Dockerfile`, `PIPELINE_PUBLIC_DEMO=1`, `PIPELINE_LANG=en`, `/api/health`, dynamic `$PORT`, and `$RENDER_EXTERNAL_URL`).
- **Docker / Fly.io / Cloud Run / Hugging Face Spaces**: Set `PIPELINE_PUBLIC_DEMO=1`, `PIPELINE_LANG=en`, and `PIPELINE_DASHBOARD_ORIGIN=https://<your-domain>` (auto-detected on Render, Hugging Face Spaces, Railway, and Fly.io). To require a shared judge access token instead of auto-session, also set `PIPELINE_DASHBOARD_TOKEN=<your-secret-token>`. See [`agent-orchestrator/OPERATIONS.en.md`](agent-orchestrator/OPERATIONS.en.md) for full instructions.

---

## Screenshots (English Workbench · `🎃 Kiroween` Theme)

![English workbench home in the Kiroween theme, with the five-stage demo launcher and an empty task list.](docs/screenshots/aipipeline_01_home.png)

![Demo run scrolled to the first test record: the normalize assertions run for real and exit 1.](docs/screenshots/aipipeline_02_test_failure.png)

![Code diff for the repaired coding attempt: identity return replaced by hyphen-join.](docs/screenshots/aipipeline_03_repair_diff.png)

![AST review verdict, hash-verified human approval, review_verdict.json archive, and all five stages completed.](docs/screenshots/aipipeline_04_review_approval.png)

---

## Architecture Overview

```mermaid
flowchart LR
    C["TOML config"] --> A["Unified Adapters<br/>fake / API / CLI / Docker"]
    A --> E["Resumable Engine<br/>SHA-256 state + evidence"]
    E --> T["Real OS Tests<br/>(fixed argv)"]
    E --> R["Independent Review<br/>(review_verdict.json)"]
    T -->|persisted feedback| A
    R -->|findings| A
    T --> P["Hash-Locked Human Approval"]
    R --> P
    E --> W["Embedded HTTP/SSE Workbench<br/>(EN / ZH + Kiroween)"]
    P --> W
```

> **Simulation vs. Live-Model Boundary**: The zero-key showcase (`kiroween-demo.example.toml`) uses scripted `fake` adapters to prove real engine state transitions, real OS Python assertions, non-executing AST checks, and hash-locked human approval—not LLM code quality. Live API and coding-CLI configurations are documented in [`agent-orchestrator/README.en.md`](agent-orchestrator/README.en.md).

---

## Verification & Kiro Artifacts

Run offline validation checks from `agent-orchestrator/`:

```bash
python -m orchestrator.cli --version
python scripts/generate_config_docs.py --check
python scripts/precommit.py --checks-only --base-ref HEAD
python -X utf8 scripts/verify_delivery.py --quick --redact-logs --output ../quick-verification
```

| Path | Description |
| --- | --- |
| [`START-HERE.md`](START-HERE.md) | 60-second judge & reviewer quickstart (CLI exit code `11` gate walkthrough + browser guide) |
| [`README.en.md`](README.en.md) | Detailed English walkthrough, CLI lifecycle commands, and verification details |
| [`agent-orchestrator/README.en.md`](agent-orchestrator/README.en.md) | English orchestrator reference: CLI commands, 10-adapter matrix, and TOML config guide |
| [`agent-orchestrator/DELIVERY.en.md`](agent-orchestrator/DELIVERY.en.md) | Offline vs. live verification boundaries, test suites, and dual-verified release rules |
| [`agent-orchestrator/OPERATIONS.en.md`](agent-orchestrator/OPERATIONS.en.md) | Hosted demo deployment (`render.yaml` / Docker), daemon supervision, sandboxes, and state backups |
| [`.kiro/specs/`](.kiro/specs/) | Kiro architecture blueprint and four module `requirements.md` / `design.md` / `tasks.md` suites |
| [`.kiro/steering/architecture-standards.md`](.kiro/steering/architecture-standards.md) | Always-on Kiro steering rules (zero runtime dependencies, evidence gates, adapter isolation, hygiene) |
| [`.kiro/hooks/verify-orchestrator-tests.json`](.kiro/hooks/verify-orchestrator-tests.json) | `PostFileSave` Kiro hook (plus [`.kiro.hook`](.kiro/hooks/verify-orchestrator-tests.kiro.hook) for IDE 0.x) running `verify_judge_demo.py` |
| [`README.zh-CN.md`](README.zh-CN.md) | Chinese documentation (中文说明) |

## Hackathon Eligibility & Pre-Existing Code Disclosure

- **Built New for Kiroween 2026**: Development started from an empty repository on **November 15, 2026** (initial commit `758a542`, after the October 30, 2026 hackathon start date) for the **`Frankenstein`** category, driven by Kiro specifications ([`.kiro/specs/`](.kiro/specs/)), always-on steering rules ([`.kiro/steering/`](.kiro/steering/)), and `PostFileSave` verification hooks ([`.kiro/hooks/`](.kiro/hooks/)).
- **Pre-Existing Code & Third-Party Libraries**: **None.** All orchestrator engine modules, 10 adapter integrations, SQLite collaboration store, HTTP/SSE server, and web workbench frontend assets (`HTML`/`CSS`/`JS`) were written from scratch during the hackathon period. The runtime uses **only the Python 3.11+ standard library** (`0` third-party `pip` packages and `0` vendored frontend libraries); external CLIs, APIs, Git, Python, and Docker are invoked strictly across standard OS/HTTP boundaries when configured.

## License

Released under the [MIT License](LICENSE).
