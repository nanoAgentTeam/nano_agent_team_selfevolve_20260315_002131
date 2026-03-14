"""Tests for ExperienceMemoryTool — persistent agent memory for cross-session learning."""

import json
import os
import pytest

from backend.tools.experience_memory import ExperienceMemoryTool
from backend.tools.base import BaseTool


@pytest.fixture
def tool(tmp_path):
    """Create an ExperienceMemoryTool with a temp file path."""
    memory_file = str(tmp_path / "test_memory.jsonl")
    return ExperienceMemoryTool(memory_file=memory_file)


@pytest.fixture
def populated_tool(tool):
    """Create a tool with some pre-saved entries."""
    entries = [
        {
            "task_type": "debugging",
            "problem": "Import cycle between modules A and B",
            "approach": "Moved shared types to a common module",
            "outcome": "success",
            "lesson": "Break circular imports by extracting shared interfaces",
        },
        {
            "task_type": "feature",
            "problem": "Need to parse CSV files with mixed encodings",
            "approach": "Used chardet to detect encoding before parsing",
            "outcome": "success",
            "lesson": "Always detect encoding before reading text files",
        },
        {
            "task_type": "debugging",
            "problem": "Race condition in concurrent file writes",
            "approach": "Added file locking with fcntl",
            "outcome": "partial",
            "lesson": "File locking is OS-dependent; use portalocker for cross-platform",
        },
    ]
    for entry in entries:
        tool.execute(operation="save", **entry)
    return tool


class TestInheritance:
    """Verify ExperienceMemoryTool follows the BaseTool pattern."""

    def test_inherits_base_tool(self):
        assert issubclass(ExperienceMemoryTool, BaseTool)

    def test_has_name_property(self, tool):
        assert isinstance(tool.name, str)
        assert len(tool.name) > 0

    def test_has_description_property(self, tool):
        assert isinstance(tool.description, str)
        assert len(tool.description) > 0

    def test_has_parameters_schema(self, tool):
        schema = tool.parameters_schema
        assert isinstance(schema, dict)
        assert "type" in schema
        assert "properties" in schema
        assert "operation" in schema["properties"]

    def test_has_execute_method(self, tool):
        assert callable(getattr(tool, "execute", None))


class TestSaveOperation:
    """Test the save operation."""

    def test_save_creates_file(self, tool):
        result = tool.execute(operation="save", task_type="debugging",
                              problem="Test problem", approach="Test approach",
                              outcome="success", lesson="Test lesson")
        assert isinstance(result, str)
        assert os.path.exists(tool.memory_file)

    def test_save_writes_valid_jsonl(self, tool):
        tool.execute(operation="save", task_type="feature",
                     problem="Need caching", approach="Added LRU cache",
                     outcome="success", lesson="LRU cache works well for repeated lookups")
        with open(tool.memory_file, "r") as f:
            entry = json.loads(f.readline().strip())
        assert entry["task_type"] == "feature"
        assert entry["problem"] == "Need caching"
        assert entry["approach"] == "Added LRU cache"
        assert entry["outcome"] == "success"
        assert entry["lesson"] == "LRU cache works well for repeated lookups"

    def test_save_includes_timestamp_and_id(self, tool):
        tool.execute(operation="save", task_type="debugging",
                     problem="p", approach="a", outcome="success", lesson="l")
        with open(tool.memory_file, "r") as f:
            entry = json.loads(f.readline())
        assert "timestamp" in entry
        assert "id" in entry
        assert isinstance(entry["id"], str)
        assert len(entry["id"]) > 0

    def test_save_appends_multiple_entries(self, tool):
        for i in range(3):
            tool.execute(operation="save", task_type="test",
                         problem=f"Problem {i}", approach=f"Approach {i}",
                         outcome="success", lesson=f"Lesson {i}")
        with open(tool.memory_file, "r") as f:
            lines = [l.strip() for l in f.readlines() if l.strip()]
        assert len(lines) == 3

    def test_save_returns_confirmation(self, tool):
        result = tool.execute(operation="save", task_type="debugging",
                              problem="p", approach="a", outcome="success", lesson="l")
        assert "saved" in result.lower() or "id" in result.lower()

    def test_save_unique_ids(self, tool):
        for i in range(5):
            tool.execute(operation="save", task_type="test",
                         problem=f"p{i}", approach=f"a{i}",
                         outcome="success", lesson=f"l{i}")
        ids = []
        with open(tool.memory_file, "r") as f:
            for line in f:
                entry = json.loads(line.strip())
                ids.append(entry["id"])
        assert len(set(ids)) == 5, "All IDs should be unique"


