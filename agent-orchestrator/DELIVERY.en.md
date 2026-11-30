# Delivery, Offline Verification & Testing Boundaries (`DELIVERY.en.md`)

> English translation and authoritative summary of [`DELIVERY.md`](DELIVERY.md).

## Current Version: `v0.5.10`

`agent-orchestrator` separates **deterministic offline verification** (zero API keys, zero paid calls, reproducible on any machine with Python 3.11+ and Git) from **live model/CLI verification** (which requires user credentials and external endpoints).

---

## 1. Authoritative Offline Verification Commands

Run from `agent-orchestrator/` (always place `--output` outside `agent-orchestrator/`):

```bash
# 1. One-command 5-stage judge showcase (~5 seconds, zero API keys)
python -X utf8 scripts/verify_judge_demo.py

# 2. Config schema & example drift check
python -X utf8 scripts/generate_config_docs.py --check

# 3. Pre-commit credential scan, diff whitespace check & config parser checks
python -X utf8 scripts/precommit.py --checks-only --base-ref HEAD

# 4. Quick offline verification suite (core gates, HTTP/SSE, CLI, i18n & smoke)
python -X utf8 scripts/verify_delivery.py --quick --redact-logs --output ../quick-verification

# 5. Full offline regression suite (all Python + Node.js frontend contract suites)
python -X utf8 scripts/verify_delivery.py --suite full --redact-logs --output ../full-verification

# Optional parallel full run using checked-in module timing hints
python -X utf8 scripts/verify_delivery.py --suite full --workers 8 \
  --timing-baseline tests/fixtures/verification-module-timings.json \
  --redact-logs --output ../full-verification-8w
```

### Release Acceptance Criteria (`scripts/release.py`)

A verified release archive requires **two independent full offline runs** on a clean Git `HEAD`:
1. Full offline verification on the exported source tree (`delivery-metadata/verification.json`).
2. Full offline verification after extracting the generated `.zip` into an independent temporary directory (`verification-package/verification.json`).

Both runs must report `exit_code == 0`, zero failures, zero errors, zero unexpected skips, and `source_unchanged == true`.

---

## 2. Simulation vs. Live-Model Boundaries

- **Offline Showcase (`kiroween-demo.example.toml`)**:
  - Uses deterministic scripted `fake` adapters for requirements, design, coding, and AST review.
  - Executes **real** Git worktree/commit sealing, **real** Python `test_cmd` assertions (`exit 1` -> feedback persistence -> `exit 0`), **real** non-executing Python `ast` inspection producing `review_verdict.json`, and **real** SHA-256 hash-locked human approval gates (`exit 11` -> `approve` -> `exit 0`).
  - Demonstrates engine state transitions, evidence verification, and workbench controls—it is **not** a benchmark of general LLM coding quality.
- **Live API / Coding CLI Adapters (`openai_compat`, `cli_claude`, `cli_codex`, `cli_qwen`, `cli_qoder`, `cli_agy`, `cli_dsh`, `cli_grok`, `cli_doubao`)**:
  - Live protocol fixtures in `tests/` validate protocol parsing, version gates, token deduplication, stream redaction, and failure handling offline.
  - Real runs require local CLI logins or provider API keys configured strictly via environment variables (never stored in TOML or committed to Git) and may incur provider charges.
  - Recorded token/duration telemetry tracks reported usage and budget reservations; it does **not** claim to represent provider invoice amounts.

---

## 3. Platform Support

- **Windows & Linux/POSIX**: Core engine, HTTP/SSE workbench, SQLite WAL storage, CLI lifecycle, Docker container entry, and offline suites are validated on both Windows (primary development host) and Linux/POSIX (GitHub Actions CI and Docker `python:3.11-slim`).
- **Windows-Specific Tests**: Windows Job Object process-tree containment tests automatically skip on Linux under the explicit platform skip allowlist (`--allow-linux-windows-skips`).
- **Optional Node.js**: Required only when running the 7 frontend JavaScript contract tests (`tests/js/*.cjs`); the Python orchestrator and browser workbench themselves require zero Node.js or third-party `pip` packages.
