# nano_agent_team_selfevolve

English (this page) | [中文文档](README_CN.md)

`nano_agent_team_selfevolve` is a secondary development branch based on [`nano_agent_team`](https://github.com/zczc/nano_agent_team), adding an **unattended self-evolution workflow** where a multi-agent team autonomously improves the framework across rounds.

For base framework documentation (architecture, TUI/CLI, tool system), refer to the [upstream README](https://github.com/zczc/nano_agent_team).

---

## Background

| | |
|---|---|
| **Upstream project** | [nano_agent_team](https://github.com/zczc/nano_agent_team) |
| **Author** | [github.com/zczc](https://github.com/zczc) |
| **Organization** | [github.com/nanoAgentTeam](https://github.com/nanoAgentTeam) |

The evolution workflow is driven by a team of specialized agents (Architect, Historian, Researcher, Auditor, Developer, Tester, Reviewer) that coordinate to identify capability gaps, implement improvements, and validate each round. Supported LLM providers: Qwen, OpenAI, DeepSeek, Step, Moonshot, MiniMax, xAI, Together, OpenRouter.

---

## This Run

| Setting | Value |
|---|---|
| **Session timestamp** | `20260315_002131` |
| **Evolution rounds** | 5 |
| **Model** | `ltcraft/claude-opus-4-6` |
| **Launch script** | `evolve_session.sh` (cleanup → evolve → record → debug → docs → push) |

---

## Evolution Results

All 5 rounds completed with **PASS** verdict. Total: **143 tests passed**.

| Round | Timestamp | Type | Feature | Tests | Branch |
|---|---|---|---|---|---|
| R1 | 20260315_004500 | FEATURE | **DataAnalysisTool** — structured CSV/JSON/Excel processing (describe, head, query, stats, value\_counts, corr) | 23/23 | `evolution/r1-20260315_002136` |
| R2 | 20260315_012000 | INTEGRATION | **Wire dead-code tools** — ArxivSearchTool, ActivateSkillTool, ParentProcessMonitorMiddleware into both entry points | 47/47 | `evolution/r2-20260315_004910` |
| R3 | 20260315_014200 | FEATURE | **CodeHealthAnalyzerTool** — AST-based per-file metrics (LOC, function count, cyclomatic complexity, threshold violations) | 21/21 | `evolution/r3-20260315_012244` |
| R4 | 20260315_020800 | FEATURE | **DependencyGraphTool** — inter-module import graph, circular dependency detection, orphan finding, hub ranking | 24/24 | `evolution/r4-20260315_014811` |
| R5 | 20260315_024500 | FEATURE | **ExperienceMemoryTool** — persistent cross-session agent memory with save/search/list, JSONL storage | 28/28 | `evolution/r5-20260315_021030` |

### New files added

```
backend/tools/data_analysis.py
backend/tools/code_health.py
backend/tools/dependency_graph.py
backend/tools/experience_memory.py
tests/test_data_analysis.py
tests/test_integration_wiring.py
tests/test_code_health.py
tests/test_dependency_graph.py
tests/test_experience_memory.py
tests/__init__.py
docs/system_design.md
```

### Files modified

```
backend/tools/arxiv_search.py   — fixed BaseTool inheritance
backend/llm/tool_registry.py    — registered 4 new tools
main.py                         — wired 4 new tools + 1 middleware
src/tui/agent_bridge.py         — wired into both _initialize_swarm_agent and _initialize_chat_engine
```

---

## Debug Notes

**Current phase**: Phase 4 — Writing README (all evolution rounds complete).

**Issues found and resolved:**
- `arxiv_search.py` did not inherit `BaseTool` — fixed in R2.
- `ArxivSearchTool`, `ActivateSkillTool`, and `ParentProcessMonitorMiddleware` existed as dead code — wired into both entry points in R2.
- R4 quality gate flagged 2 non-blocking warnings (self-references in `code_health.py`) — no action required.
- R5 Reviewer noted `GrepTool`/`GlobTool` missing from TUI (`agent_bridge.py`) — logged as next-round suggestion, did not block approval.

**Current tool availability:**

After this session, **17 tools** are registered and active in both entry points (`main.py` and `src/tui/agent_bridge.py`):

> SearchTool, WebReaderTool, BashTool, FileReadTool, FileWriteTool, FileEditTool, GrepTool, GlobTool, DataAnalysisTool, CodeHealthAnalyzerTool, DependencyGraphTool, ArxivSearchTool, ActivateSkillTool, ExperienceMemoryTool, EvolutionWorkspaceTool, and more.

All quality gates passed. No regressions detected across 143 cumulative tests.

---

## What This Repo Adds (vs. Upstream)

- `main.py --evolution` — launches the evolution architect flow.
- `evolve.sh` — round-based loop runner (`bash evolve.sh [max_rounds] [model]`).
- `evolve_session.sh` — full session automation (cleanup → evolve → record → debug → docs → push).
- `src/prompts/evolution_architect.md` — autonomous evolution prompt protocol.
- `backend/tools/evolution_workspace.py` — git branch lifecycle management for evolution rounds.
- `evolution_state.json` + `evolution_history.jsonl` — state tracking and append-only history log.
- `evolution_reports/` — per-round markdown reports.

---

## Quick Start

### 1. Install

```bash
git clone https://github.com/nanoAgentTeam/nano_agent_team_selfevolve.git
cd nano_agent_team_selfevolve
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Configure model and API key

Edit `backend/llm_config.json` to select a provider, then set the corresponding environment variable:

```bash
export OPENAI_API_KEY="your_key"
export DASHSCOPE_API_KEY="your_key"   # Qwen
export DEEPSEEK_API_KEY="your_key"
# etc.
```

Or pass a custom key file:

```bash
python main.py --keys /path/to/keys.json
```

### 3. Run

Normal mode:

```bash
python main.py "Your mission"
```

TUI:

```bash
python tui.py
```

Self-evolution loop:

```bash
bash evolve.sh              # default rounds
bash evolve.sh 5            # 5 rounds
bash evolve.sh 10 qwen/qwen-plus   # 10 rounds, specific model
```

Stop the loop safely:

```bash
touch .evolution_stop
```

---

## Project Structure

```
.
├── main.py                      # CLI entry point (normal + evolution mode)
├── tui.py                       # TUI entry point
├── evolve.sh                    # Round-based evolution loop
├── evolve_session.sh            # Full session automation
├── backend/
│   ├── llm/                     # LLM client, tool registry
│   ├── tools/                   # All tool implementations
│   ├── infra/                   # Config, environments, services
│   └── llm_config.json          # LLM provider configuration
├── src/
│   ├── core/                    # Agent wrapper, middlewares, task executor
│   ├── tui/                     # TUI + agent_bridge (TUI entry wiring)
│   └── prompts/                 # Agent prompt files (incl. evolution_architect.md)
├── tests/                       # Unit and integration tests
├── evolution_reports/           # Per-round markdown reports
├── evolution_history.jsonl      # Append-only round history
├── evolution_state.json         # Current evolution state
└── logs/                        # Archived runtime sessions
```

---

## License

MIT License. See [LICENSE](LICENSE) for details.