class TestSearchOperation:
    """Test the search operation."""

    def test_search_finds_by_keyword(self, populated_tool):
        result = populated_tool.execute(operation="search", query="circular imports")
        assert "circular" in result.lower() or "import" in result.lower()

    def test_search_returns_matches(self, populated_tool):
        result = populated_tool.execute(operation="search", query="encoding")
        assert "encoding" in result.lower()

    def test_search_no_matches(self, populated_tool):
        result = populated_tool.execute(operation="search", query="xyznonexistent")
        output_lower = result.lower()
        assert "no" in output_lower or "0" in output_lower or "empty" in output_lower

    def test_search_empty_file(self, tool):
        result = tool.execute(operation="search", query="anything")
        assert isinstance(result, str)

    def test_search_respects_max_results(self, tool):
        for i in range(10):
            tool.execute(operation="save", task_type="test",
                         problem=f"test problem {i}", approach=f"test approach {i}",
                         outcome="success", lesson=f"test lesson {i}")
        result = tool.execute(operation="search", query="test", max_results=3)
        parsed = json.loads(result)
        assert isinstance(parsed, list)
        assert len(parsed) <= 3

    def test_search_across_all_fields(self, populated_tool):
        # Search by task_type
        result = populated_tool.execute(operation="search", query="debugging")
        assert "debugging" in result.lower() or "import" in result.lower()
        # Search by approach
        result2 = populated_tool.execute(operation="search", query="chardet")
        assert "chardet" in result2.lower()


class TestListOperation:
    """Test the list operation."""

    def test_list_returns_entries(self, populated_tool):
        result = populated_tool.execute(operation="list")
        assert len(result) > 0

    def test_list_empty_file(self, tool):
        result = tool.execute(operation="list")
        assert isinstance(result, str)

    def test_list_respects_limit(self, tool):
        for i in range(10):
            tool.execute(operation="save", task_type="test",
                         problem=f"Problem {i}", approach=f"Approach {i}",
                         outcome="success", lesson=f"Lesson {i}")
        result = tool.execute(operation="list", limit=3)
        parsed = json.loads(result)
        assert isinstance(parsed, list)
        assert len(parsed) == 3

    def test_list_returns_most_recent_first(self, tool):
        for i in range(5):
            tool.execute(operation="save", task_type="test",
                         problem=f"Problem {i}", approach=f"Approach {i}",
                         outcome="success", lesson=f"Lesson {i}")
        result = tool.execute(operation="list", limit=2)
        assert "Problem 4" in result


class TestEdgeCases:
    """Test edge cases and error handling."""

    def test_invalid_operation(self, tool):
        result = tool.execute(operation="invalid_op")
        assert "error" in result.lower() or "unknown" in result.lower()

    def test_save_missing_fields(self, tool):
        result = tool.execute(operation="save", task_type="test")
        assert isinstance(result, str)

    def test_malformed_jsonl_lines_skipped(self, tool):
        with open(tool.memory_file, "w") as f:
            f.write("not valid json\n")
            f.write(json.dumps({
                "id": "test-1", "timestamp": "2025-01-01T00:00:00",
                "task_type": "test", "problem": "valid entry",
                "approach": "a", "outcome": "success", "lesson": "l",
            }) + "\n")
            f.write("{broken json\n")
        result = tool.execute(operation="list")
        assert "valid entry" in result

    def test_file_not_exists_on_search(self, tmp_path):
        nonexistent = str(tmp_path / "nonexistent.jsonl")
        t = ExperienceMemoryTool(memory_file=nonexistent)
        result = t.execute(operation="search", query="test")
        assert isinstance(result, str)

    def test_file_not_exists_on_list(self, tmp_path):
        nonexistent = str(tmp_path / "nonexistent.jsonl")
        t = ExperienceMemoryTool(memory_file=nonexistent)
        result = t.execute(operation="list")
        assert isinstance(result, str)


class TestRegistration:
    """Test tool registration in the registry."""

    def test_tool_importable_from_module(self):
        """Verify ExperienceMemoryTool is imported in tool_registry module."""
        import backend.llm.tool_registry as tr
        assert hasattr(tr, "ExperienceMemoryTool")

    def test_tool_registered_in_bootstrap(self):
        """Verify 'experience_memory' appears in bootstrap_llm registration."""
        import inspect
        import backend.llm.tool_registry as tr
        source = inspect.getsource(tr.bootstrap_llm)
        assert "experience_memory" in source
        assert "ExperienceMemoryTool" in source
