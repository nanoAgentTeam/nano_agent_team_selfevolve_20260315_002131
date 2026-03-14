"""Unit tests for DependencyGraphTool."""

import json
import os
import tempfile
import shutil

import pytest

from backend.tools.dependency_graph import DependencyGraphTool


@pytest.fixture
def tool():
    return DependencyGraphTool()


@pytest.fixture
def sample_project():
    """Create a temporary Python project with known import structure.

    Structure:
        project/
            __init__.py
            main.py          -> imports utils, models
            utils.py          -> imports models
            models.py         -> no imports (leaf)
            orphan.py         -> no imports, not imported by anyone
            circular_a.py     -> imports circular_b
            circular_b.py     -> imports circular_a
    """
    tmpdir = tempfile.mkdtemp()
    pkg = os.path.join(tmpdir, "project")
    os.makedirs(pkg)

    files = {
        "__init__.py": "",
        "main.py": "from project import utils\nfrom project import models\n",
        "utils.py": "from project import models\n",
        "models.py": "import os\n",
        "orphan.py": "# standalone module\nx = 1\n",
        "circular_a.py": "from project import circular_b\n",
        "circular_b.py": "from project import circular_a\n",
    }
    for name, content in files.items():
        with open(os.path.join(pkg, name), "w") as f:
            f.write(content)

    yield pkg  # yield the package directory, not the parent
    shutil.rmtree(tmpdir)


# --- Tool properties ---


class TestToolProperties:
    def test_name(self, tool):
        assert tool.name == "dependency_graph"

    def test_description(self, tool):
        desc = tool.description.lower()
        assert "dependency" in desc or "import" in desc
        assert len(tool.description) > 20

    def test_parameters_schema(self, tool):
        schema = tool.parameters_schema
        assert schema["type"] == "object"
        assert "project_path" in schema["properties"]
        assert "action" in schema["properties"]
        assert "project_path" in schema["required"]

    def test_inherits_base_tool(self, tool):
        from backend.tools.base import BaseTool
        assert isinstance(tool, BaseTool)


# --- analyze_project action ---


class TestAnalyzeProject:
    def test_returns_modules_and_edges(self, tool, sample_project):
        result = json.loads(tool.execute(
            project_path=sample_project, action="analyze_project"
        ))
        assert "modules" in result
        assert "edges" in result
        assert isinstance(result["modules"], list)
        assert isinstance(result["edges"], list)
        assert len(result["modules"]) > 0

    def test_edges_contain_known_import(self, tool, sample_project):
        result = json.loads(tool.execute(
            project_path=sample_project, action="analyze_project"
        ))
        edges = result["edges"]
        # main.py imports utils — should appear as an edge
        edge_tuples = [(e["from"], e["to"]) for e in edges]
        # Check that at least one edge from main exists
        main_edges = [e for e in edges if "main" in e["from"]]
        assert len(main_edges) >= 1

    def test_module_count(self, tool, sample_project):
        result = json.loads(tool.execute(
            project_path=sample_project, action="analyze_project"
        ))
        # 7 files: __init__, main, utils, models, orphan, circular_a, circular_b
        assert len(result["modules"]) == 7

    def test_summary_stats(self, tool, sample_project):
        result = json.loads(tool.execute(
            project_path=sample_project, action="analyze_project"
        ))
        assert "summary" in result
        assert result["summary"]["total_modules"] == 7
        assert result["summary"]["total_internal_edges"] > 0


# --- find_circular_deps action ---


class TestCircularDeps:
    def test_detects_circular_dependency(self, tool, sample_project):
        result = json.loads(tool.execute(
            project_path=sample_project, action="find_circular_deps"
        ))
        assert "circular_dependencies" in result
        cycles = result["circular_dependencies"]
        assert len(cycles) >= 1
        # The cycle should involve circular_a and circular_b
        all_modules_in_cycles = set()
        for cycle in cycles:
            for mod in cycle:
                all_modules_in_cycles.add(mod)
        assert any("circular_a" in m for m in all_modules_in_cycles)
        assert any("circular_b" in m for m in all_modules_in_cycles)

    def test_no_false_positives(self, tool):
        """A project with no circular deps should return empty list."""
        tmpdir = tempfile.mkdtemp()
        pkg = os.path.join(tmpdir, "clean")
        os.makedirs(pkg)
        with open(os.path.join(pkg, "__init__.py"), "w") as f:
            f.write("")
        with open(os.path.join(pkg, "a.py"), "w") as f:
            f.write("from clean import b\n")
        with open(os.path.join(pkg, "b.py"), "w") as f:
            f.write("x = 1\n")
        try:
            result = json.loads(tool.execute(
                project_path=tmpdir, action="find_circular_deps"
            ))
            assert result["circular_dependencies"] == []
        finally:
            shutil.rmtree(tmpdir)


