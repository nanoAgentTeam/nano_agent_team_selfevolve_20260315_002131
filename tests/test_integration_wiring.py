"""Integration wiring tests for Round 2.

Verifies that ArxivSearchTool, ActivateSkillTool, and ParentProcessMonitorMiddleware
are properly wired into all entry points (tool_registry, main.py, agent_bridge.py).
"""

import ast
import os
import re

import pytest


WORKSPACE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _read_source(rel_path: str) -> str:
    """Read a source file from the workspace."""
    full = os.path.join(WORKSPACE, rel_path)
    with open(full, "r", encoding="utf-8", errors="replace") as f:
        return f.read()


# ── Import checks ──────────────────────────────────────────────────

class TestImports:
    """Verify all wired modules can be imported without errors."""

    def test_import_arxiv_search_tool(self):
        from backend.tools.arxiv_search import ArxivSearchTool
        tool = ArxivSearchTool()
        assert tool.name == "arxiv_search"

    def test_import_activate_skill_tool(self):
        from backend.tools.activate_skill import ActivateSkillTool
        tool = ActivateSkillTool()
        assert tool.name == "activate_skill"

    def test_import_parent_process_monitor(self):
        from src.core.middlewares import ParentProcessMonitorMiddleware
        m = ParentProcessMonitorMiddleware(
            parent_pid=os.getpid(),
            agent_name="test",
            blackboard_dir="/tmp",
        )
        assert m.parent_pid == os.getpid()

    def test_import_from_middlewares_init(self):
        """ParentProcessMonitorMiddleware must be importable from the package."""
        from src.core.middlewares import ParentProcessMonitorMiddleware
        assert ParentProcessMonitorMiddleware is not None


# ── Tool registry wiring ──────────────────────────────────────────

class TestToolRegistryWiring:
    """Verify tools are registered in bootstrap_llm()."""

    def test_arxiv_search_registered(self):
        src = _read_source("backend/llm/tool_registry.py")
        assert "ArxivSearchTool" in src, "ArxivSearchTool not found in tool_registry.py"
        assert "arxiv_search" in src, "arxiv_search key not found in tool_registry.py"

    def test_activate_skill_registered(self):
        src = _read_source("backend/llm/tool_registry.py")
        assert "ActivateSkillTool" in src, "ActivateSkillTool not found in tool_registry.py"
        assert "activate_skill" in src, "activate_skill key not found in tool_registry.py"


# ── main.py wiring ────────────────────────────────────────────────

class TestMainPyWiring:
    """Verify tools and middleware are wired in the CLI entry point."""

    @pytest.fixture(autouse=True)
    def _load_main(self):
        self.src = _read_source("main.py")

    def test_arxiv_search_imported(self):
        assert "ArxivSearchTool" in self.src

    def test_activate_skill_imported(self):
        assert "ActivateSkillTool" in self.src

    def test_arxiv_search_add_tool(self):
        assert re.search(r"add_tool\(.*ArxivSearchTool", self.src), \
            "ArxivSearchTool not added via add_tool() in main.py"

    def test_activate_skill_add_tool(self):
        assert re.search(r"add_tool\(.*ActivateSkillTool", self.src), \
            "ActivateSkillTool not added via add_tool() in main.py"

    def test_parent_process_monitor_imported(self):
        assert "ParentProcessMonitorMiddleware" in self.src

    def test_parent_process_monitor_in_strategies(self):
        # Should appear in extra_strategies or add_strategy
        assert re.search(
            r"ParentProcessMonitorMiddleware\(", self.src
        ), "ParentProcessMonitorMiddleware not instantiated in main.py"


# ── agent_bridge.py wiring ────────────────────────────────────────

class TestAgentBridgeWiring:
    """Verify tools and middleware are wired in the TUI entry point."""

    @pytest.fixture(autouse=True)
    def _load_bridge(self):
        self.src = _read_source("src/tui/agent_bridge.py")

    def test_arxiv_search_in_bridge(self):
        assert "ArxivSearchTool" in self.src, \
            "ArxivSearchTool not found in agent_bridge.py"

    def test_arxiv_search_add_tool_bridge(self):
        assert re.search(r"add_tool\(.*ArxivSearchTool", self.src), \
            "ArxivSearchTool not added via add_tool() in agent_bridge.py"

    def test_activate_skill_in_bridge(self):
        assert "ActivateSkillTool" in self.src, \
            "ActivateSkillTool not found in agent_bridge.py"

    def test_activate_skill_add_tool_bridge(self):
        assert re.search(r"add_tool\(.*ActivateSkillTool", self.src) or \
               "ActivateSkillTool()" in self.src, \
            "ActivateSkillTool not added via add_tool() or in tool list in agent_bridge.py"

    def test_parent_process_monitor_in_bridge(self):
        assert "ParentProcessMonitorMiddleware" in self.src, \
            "ParentProcessMonitorMiddleware not found in agent_bridge.py"

    def test_parent_process_monitor_add_strategy_bridge(self):
        assert re.search(
            r"add_strategy\(.*ParentProcessMonitorMiddleware", self.src, re.DOTALL
        ), "ParentProcessMonitorMiddleware not added via add_strategy() in agent_bridge.py"


# ── Tool conformance ──────────────────────────────────────────────

class TestToolConformance:
    """Verify tools follow BaseTool interface."""

    def test_arxiv_search_inherits_base_tool(self):
        from backend.tools.base import BaseTool
        from backend.tools.arxiv_search import ArxivSearchTool
        assert issubclass(ArxivSearchTool, BaseTool), \
            "ArxivSearchTool must inherit from BaseTool"

    def test_arxiv_search_has_required_attrs(self):
        from backend.tools.arxiv_search import ArxivSearchTool
        tool = ArxivSearchTool()
        assert hasattr(tool, "name")
        assert hasattr(tool, "description")
        assert hasattr(tool, "parameters_schema")
        assert hasattr(tool, "execute")
        assert isinstance(tool.parameters_schema, dict)

    def test_activate_skill_has_required_attrs(self):
        from backend.tools.activate_skill import ActivateSkillTool
        tool = ActivateSkillTool()
        assert hasattr(tool, "name")
        assert hasattr(tool, "description")
        assert hasattr(tool, "parameters_schema")
        assert hasattr(tool, "execute")
        assert isinstance(tool.parameters_schema, dict)


# ── Middleware conformance ────────────────────────────────────────

class TestMiddlewareConformance:
    """Verify ParentProcessMonitorMiddleware follows StrategyMiddleware interface."""

    def test_inherits_strategy_middleware(self):
        from src.core.middlewares import ParentProcessMonitorMiddleware
        from backend.llm.middleware import StrategyMiddleware
        assert issubclass(ParentProcessMonitorMiddleware, StrategyMiddleware)

    def test_has_call_method(self):
        from src.core.middlewares import ParentProcessMonitorMiddleware
        assert callable(getattr(ParentProcessMonitorMiddleware, "__call__", None))


# ── Middlewares __init__.py exports ───────────────────────────────

class TestMiddlewaresExports:
    """Verify __init__.py exports ParentProcessMonitorMiddleware."""

    def test_exported_in_all(self):
        src = _read_source("src/core/middlewares/__init__.py")
        assert "ParentProcessMonitorMiddleware" in src
