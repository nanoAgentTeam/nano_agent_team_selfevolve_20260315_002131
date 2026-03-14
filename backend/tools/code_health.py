"""
CodeHealthAnalyzerTool — AST-based Python code metrics for agents.

Analyzes a Python source file and returns structured metrics:
function count, class count, LOC, average function length,
longest function, cyclomatic complexity estimate, and functions
exceeding configurable thresholds.

Uses only stdlib modules (ast, os, json).
"""

import ast
import json
import os
from typing import Any, Dict

from backend.tools.base import BaseTool


class _ComplexityVisitor(ast.NodeVisitor):
    """Estimate cyclomatic complexity per function/method."""

    BRANCHING_NODES = (
        ast.If, ast.For, ast.While, ast.ExceptHandler,
        ast.With, ast.Assert, ast.BoolOp,
    )

    def __init__(self):
        self.functions: list[dict] = []

    def _visit_func(self, node: ast.AST):
        complexity = 1  # base complexity
        for child in ast.walk(node):
            if isinstance(child, self.BRANCHING_NODES):
                complexity += 1
                if isinstance(child, ast.BoolOp):
                    # each extra boolean operator adds a branch
                    complexity += len(child.values) - 2 if len(child.values) > 2 else 0
        body_lines = (node.end_lineno or node.lineno) - node.lineno + 1
        self.functions.append({
            "name": node.name,
            "lineno": node.lineno,
            "length": body_lines,
            "complexity": complexity,
        })
        self.generic_visit(node)

    def visit_FunctionDef(self, node):
        self._visit_func(node)

    def visit_AsyncFunctionDef(self, node):
        self._visit_func(node)


class CodeHealthAnalyzerTool(BaseTool):
    """Analyze Python source files for code health metrics."""

    @property
    def name(self) -> str:
        return "code_health_analyzer"

    @property
    def description(self) -> str:
        return (
            "Analyze a Python source file and return code health metrics: "
            "function count, class count, lines of code, average function length, "
            "longest function, cyclomatic complexity estimate, and functions "
            "exceeding length/complexity thresholds. "
            "Input: {\"file_path\": \"<absolute path to .py file>\", "
            "\"max_function_length\": 50, \"max_complexity\": 10} "
            "(thresholds are optional)."
        )

    @property
    def parameters_schema(self) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "file_path": {
                    "type": "string",
                    "description": "Absolute path to the Python file to analyze.",
                },
                "max_function_length": {
                    "type": "integer",
                    "description": "Threshold for flagging long functions (default: 50 lines).",
                    "default": 50,
                },
                "max_complexity": {
                    "type": "integer",
                    "description": "Threshold for flagging complex functions (default: 10).",
                    "default": 10,
                },
            },
            "required": ["file_path"],
        }

    def execute(self, **params) -> str:
        file_path = params.get("file_path", "")
        max_length = params.get("max_function_length", 50)
        max_complexity = params.get("max_complexity", 10)

        # Validate path
        if not file_path:
            return json.dumps({"error": "file_path is required"})
        if not file_path.endswith(".py"):
            return json.dumps({"error": f"Not a Python file: {file_path}"})
        if not os.path.isfile(file_path):
            return json.dumps({"error": f"File not found: {file_path}"})

        try:
            with open(file_path, "r", encoding="utf-8") as f:
                source = f.read()
        except (OSError, UnicodeDecodeError) as e:
            return json.dumps({"error": f"Cannot read file: {e}"})

        try:
            tree = ast.parse(source, filename=file_path)
        except SyntaxError as e:
            return json.dumps({"error": f"Syntax error: {e}"})

        # Basic counts
        lines = source.splitlines()
        loc = len(lines)
        non_blank_loc = sum(1 for line in lines if line.strip())
        class_count = sum(1 for node in ast.walk(tree) if isinstance(node, ast.ClassDef))

        # Function-level analysis
        visitor = _ComplexityVisitor()
        visitor.visit(tree)
        functions = visitor.functions
        func_count = len(functions)

        avg_length = round(sum(f["length"] for f in functions) / func_count, 1) if func_count else 0.0
        avg_complexity = round(sum(f["complexity"] for f in functions) / func_count, 1) if func_count else 0.0

        longest = max(functions, key=lambda f: f["length"]) if functions else None
        most_complex = max(functions, key=lambda f: f["complexity"]) if functions else None

        # Threshold violations
        too_long = [f for f in functions if f["length"] > max_length]
        too_complex = [f for f in functions if f["complexity"] > max_complexity]

        result = {
            "file": file_path,
            "loc": loc,
            "non_blank_loc": non_blank_loc,
            "class_count": class_count,
            "function_count": func_count,
            "avg_function_length": avg_length,
            "avg_complexity": avg_complexity,
            "longest_function": longest,
            "most_complex_function": most_complex,
            "functions_exceeding_length": too_long,
            "functions_exceeding_complexity": too_complex,
            "thresholds": {
                "max_function_length": max_length,
                "max_complexity": max_complexity,
            },
        }
        return json.dumps(result, indent=2)
