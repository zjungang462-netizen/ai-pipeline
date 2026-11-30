# AI Pipeline (`agent-orchestrator`) — English Orchestrator Reference

> This is the English companion reference for [`agent-orchestrator/README.md`](README.md) (which also contains the auto-generated schema tables verified by `scripts/generate_config_docs.py --check`). See [`START-HERE.md`](../START-HERE.md) for the 60-second zero-key judge quickstart.

## Overview

`agent-orchestrator` chains requirements, architecture design, isolated coding, deterministic OS tests, independent structured reviews, and hash-locked human approvals into a single resumable pipeline—built strictly on the **Python 3.11+ standard library** (zero third-party runtime packages; Git required for code/worktree stages; Node.js optional for frontend JS contract tests).

---

## Quickstart (CLI & Browser Workbench)

Run all commands from `agent-orchestrator/` with `--lang en` (or `PIPELINE_LANG=en`):

```bash
# 1. Static config diagnostics (no model calls or login probes)
python -X utf8 -m orchestrator.cli --lang en doctor kiroween-demo.example.toml

# 2. Run the 5-stage offline demo (exits with code 11 at the human approval gate)
python -X utf8 -m orchestrator.cli --lang en run kiroween-demo.example.toml \
  --run-id demo-01 --task "Implement normalize(value)"

# 3. Inspect state, approve acceptance, and verify idempotent resume (exits 0)
python -X utf8 -m orchestrator.cli --lang en status kiroween-demo.example.toml --run-id demo-01
python -X utf8 -m orchestrator.cli --lang en approve kiroween-demo.example.toml --run-id demo-01 --stage acceptance
python -X utf8 -m orchestrator.cli --lang en resume kiroween-demo.example.toml --run-id demo-01

# 4. Launch the interactive English workbench
python -X utf8 -m orchestrator.cli --lang en dashboard \
  --config kiroween-demo.example.toml --port 8766 --open
```

### Exit Codes

| Exit Code | Meaning |
| --- | --- |
| `0` | All stages completed (`doctor`: zero diagnostic errors). |
| `11` | Pipeline paused at an explicit gate (`awaiting_approval`, `waiting_owner`, `waiting_external`, or `paused`). Not completion. |
| `1` | Stage execution failed or `doctor` detected errors. |
| `2` | Configuration validation, argument, or deployment-gate error. |

---

## Key CLI Subcommands

| Subcommand | Purpose |
| --- | --- |
| `doctor <config> [--json]` | Static validation of TOML schema, paths, budgets, allowlists, and adapter definitions (no network/model calls). |
| `run <config> --task ... [--run-id ...]` | Start a new evidence-tracked pipeline run. |
| `status <config> --run-id ...` | Display per-stage status, attempt counts, output hashes, and recorded usage. |
| `approve <config> --run-id ... --stage ...` | Hash-verify input/output manifests and approve a waiting stage, then resume. |
| `resume <config> --run-id ...` | Idempotently continue from the latest valid checkpoint without re-running completed stages. |
| `rerun-from <config> --run-id ... --stage ...` | Invalidate a stage and downstream stages and re-execute while keeping cumulative usage & budgets. |
| `dashboard --config ... [--port 8765] [--host 127.0.0.1] [--origin ...] [--public-demo]` | Launch the embedded HTTP/SSE collaborative workbench. |
| `deploy <config> --run-id ... --require-stage ... [--dry-run \| --apply]` | Controlled deployment runner bound to required `done` stages, outputs hash, and Git commit SHA. |
| `state-check` / `state-backup` / `state-restore` / `state-migrate` | Schema validation, SHA-256 verified backups, clean restores, and contract migrations. |
| `lessons-propose` / `lessons-approve` / `route-recommend` / `tune` / `export-usage` | Read-only failure pattern extraction, empirical adapter routing, policy tuning proposals, and usage CSV export. |
| `clean --state-dir ... [--dry-run \| --apply]` | Preview and prune expired run artifacts or stale Git worktree registrations. |

---

## Supported Adapters (`10` Runtimes)

| Adapter Type | Execution Model | Intended Roles & Safety Guardrails |
| --- | --- | --- |
| `openai_compat` | Cloud HTTP/SSE OpenAI-compatible API | `report`, `code`, `review`; streaming token telemetry, `4 MiB` non-stream response cap, secret env allowlist, JSON review constraints. |
| `cli_claude` | Local Claude Code CLI | Verified version preflight, `bare/safe-mode`, `Read/Glob/Grep/Edit/Write` for `code`, read-only for `report`/`review`, optional `~/.claude/settings.json` connection inheritance without modifying user settings. |
| `cli_codex` | Local Codex CLI | Verified version preflight, isolated execution, structured event telemetry, reasoning effort support (`xhigh`, etc.). |
| `cli_qwen` | Local Qwen Code CLI | `bare/safe-mode`, `stream-json` live telemetry, shell/network/subagent tools explicitly excluded. |
| `cli_qoder` | Local Qoder CLI | Verified version preflight, protocol `1.5.0` `stream-json` parsing, thinking mode (`auto`/`adaptive`/`disabled`). |
| `cli_agy` | Local Antigravity CLI | Verified version preflight, `plan`/`accept-edits` with sandbox enabled; workspace diff/test/approval enforced by engine. |
| `cli_dsh` | Local DeepSeek Harness CLI | Verified version preflight, structured output parsing, process-tree cleanup. |
| `cli_grok` | Hardened Docker Linux Container | Non-root container (`--cap-drop=ALL`, `--security-opt=no-new-privileges`, read-only rootfs), SHA-256 verified Linux binary, atomic host write-back only for declared editable files. |
| `cli_doubao` | Hardened Docker Linux Container | SHA-256 verified Linux binary & image, persistent device identity volume, isolated editable workspace mount with atomic verified write-back. |
| `fake` | Deterministic Offline Script | Zero-key reproducible verification (`scenario = "normalize_repair"` in [`kiroween-demo.example.toml`](kiroween-demo.example.toml)). Explicitly labeled as simulation in the UI. |

---

## Configuration Schema Summary

Every workflow is defined in a validated TOML file (see the 10 drift-checked `*.example.toml` templates in `agent-orchestrator/`):

- **Root**: `task_workdir`, `state_dir`, optional `git_exe`, `watch_root`, `watch_enforce`.
- **`[run_budget]`**: `max_tokens` (or `unlimited_tokens = true`), `max_duration_s`, optional `max_model_calls`, `max_unknown_calls`.
- **`[autonomy]`**: `enabled`, `allowed_files` (strict relative-path allowlist blocking `.git`, symlinks, and submodules), `baseline_paths`, `max_repair_rounds`, `max_stagnant_rounds`, `repair_batch_size`.
- **`[adapters.<name>]`**: `type`, role/model options, `timeout_s`, credential env var names (never raw secrets in TOML).
- **`[[stages]]`**: `name`, `kind` (`report` | `code` | `test` | `review`), `adapter` (or `test_cmd` argv list for `test`), `prompt`, `context_files`, `feedback_to`, `max_rounds`, `approval = true/false`, `allow_wait = true/false`.

For the complete auto-generated field-by-field schema and adapter option tables, see [`agent-orchestrator/README.md`](README.md). For verification boundaries and deployment operations, see [`DELIVERY.en.md`](DELIVERY.en.md) and [`OPERATIONS.en.md`](OPERATIONS.en.md).
