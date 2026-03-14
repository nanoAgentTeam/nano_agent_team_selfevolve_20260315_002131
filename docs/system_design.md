# nano_agent_team — Living System Design

> This document is maintained by the self-evolution process.
> Each PASS round appends to Evolution Changelog and updates the Component Map.
> Auditor agents read this first to avoid redundant scanning.

---

## Architecture Overview

nano_agent_team is a multi-agent swarm framework where:
- **Watchdog / Architect** — orchestrates the mission, spawns worker agents, monitors via blackboard
- **Worker agents** — spawned as separate processes, claim tasks from `central_plan.md`, execute and report
- **Blackboard** — shared state at `.blackboard/`: `global_indices/` (coordination), `resources/` (artifacts)
- **LLM Engine** — `backend/llm/engine.py`: streaming, middleware chain, tool dispatch, skill injection
- **Middlewares** — `src/core/middlewares/`: intercept LLM stream before/after each turn
- **Tools** — `backend/tools/`: registered in `tool_registry.py`, injected per agent role
- **Skills** — `.skills/<name>/SKILL.md`: activated on demand via `activate_skill` tool

### Request Flow
```
User mission
  → main.py (Watchdog + middleware chain)
    → AgentEngine.run() loop
      → LLM API (streaming)
        → StrategyMiddleware chain (WatchdogGuard, RequestMonitor, ...)
      → Tool dispatch (spawn_swarm_agent, blackboard, bash, ...)
        → Worker agent subprocess
          → AgentEngine.run() loop (sub-engine)
```

---

## Component Map

### Entry Points
| File | Purpose |
|------|---------|
| `main.py` | CLI entry: parses args, initializes Config, builds Watchdog + middleware chain |
| `evolve.sh` | Evolution loop: calls `main.py --evolution` repeatedly |
| `src/core/agent_wrapper.py` | SwarmAgent: wraps AgentEngine with blackboard, registry, tool setup |

### LLM Layer (`backend/llm/`)
| File | Purpose |
|------|---------|
| `engine.py` | Core LLM loop: streaming, tool call parsing, skill injection — **protected** |
| `providers.py` | LLMFactory: creates OpenAI/Anthropic/Gemini clients |
| `middleware.py` | StrategyMiddleware base class |
| `skill_registry.py` | Loads `.skills/*/SKILL.md`, exposes `get_skill(name)` |
| `tool_registry.py` | Registers all tools, creates per-agent tool instances |

### Middlewares (`src/core/middlewares/`)
| File | Wired Into | Purpose |
|------|-----------|---------|
| `watchdog_guard.py` | `main.py` (Watchdog only) | Enforces spawn/edit rules; injects persistence reminders |
| `request_monitor.py` | `main.py` (Watchdog only) | Tracks API request counts |
| `context_overflow.py` | `backend/llm/engine.py` | Handles context length overflow |
| `cost_tracker.py` | `main.py` (Watchdog only) | Monitors and reports token usage and estimated costs for LLM API calls |

### Tools (`backend/tools/`)
| File | Registered In | Used By |
|------|--------------|---------|
| `subagent.py` | `tool_registry.py` | Architect (legacy in-process subagent) |
| `activate_skill.py` | `tool_registry.py`, `main.py` | All agents |
| `arxiv_search.py` | `tool_registry.py`, `main.py`, `agent_bridge.py` | All agents (search arXiv papers) |
| `evolution_workspace.py` | injected in `main.py` evolution block | Watchdog (evolution mode only) |

### Source Tools (`src/tools/`)
| File | Purpose |
|------|---------|
| `spawn_tool.py` | `spawn_swarm_agent`: spawns agent subprocess, waits for RUNNING handshake |
| `blackboard_tool.py` | `blackboard`: create/read/update/append indices |
| `check_swarm_status_tool.py` | `check_swarm_status`: reads registry.json + process liveness |
| `wait_tool.py` | `wait`: sleep + optional new-message trigger |
| `finish_tool.py` | `finish`: terminates agent loop |

### Infrastructure (`backend/infra/`)
| File | Purpose |
|------|---------|
| `envs/local.py` | LocalEnvironment: bash, file ops, safety checks, auto_approve_patterns |
| `config.py` | Config: loads `llm_config.json`, `keys.json`, `tui_state.json` |
| `provider_registry.py` | Known providers and their API base URLs |

