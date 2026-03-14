"""Unit tests for CodeHealthAnalyzerTool."""

import json
import os
import tempfile

import pytest

from backend.tools.code_health import CodeHealthAnalyzerTool


@pytest.fixture
def tool():
    return CodeHealthAnalyzerTool()


@pytest.fixture
def sample_py_file():
    """Create a temporary Python file with known structure."""
    code = '''\
class Greeter:
    """A simple greeter class."""

    def greet(self, name):
        if name:
            return f"Hello, {name}!"
        else:
            return "Hello, World!"

    def farewell(self, name):
        return f"Goodbye, {name}!"


def add(a, b):
    return a + b


def complex_func(x):
    if x > 10:
        if x > 20:
            return "big"
        elif x > 15:
            return "medium-big"
        else:
            return "medium"
    elif x > 5:
        for i in range(x):
            if i % 2 == 0:
                print(i)
        return "small-medium"
    else:
        return "small"
'''
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".py", delete=False
    ) as f:
        f.write(code)
        path = f.name
    yield path
    os.unlink(path)


@pytest.fixture
def empty_py_file():
    """Create an empty Python file."""
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".py", delete=False
    ) as f:
        f.write("")
        path = f.name
    yield path
    os.unlink(path)


@pytest.fixture
def syntax_error_file():
    """Create a Python file with a syntax error."""
    code = "def broken(\n    return None\n"
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".py", delete=False
    ) as f:
        f.write(code)
        path = f.name
    yield path
    os.unlink(path)


@pytest.fixture
def non_python_file():
    """Create a non-Python file."""
    with tempfile.NamedTemporaryFile(
        mode="w", suffix=".txt", delete=False
    ) as f:
        f.write("This is not Python code.")
        path = f.name
    yield path
    os.unlink(path)


# --- Tool properties ---


class TestToolProperties:
    def test_name(self, tool):
        assert tool.name == "code_health_analyzer"

    def test_description(self, tool):
        desc = tool.description.lower()
        assert "code" in desc or "health" in desc or "metric" in desc
        assert len(tool.description) > 20

    def test_parameters_schema(self, tool):
        schema = tool.parameters_schema
        assert schema["type"] == "object"
        assert "file_path" in schema["properties"]
        assert "file_path" in schema["required"]

    def test_inherits_base_tool(self, tool):
        from backend.tools.base import BaseTool

        assert isinstance(tool, BaseTool)


# --- Metrics on known file ---


class TestMetrics:
    def test_function_count(self, tool, sample_py_file):
        result = json.loads(tool.execute(file_path=sample_py_file))
        # 4 functions: greet, farewell, add, complex_func
        assert result["function_count"] == 4

    def test_class_count(self, tool, sample_py_file):
        result = json.loads(tool.execute(file_path=sample_py_file))
        # 1 class: Greeter
        assert result["class_count"] == 1

    def test_loc(self, tool, sample_py_file):
        result = json.loads(tool.execute(file_path=sample_py_file))
        assert result["loc"] > 0
        assert result["non_blank_loc"] > 0
        assert result["non_blank_loc"] <= result["loc"]

    def test_avg_function_length(self, tool, sample_py_file):
        result = json.loads(tool.execute(file_path=sample_py_file))
        assert result["avg_function_length"] > 0

    def test_longest_function(self, tool, sample_py_file):
        result = json.loads(tool.execute(file_path=sample_py_file))
        longest = result["longest_function"]
        assert longest["name"] == "complex_func"
        assert longest["length"] > 5

    def test_complexity(self, tool, sample_py_file):
        result = json.loads(tool.execute(file_path=sample_py_file))
        # complex_func has multiple if/elif/for branches
        assert result["avg_complexity"] > 1
        most_complex = result["most_complex_function"]
        assert most_complex["name"] == "complex_func"
        assert most_complex["complexity"] > 3

    def test_file_path_in_result(self, tool, sample_py_file):
        result = json.loads(tool.execute(file_path=sample_py_file))
        assert result["file"] == sample_py_file

    def test_functions_exceeding_thresholds(self, tool, sample_py_file):
        result = json.loads(tool.execute(file_path=sample_py_file))
        # Check that threshold lists exist and are lists
        assert isinstance(result["functions_exceeding_length"], list)
        assert isinstance(result["functions_exceeding_complexity"], list)


# --- Empty file ---


class TestEmptyFile:
    def test_empty_file_metrics(self, tool, empty_py_file):
        result = json.loads(tool.execute(file_path=empty_py_file))
        assert result["function_count"] == 0
        assert result["class_count"] == 0
        assert result["avg_function_length"] == 0
        assert result["avg_complexity"] == 0


# --- Error handling ---


class TestErrorHandling:
    def test_nonexistent_file(self, tool):
        result = tool.execute(file_path="/nonexistent/path/foo.py")
        assert "error" in result.lower()

    def test_syntax_error_file(self, tool, syntax_error_file):
        result = tool.execute(file_path=syntax_error_file)
        assert "error" in result.lower()

    def test_non_python_file(self, tool, non_python_file):
        result = tool.execute(file_path=non_python_file)
        # Should either error or return metrics (implementation-dependent)
        parsed = json.loads(result)
        # If it returns an error, check for error key
        if "error" in parsed:
            assert len(parsed["error"]) > 0
        # If it parses successfully (txt might be valid empty Python), that's OK too


# --- Integration: tool is importable and registered ---


class TestIntegration:
    def test_tool_importable(self):
        from backend.tools.code_health import CodeHealthAnalyzerTool

        t = CodeHealthAnalyzerTool()
        assert t.name == "code_health_analyzer"

    def test_registered_in_tool_registry(self):
        """Verify the tool is registered in tool_registry.py."""
        import importlib

        mod = importlib.import_module("backend.llm.tool_registry")
        source_file = mod.__file__
        with open(source_file, "r") as f:
            content = f.read()
        assert "CodeHealthAnalyzerTool" in content
        assert "code_health" in content

    def test_wired_in_main(self):
        """Verify the tool is wired in main.py."""
        main_path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "main.py",
        )
        with open(main_path, "r") as f:
            content = f.read()
        assert "CodeHealthAnalyzerTool" in content

    def test_wired_in_agent_bridge(self):
        """Verify the tool is wired in agent_bridge.py."""
        bridge_path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "src",
            "tui",
            "agent_bridge.py",
        )
        with open(bridge_path, "rb") as f:
            content = f.read().decode("utf-8", errors="replace")
        assert "CodeHealthAnalyzerTool" in content


# --- Self-analysis: run tool on its own source ---


class TestSelfAnalysis:
    def test_analyze_own_source(self, tool):
        """Run the tool on its own source file to verify real-world usage."""
        own_path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "backend",
            "tools",
            "code_health.py",
        )
        result = json.loads(tool.execute(file_path=own_path))
        assert result["function_count"] > 0
        assert result["class_count"] >= 1
        assert result["loc"] > 50
