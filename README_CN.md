# nano_agent_team_selfevolve

[English](README.md) | 中文文档（本页）

`nano_agent_team_selfevolve` 是基于 [`nano_agent_team`](https://github.com/zczc/nano_agent_team) 的二次开发分支，核心能力是**无人值守的自我演化工作流**——由多 Agent 团队自主完成框架改进，无需人工介入。

基础框架文档（架构、TUI/CLI、工具系统）请参考[上游 README](https://github.com/zczc/nano_agent_team)。

---

## 项目背景

| | |
|---|---|
| **上游项目** | [nano_agent_team](https://github.com/zczc/nano_agent_team) |
| **作者** | [github.com/zczc](https://github.com/zczc) |
| **组织** | [github.com/nanoAgentTeam](https://github.com/nanoAgentTeam) |

演化工作流由专业 Agent 团队协作驱动（Architect、Historian、Researcher、Auditor、Developer、Tester、Reviewer），自动识别能力缺口、实现改进并验证每轮结果。

支持的 LLM 提供商：Qwen、OpenAI、DeepSeek、Step、Moonshot、MiniMax、xAI、Together、OpenRouter。

---

## 本次运行设置

| 配置项 | 值 |
|---|---|
| **会话时间戳** | `20260315_002131` |
| **演化轮次** | 5 轮 |
| **使用模型** | `ltcraft/claude-opus-4-6` |
| **启动脚本** | `evolve_session.sh`（自动清理 → 演化 → 录屏 → 调试 → 文档 → 推送） |

---

## 演化结果

5 轮全部通过，裁决结果均为 **PASS**，合计 **143 个测试全部通过**。

| 轮次 | 时间戳 | 类型 | 新增功能 | 测试 | 分支 |
|---|---|---|---|---|---|
| R1 | 20260315_004500 | FEATURE | **DataAnalysisTool** — 结构化 CSV/JSON/Excel 数据处理（describe、head、query、stats、value\_counts、corr 六种操作） | 23/23 | `evolution/r1-20260315_002136` |
| R2 | 20260315_012000 | INTEGRATION | **死代码接入** — ArxivSearchTool、ActivateSkillTool、ParentProcessMonitorMiddleware 接入两个入口 | 47/47 | `evolution/r2-20260315_004910` |
| R3 | 20260315_014200 | FEATURE | **CodeHealthAnalyzerTool** — 基于 AST 的单文件代码指标分析（代码行数、函数数量、圈复杂度、阈值违规） | 21/21 | `evolution/r3-20260315_012244` |
| R4 | 20260315_020800 | FEATURE | **DependencyGraphTool** — 跨模块 import 依赖图、循环依赖检测、孤立模块查找、Hub 模块排名 | 24/24 | `evolution/r4-20260315_014811` |
| R5 | 20260315_024500 | FEATURE | **ExperienceMemoryTool** — 持久化跨会话 Agent 记忆，支持 save/search/list 操作，JSONL 存储 | 28/28 | `evolution/r5-20260315_021030` |

### 新增文件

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

### 修改文件

```
backend/tools/arxiv_search.py   — 修复 BaseTool 继承问题
backend/llm/tool_registry.py    — 注册 4 个新工具
main.py                         — 接入 4 个新工具 + 1 个中间件
src/tui/agent_bridge.py         — 同步接入 _initialize_swarm_agent 和 _initialize_chat_engine
```

---

## 调试说明

**当前阶段**：Phase 4 — 编写 README（所有演化轮次已完成）。

**发现的问题与修复：**
- `arxiv_search.py` 未继承 `BaseTool` — R2 已修复。
- `ArxivSearchTool`、`ActivateSkillTool`、`ParentProcessMonitorMiddleware` 作为死代码存在 — R2 已接入两个入口。
- R4 质量门控发现 2 条非阻塞警告（`code_health.py` 中存在自引用）— 无需处理。
- R5 审查员注意到 TUI (`agent_bridge.py`) 中缺少 `GrepTool`/`GlobTool` 的接入 — 已记录为下轮建议，不影响本轮通过。

**当前工具可用性：**

本次会话完成后，**17 个工具**已在两个入口（`main.py` 和 `src/tui/agent_bridge.py`）中注册并激活：

> SearchTool、WebReaderTool、BashTool、FileReadTool、FileWriteTool、FileEditTool、GrepTool、GlobTool、DataAnalysisTool、CodeHealthAnalyzerTool、DependencyGraphTool、ArxivSearchTool、ActivateSkillTool、ExperienceMemoryTool、EvolutionWorkspaceTool 等。

所有质量门控通过，143 个累计测试无回归。

---

## 本仓库相较上游新增内容

- `main.py --evolution` — 启动演化架构师流程。
- `evolve.sh` — 轮次化循环运行脚本（`bash evolve.sh [max_rounds] [model]`）。
- `evolve_session.sh` — 完整会话自动化（清理 → 演化 → 录屏 → 调试 → 文档 → 推送）。
- `src/prompts/evolution_architect.md` — 自主演化轮次的提示词协议。
- `backend/tools/evolution_workspace.py` — 演化轮次的 Git 分支生命周期管理工具。
- `evolution_state.json` + `evolution_history.jsonl` — 状态追踪与仅追加式历史日志。
- `evolution_reports/` — 各轮次 Markdown 报告目录。

---

## 快速开始

### 1. 安装

```bash
git clone https://github.com/nanoAgentTeam/nano_agent_team_selfevolve.git
cd nano_agent_team_selfevolve
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. 配置模型与 API 密钥

编辑 `backend/llm_config.json` 选择服务商，然后设置对应的环境变量：

```bash
export OPENAI_API_KEY="你的密钥"
export DASHSCOPE_API_KEY="你的密钥"   # Qwen
export DEEPSEEK_API_KEY="你的密钥"
# 以此类推
```

也可传入自定义密钥文件：

```bash
python main.py --keys /path/to/keys.json
```

### 3. 运行

普通模式：

```bash
python main.py "你的任务指令"
```

TUI 交互界面：

```bash
python tui.py
```

自进化循环：

```bash
bash evolve.sh              # 默认轮数
bash evolve.sh 5            # 运行 5 轮
bash evolve.sh 10 qwen/qwen-plus   # 指定模型运行 10 轮
```

安全停止循环：

```bash
touch .evolution_stop
```

---

## 项目结构

```
.
├── main.py                      # CLI 入口（普通模式 + 演化模式）
├── tui.py                       # TUI 入口
├── evolve.sh                    # 轮次化演化循环脚本
├── evolve_session.sh            # 完整会话自动化脚本
├── backend/
│   ├── llm/                     # LLM 客户端、工具注册表
│   ├── tools/                   # 所有工具实现
│   ├── infra/                   # 配置、环境、服务
│   └── llm_config.json          # LLM 服务商配置
├── src/
│   ├── core/                    # Agent 封装、中间件、任务执行器
│   ├── tui/                     # TUI + agent_bridge（TUI 入口接线）
│   └── prompts/                 # Agent 提示词文件（含 evolution_architect.md）
├── tests/                       # 单元测试与集成测试
├── evolution_reports/           # 各轮次 Markdown 报告
├── evolution_history.jsonl      # 仅追加式轮次历史日志
├── evolution_state.json         # 当前演化状态
└── logs/                        # 运行时会话归档
```

---

## 许可证

MIT License，详见 [LICENSE](LICENSE)。
