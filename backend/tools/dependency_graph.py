"""DependencyGraphTool — AST-based Python import dependency analysis.

Scans a Python project directory and builds an import dependency graph.
Supports: analyze_project, find_circular_deps, find_orphans,
find_hub_modules, trace_dependencies.
"""

import ast
import json
import os
from collections import defaultdict
from pathlib import Path
from typing import Any

from backend.tools.base import BaseTool


class DependencyGraphTool(BaseTool):
    """Analyzes Python import dependencies using AST parsing."""

    @property
    def name(self) -> str:
        return "dependency_graph"

    @property
    def description(self) -> str:
        return (
            "Analyze Python import dependencies in a project directory. "
            "Builds an AST-based dependency graph and supports actions: "
            "analyze_project (full graph), find_circular_deps, find_orphans, "
            "find_hub_modules, trace_dependencies (for a specific module)."
        )

    @property
    def parameters_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "project_path": {
                    "type": "string",
                    "description": "Absolute path to the Python project directory to analyze.",
                },
                "action": {
                    "type": "string",
                    "description": (
                        "Action to perform. One of: analyze_project, "
                        "find_circular_deps, find_orphans, find_hub_modules, "
                        "trace_dependencies."
                    ),
                    "enum": [
                        "analyze_project",
                        "find_circular_deps",
                        "find_orphans",
                        "find_hub_modules",
                        "trace_dependencies",
                    ],
                    "default": "analyze_project",
                },
                "module_name": {
                    "type": "string",
                    "description": (
                        "Dotted module name for trace_dependencies action "
                        "(e.g. 'mypackage.utils')."
                    ),
                },
            },
            "required": ["project_path"],
        }

    def execute(self, **kwargs: Any) -> str:
        project_path = kwargs.get("project_path", "")
        action = kwargs.get("action", "analyze_project")
        module_name = kwargs.get("module_name")

        if not os.path.isdir(project_path):
            return json.dumps({"error": f"Directory not found: {project_path}"})

        valid_actions = {
            "analyze_project",
            "find_circular_deps",
            "find_orphans",
            "find_hub_modules",
            "trace_dependencies",
        }
        if action not in valid_actions:
            return json.dumps({"error": f"Unknown action: {action}. Valid: {sorted(valid_actions)}"})

        try:
            graph = self._build_graph(project_path)

            if action == "analyze_project":
                result = self._analyze_project(graph)
            elif action == "find_circular_deps":
                result = self._find_circular_deps(graph)
            elif action == "find_orphans":
                result = self._find_orphans(graph)
            elif action == "find_hub_modules":
                result = self._find_hub_modules(graph)
            elif action == "trace_dependencies":
                if not module_name:
                    return json.dumps({"error": "module_name is required for trace_dependencies"})
                result = self._trace_dependencies(graph, module_name)
            else:
                result = {"error": f"Unhandled action: {action}"}

            return json.dumps(result, indent=2)
        except Exception as exc:
            return json.dumps({"error": f"Analysis failed: {str(exc)}"})

    # ---- graph building ----

    def _build_graph(self, project_path: str) -> dict:
        """Build the dependency graph from all .py files under project_path.

        Returns dict with:
            modules: set of dotted module names
            edges: dict mapping module -> set of imported modules (internal only)
            root: the project_path as Path
        """
        root = Path(project_path).resolve()
        modules: set[str] = set()
        edges: dict[str, set[str]] = defaultdict(set)

        # Discover all .py files
        py_files: list[Path] = []
        for dirpath, _dirs, filenames in os.walk(root):
            for fn in filenames:
                if fn.endswith(".py"):
                    py_files.append(Path(dirpath) / fn)

        # Build module name mapping
        for py_file in py_files:
            mod_name = self._path_to_module(py_file, root)
            if mod_name:
                modules.add(mod_name)

        # Parse imports
        for py_file in py_files:
            mod_name = self._path_to_module(py_file, root)
            if not mod_name:
                continue
            imports = self._extract_imports(py_file)
            for imp in imports:
                # Only track internal edges
                if imp in modules:
                    edges[mod_name].add(imp)

        return {"modules": modules, "edges": edges, "root": root}

    def _path_to_module(self, py_file: Path, root: Path) -> str | None:
        """Convert a .py file path to a dotted module name relative to root's parent."""
        try:
            rel = py_file.relative_to(root)
        except ValueError:
            return None
        parts = list(rel.parts)
        if not parts:
            return None
        # Remove .py extension from last part
        parts[-1] = parts[-1].removesuffix(".py")
        # Handle __init__
        if parts[-1] == "__init__":
            parts = parts[:-1]
        if not parts:
            # root-level __init__.py — use the directory name
            return root.name
        # Prepend the root directory name as the top-level package
        return ".".join([root.name] + parts)

    def _extract_imports(self, py_file: Path) -> list[str]:
        """Extract import targets from a Python file using AST."""
        try:
            source = py_file.read_text(encoding="utf-8", errors="replace")
            tree = ast.parse(source, filename=str(py_file))
        except (SyntaxError, UnicodeDecodeError):
            return []

        imports: list[str] = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    imports.append(alias.name)
            elif isinstance(node, ast.ImportFrom):
                if node.module:
                    imports.append(node.module)
                    # Also add fully-qualified sub-imports
                    for alias in node.names:
                        imports.append(f"{node.module}.{alias.name}")
        return imports

    # ---- actions ----

    def _analyze_project(self, graph: dict) -> dict:
        modules = sorted(graph["modules"])
        edges_list = []
        for src, targets in sorted(graph["edges"].items()):
            for tgt in sorted(targets):
                edges_list.append({"from": src, "to": tgt})

        return {
            "modules": modules,
            "edges": edges_list,
            "summary": {
                "total_modules": len(modules),
                "total_internal_edges": len(edges_list),
            },
        }

    def _find_circular_deps(self, graph: dict) -> dict:
        """Detect circular dependencies using DFS cycle detection."""
        edges = graph["edges"]
        visited: set[str] = set()
        rec_stack: set[str] = set()
        cycles: list[list[str]] = []

        def dfs(node: str, path: list[str]) -> None:
            visited.add(node)
            rec_stack.add(node)
            path.append(node)

            for neighbor in edges.get(node, set()):
                if neighbor not in visited:
                    dfs(neighbor, path)
                elif neighbor in rec_stack:
                    # Found a cycle — extract it
                    cycle_start = path.index(neighbor)
                    cycle = path[cycle_start:] + [neighbor]
                    # Normalize: start from the smallest element
                    min_idx = cycle[:-1].index(min(cycle[:-1]))
                    normalized = cycle[min_idx:-1] + cycle[:min_idx] + [cycle[min_idx]]
                    # Deduplicate
                    cycle_key = tuple(normalized)
                    if cycle_key not in seen_cycles:
                        seen_cycles.add(cycle_key)
                        cycles.append(normalized)

            path.pop()
            rec_stack.discard(node)

        seen_cycles: set[tuple[str, ...]] = set()
        for mod in sorted(graph["modules"]):
            if mod not in visited:
                dfs(mod, [])

        return {"circular_dependencies": cycles}

    def _find_orphans(self, graph: dict) -> dict:
        """Find modules that neither import nor are imported by any internal module."""
        modules = graph["modules"]
        edges = graph["edges"]

        # Modules that import something
        importers = {m for m, targets in edges.items() if targets}
        # Modules that are imported by something
        imported = set()
        for targets in edges.values():
            imported.update(targets)

        orphans = sorted(
            m for m in modules
            if m not in importers and m not in imported
            and not m.endswith("__init__")  # __init__.py is structural
        )
        return {"orphan_modules": orphans}

    def _find_hub_modules(self, graph: dict) -> dict:
        """Find modules with the highest in-degree (most imported by others)."""
        in_degree: dict[str, set[str]] = defaultdict(set)
        for src, targets in graph["edges"].items():
            for tgt in targets:
                in_degree[tgt].add(src)

        hubs = sorted(
            [
                {"module": mod, "imported_by_count": len(importers), "imported_by": sorted(importers)}
                for mod, importers in in_degree.items()
            ],
            key=lambda x: x["imported_by_count"],
            reverse=True,
        )
        # Return top 10
        return {"hub_modules": hubs[:10]}

    def _trace_dependencies(self, graph: dict, module_name: str) -> dict:
        """Trace imports and reverse-imports for a specific module."""
        if module_name not in graph["modules"]:
            return {"error": f"Module '{module_name}' not found in project"}

        # Direct imports
        imports = sorted(graph["edges"].get(module_name, set()))

        # Reverse imports (who imports this module)
        imported_by = sorted(
            src for src, targets in graph["edges"].items()
            if module_name in targets
        )

        return {
            "module": module_name,
            "imports": imports,
            "imported_by": imported_by,
        }