# --- find_orphans action ---


class TestOrphans:
    def test_detects_orphan_module(self, tool, sample_project):
        result = json.loads(tool.execute(
            project_path=sample_project, action="find_orphans"
        ))
        assert "orphan_modules" in result
        orphans = result["orphan_modules"]
        # orphan.py is not imported by anyone and imports nothing internal
        assert any("orphan" in m for m in orphans)

    def test_non_orphan_not_listed(self, tool, sample_project):
        result = json.loads(tool.execute(
            project_path=sample_project, action="find_orphans"
        ))
        orphans = result["orphan_modules"]
        # utils.py is imported by main.py — not an orphan
        assert not any("utils" in m and "circular" not in m for m in orphans)


# --- find_hub_modules action ---


class TestHubModules:
    def test_finds_hub_module(self, tool, sample_project):
        result = json.loads(tool.execute(
            project_path=sample_project, action="find_hub_modules"
        ))
        assert "hub_modules" in result
        hubs = result["hub_modules"]
        assert len(hubs) > 0
        # models is imported by main and utils — should appear in top hubs
        models_hubs = [h for h in hubs if "models" in h["module"]]
        assert len(models_hubs) == 1
        assert models_hubs[0]["imported_by_count"] >= 2
        # The top hub should have the highest in-degree
        assert hubs[0]["imported_by_count"] >= hubs[-1]["imported_by_count"]


# --- trace_dependencies action ---


class TestTraceDependencies:
    def test_trace_known_module(self, tool, sample_project):
        result = json.loads(tool.execute(
            project_path=sample_project,
            action="trace_dependencies",
            module_name="project.main",
        ))
        assert "module" in result
        assert "imports" in result
        assert "imported_by" in result
        # main imports utils and models
        assert len(result["imports"]) >= 2

    def test_trace_leaf_module(self, tool, sample_project):
        result = json.loads(tool.execute(
            project_path=sample_project,
            action="trace_dependencies",
            module_name="project.models",
        ))
        # models has no internal imports
        assert len(result["imports"]) == 0
        # models is imported by main and utils
        assert len(result["imported_by"]) >= 2

    def test_trace_nonexistent_module(self, tool, sample_project):
        result = json.loads(tool.execute(
            project_path=sample_project,
            action="trace_dependencies",
            module_name="project.nonexistent",
        ))
        assert "error" in result


# --- Error handling ---


class TestErrorHandling:
    def test_nonexistent_path(self, tool):
        result = tool.execute(project_path="/nonexistent/path", action="analyze_project")
        parsed = json.loads(result)
        assert "error" in parsed

    def test_invalid_action(self, tool, sample_project):
        result = tool.execute(project_path=sample_project, action="invalid_action")
        parsed = json.loads(result)
        assert "error" in parsed

    def test_default_action(self, tool, sample_project):
        """When no action specified, should default to analyze_project."""
        result = json.loads(tool.execute(project_path=sample_project))
        assert "modules" in result
        assert "edges" in result


# --- Integration: tool is importable and registered ---


class TestIntegration:
    def test_tool_importable(self):
        from backend.tools.dependency_graph import DependencyGraphTool
        t = DependencyGraphTool()
        assert t.name == "dependency_graph"

    def test_registered_in_tool_registry(self):
        import importlib
        mod = importlib.import_module("backend.llm.tool_registry")
        source_file = mod.__file__
        with open(source_file, "r") as f:
            content = f.read()
        assert "DependencyGraphTool" in content
        assert "dependency_graph" in content

    def test_wired_in_main(self):
        main_path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "main.py",
        )
        with open(main_path, "r") as f:
            content = f.read()
        assert "DependencyGraphTool" in content

    def test_wired_in_agent_bridge(self):
        bridge_path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "src", "tui", "agent_bridge.py",
        )
        with open(bridge_path, "rb") as f:
            content = f.read().decode("utf-8", errors="replace")
        assert "DependencyGraphTool" in content


# --- Self-analysis: run tool on workspace itself ---


class TestSelfAnalysis:
    def test_analyze_workspace(self, tool):
        """Run the tool on the actual workspace backend/tools directory."""
        workspace = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        tools_dir = os.path.join(workspace, "backend", "tools")
        result = json.loads(tool.execute(
            project_path=tools_dir, action="analyze_project"
        ))
        assert result["summary"]["total_modules"] > 5
        assert isinstance(result["modules"], list)
