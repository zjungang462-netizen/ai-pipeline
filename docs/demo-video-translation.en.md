# Demo Video English Transcript & On-Screen UI Translation

- **Video URL**: `https://www.youtube.com/watch?v=6LW1qBKOxC4` (`1:58`)
- **English Subtitle Track (SRT)**: [`docs/demo-video-en.srt`](demo-video-en.srt)
- **Live English Workbench (v0.5.10, English + `🎃 Kiroween` theme)**: `https://ai-pipeline-workbench.onrender.com`

> **Note for Kiroween 2026 Judges**: The demonstration video was recorded with English voiceover while using an earlier Chinese-locale session of the workbench (`v0.5.9`). The current release (`v0.5.10`) and the live hosted application (`https://ai-pipeline-workbench.onrender.com`) default directly to English (`--lang en` / `?lang=en`) with a 1-click `中文 / EN` toggle. Below is the complete English transcript and translation of every Chinese UI label shown on screen.

---

## 1. Timestamped Narration & On-Screen UI Translation

| Time | English Spoken Narration | Translation of Chinese On-Screen UI |
| --- | --- | --- |
| `0:00–0:24` | *"Most AI agent wrappers trust an LLM when it says, 'I fixed the bug.' AI Pipeline is different. Built for Kiroween's Frankenstein category, it stitches cloud LLM APIs, local coding CLIs like Claude Code, Codex, and Qwen, Docker sandboxes, and real test runners into one zero-dependency Python workbench."* | **Home / Run Overview (`工作空间 / 运行概览`)**: Headline *"Make every multi-agent step backed by verifiable evidence"* (`让每一步多智能体协作，都有硬核证据可查。`); 4-stage pipeline diagram (Requirements & Architecture, Multi-Model Collaborative Coding, Model-Independent Verification, Independent Review & Human Approval Gate); 4 feature cards (Run Activity & Immutable Evidence, Container Isolation & Controlled Deployment, Real-Time Multi-Model Roundtable, Multi-Dimensional Budgets & Dual-Model Arena). Switches from Light to Dark theme. |
| `0:24–0:41` | *"Running purely on the Python 3.11 standard library, our embedded web console features a custom Kiroween purple-gold theme and a global Ctrl+K command palette. Let's load a five-stage engineering showcase with zero external API keys required."* | **Kiroween Theme & New Task Dialog (`新建任务`)**: Selects `kiroween-demo` (`Workflow with simulated executors` / `含模拟执行器的流程`) and loads the 5-stage zero-key demonstration prompt (`Kiroween 5-Stage Closed-Loop Verification Showcase` / `【Kiroween 五阶段闭环演练】`), with `Save as template` (`保存为模板`) and `Create & start` (`开始运行`). |
| `0:41–0:54` | *"Watch each stage advance in real time. Requirements, architecture design, code generation with non-zero Git diff enforcement, and a real Python test process verified by OS exit code."* | **Task Room (`任务房间`)**: Transitions from `Pending` (`等待执行`) to `Running` (`正在运行 · 0/5 -> 2/5 stages completed`). Stage stepper & right-side `Execution Evidence` (`执行证据`): `Requirements analysis` (`需求分析` · Done `#1`), `Solution design` (`方案设计` · Done `#1`), `Implementation` (`代码实现` · Running), `Test verification` (`测试验证` · Pending), `Human acceptance` (`人工验收` · Pending). |
| `0:54–1:04` | *"At the acceptance gate, SHA-256 hashes are locked. We inspect the unified code diff, click approve, and complete the workflow."* | **Awaiting Approval (`等待审批 · 4 / 5 stages completed`) & Code Diff Modal (`代码差异 · 代码实现`)**: Displays `SHA Verified` (`SHA 已校验`) badge and unified diff `diff --git a/coding_output.py b/coding_output.py` before approving `Human acceptance` (`人工验收`). |
| `1:04–1:44` | *"For complex engineering decisions, AI Pipeline stitches multiple minds together. Launch a live multi-model roundtable where a red-team skeptic challenges the developer, or open the dual-model arena to pit two coding CLIs against each other in isolated Git worktrees. Behind the scenes, Kiro powered our spec-driven development in our root `.kiro` directory. Architecture specs defined hash invariants, Kiro steering enforced our zero-dependency standard library constraint, and Kiro agent hooks automatically ran unit and DOM contract tests on every edit. Zero external runtime dependencies."* | **Completed Task Room (`流程完成 · 5 / 5 stages completed`)**: All 5 stages marked green (`Completed` / `已完成`). Activity feed displays real Python test execution record (`Exit code: 0` / `退出码: 0`, `Elapsed: 0.20s` / `耗时: 0.20s`, `Ready for human approval gate in Web Workbench`) and toolbar controls (`Export report` / `导出报告`, `Archive` / `归档`, `Create follow-up task` / `创建后续任务`). *(Current v0.5.10 has grown from 600+ to 931 automated tests across Windows and Linux CI.)* |
| `1:44–1:58` | *"Over 600 automated tests. Cryptographic evidence at every step. AI Pipeline turns multi-agent chaos into verifiable engineering. Thank you for watching."* | **Updated Home / Run Overview (`工作空间 / 运行概览`)**: Live workspace stats (`Registered projects: 1`, `Loaded tasks: 1`, `Completed / awaiting approval: 1 / 0`, `Adapters: 10`) and completed run listed in the `Task worktree` (`任务工作树`) sidebar. |

---

## 2. Glossary of Recurring Chinese UI Terms Seen in the Video

| Chinese UI Term | English Translation (as shown in `?lang=en` / Live App) |
| --- | --- |
| `工作空间 / 运行概览` | Workspace / Run overview |
| `新建任务` / `新建流水线任务` | New task / New pipeline task |
| `任务工作树` | Task worktree |
| `需求分析` | Requirements analysis |
| `方案设计` | Solution design |
| `代码实现` | Implementation |
| `测试验证` | Test verification |
| `人工验收` / `人工审批` | Human acceptance / Human approval |
| `等待执行` / `正在运行` / `等待审批` / `流程完成` | Pending / Running / Awaiting approval / Completed |
| `执行证据` / `产物档案` | Execution evidence / Artifact archive |
| `代码差异` / `SHA 已校验` | Code diff / SHA verified |
| `退出码` / `耗时` | Exit code / Elapsed time |
| `导出报告` | Export report |