### Skills (`.skills/`)
| Skill | Trigger | Used By |
|-------|---------|---------|
| `test-driven-development` | When implementing any feature/bugfix | Developer agent |
| `verification-before-completion` | Before claiming work is done | Tester agent |
| `systematic-debugging` | When encountering a bug or test failure | Developer agent |
| `dispatching-parallel-agents` | When multiple independent tasks exist | Architect |
| `executing-plans` | When executing a written plan | Worker agents |
| `brainstorming` | Before creative/feature work | Architect |
| `using-superpowers` | Start of any session | All agents |

---

## Known Gaps & Opportunities

*(Updated by Auditor each round. Remove entries once addressed.)*

- No persistent agent memory across rounds (each agent starts fresh)
- `evolution_workspace.py` commit message format is minimal
- No structured logging of tool call latencies

---

## Evolution Changelog

*(Each PASS round appends here. Newest at top.)*

### Round 1 — DataAnalysisTool (FEATURE)
**Changed**: backend/tools/data_analysis.py, backend/llm/tool_registry.py, main.py, src/tui/agent_bridge.py, tests/test_data_analysis.py, docs/system_design.md
**What it does**: Adds a new tool that lets agents analyse tabular data files (CSV, TSV, JSON, Excel) with operations: describe, head, query, stats, value_counts, corr — powered by pandas
**Wired into**: main.py (watchdog.add_tool), src/tui/agent_bridge.py (_initialize_swarm_agent + _initialize_chat_engine), backend/llm/tool_registry.py (bootstrap_llm)

### Round 1 — Cost Tracking Middleware (FEATURE)
**Changed**: src/core/middlewares/cost_tracker.py, src/core/middlewares/__init__.py, main.py, docs/system_design.md, tests/test_cost_tracker.py
**What it does**: Adds a middleware that monitors and reports token usage and estimated costs for LLM API calls
**Wired into**: main.py (Watchdog middleware chain) and documented in system_design.md

### Round 2 — Integration: Wire Dead-Code Tools & Middleware (INTEGRATION)
**Changed**: backend/llm/tool_registry.py, main.py, src/tui/agent_bridge.py, tests/test_integration_wiring.py, docs/system_design.md
**What it does**: Wires previously dead-code modules into both entry points: ArxivSearchTool and ActivateSkillTool registered in tool_registry and added via add_tool() in main.py and agent_bridge.py; ParentProcessMonitorMiddleware added to watchdog extra_strategies in main.py and via add_strategy() in agent_bridge.py
**Wired into**: main.py (watchdog add_tool + extra_strategies), src/tui/agent_bridge.py (_initialize_swarm_agent + _initialize_chat_engine), backend/llm/tool_registry.py (bootstrap_llm)

### Round 3 — CodeHealthAnalyzerTool (FEATURE)
**Changed**: backend/tools/code_health.py, backend/llm/tool_registry.py, main.py, src/tui/agent_bridge.py, tests/test_code_health.py, docs/system_design.md
**What it does**: Adds a new tool that lets agents analyze Python source files for code health metrics — LOC, function/class counts, average function length, cyclomatic complexity estimates, longest/most-complex functions, and threshold violations — using only stdlib `ast`
**Wired into**: main.py (watchdog.add_tool), src/tui/agent_bridge.py (_initialize_swarm_agent + _initialize_chat_engine), backend/llm/tool_registry.py (bootstrap_llm)

### Round 4 — DependencyGraphTool (FEATURE)
**Changed**: backend/tools/dependency_graph.py, backend/llm/tool_registry.py, main.py, src/tui/agent_bridge.py, tests/test_dependency_graph.py, docs/system_design.md
**What it does**: Adds a new tool that lets agents analyze Python project import dependencies via AST — builds a full dependency graph and supports actions: analyze_project (full graph with metrics), find_circular_deps, find_orphans, find_hub_modules, trace_dependencies (upstream/downstream for a specific module)
**Wired into**: main.py (watchdog.add_tool), src/tui/agent_bridge.py (_initialize_swarm_agent + _initialize_chat_engine), backend/llm/tool_registry.py (bootstrap_llm)

<!-- rounds appended below by evolution process -->

### Round 5 — ExperienceMemoryTool (FEATURE)
**Changed**: backend/tools/experience_memory.py, backend/llm/tool_registry.py, main.py, src/tui/agent_bridge.py, tests/test_experience_memory.py, docs/system_design.md
**What it does**: Adds a persistent memory tool that lets agents save structured lessons (task_type, problem, approach, outcome, lesson) and retrieve them via keyword search or chronological listing — enables cross-session learning from past experiences
**Wired into**: main.py (watchdog.add_tool), src/tui/agent_bridge.py (_initialize_swarm_agent + _initialize_chat_engine), backend/llm/tool_registry.py (bootstrap_llm)
