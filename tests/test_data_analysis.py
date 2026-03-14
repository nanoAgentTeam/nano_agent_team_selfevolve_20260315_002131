"""Unit tests for DataAnalysisTool."""

import json
import os
import tempfile

import pytest

from backend.tools.data_analysis import DataAnalysisTool


@pytest.fixture
def tool():
    return DataAnalysisTool()


@pytest.fixture
def csv_file():
    """Create a temporary CSV file with sample data."""
    data = "name,age,score\nAlice,30,85.5\nBob,25,92.0\nCharlie,35,78.3\nDiana,28,95.1\nEve,32,88.7\n"
    with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False) as f:
        f.write(data)
        path = f.name
    yield path
    os.unlink(path)


@pytest.fixture
def json_file():
    """Create a temporary JSON file with sample data."""
    data = [
        {"name": "Alice", "age": 30, "score": 85.5},
        {"name": "Bob", "age": 25, "score": 92.0},
        {"name": "Charlie", "age": 35, "score": 78.3},
    ]
    with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
        json.dump(data, f)
        path = f.name
    yield path
    os.unlink(path)


@pytest.fixture
def tsv_file():
    """Create a temporary TSV file with sample data."""
    data = "name\tage\tscore\nAlice\t30\t85.5\nBob\t25\t92.0\n"
    with tempfile.NamedTemporaryFile(mode="w", suffix=".tsv", delete=False) as f:
        f.write(data)
        path = f.name
    yield path
    os.unlink(path)


# --- Tool properties ---

class TestToolProperties:
    def test_name(self, tool):
        assert tool.name == "data_analysis"

    def test_description(self, tool):
        assert "data" in tool.description.lower()
        assert len(tool.description) > 20

    def test_parameters_schema(self, tool):
        schema = tool.parameters_schema
        assert schema["type"] == "object"
        assert "file_path" in schema["properties"]
        assert "operation" in schema["properties"]
        assert "file_path" in schema["required"]
        assert "operation" in schema["required"]


# --- Describe operation ---

class TestDescribe:
    def test_describe_csv(self, tool, csv_file):
        result = tool.execute(file_path=csv_file, operation="describe")
        assert "age" in result
        assert "score" in result
        # Should contain statistical summary info
        assert "mean" in result.lower() or "count" in result.lower()

    def test_describe_json(self, tool, json_file):
        result = tool.execute(file_path=json_file, operation="describe")
        assert "age" in result
        assert "score" in result


# --- Head operation ---

class TestHead:
    def test_head_default(self, tool, csv_file):
        result = tool.execute(file_path=csv_file, operation="head")
        assert "Alice" in result
        assert "Bob" in result

    def test_head_n_rows(self, tool, csv_file):
        result = tool.execute(file_path=csv_file, operation="head", n_rows=2)
        assert "Alice" in result
        assert "Bob" in result

    def test_head_json(self, tool, json_file):
        result = tool.execute(file_path=json_file, operation="head", n_rows=1)
        assert "Alice" in result


# --- Query operation ---

class TestQuery:
    def test_query_filter(self, tool, csv_file):
        result = tool.execute(
            file_path=csv_file, operation="query", query_expr="age > 30"
        )
        assert "Charlie" in result
        assert "Eve" in result
        # Alice (30) should NOT be in results (> not >=)
        assert "Bob" not in result

    def test_query_missing_expr(self, tool, csv_file):
        result = tool.execute(file_path=csv_file, operation="query")
        assert "error" in result.lower() or "required" in result.lower()

    def test_query_bad_expr(self, tool, csv_file):
        result = tool.execute(
            file_path=csv_file, operation="query", query_expr="nonexistent_col > 5"
        )
        assert "error" in result.lower()


# --- Stats operation ---

class TestStats:
    def test_stats_column(self, tool, csv_file):
        result = tool.execute(file_path=csv_file, operation="stats", column="age")
        assert "mean" in result.lower() or "30" in result

    def test_stats_missing_column(self, tool, csv_file):
        result = tool.execute(file_path=csv_file, operation="stats")
        assert "error" in result.lower() or "required" in result.lower()

    def test_stats_nonexistent_column(self, tool, csv_file):
        result = tool.execute(
            file_path=csv_file, operation="stats", column="nonexistent"
        )
        assert "error" in result.lower() or "not found" in result.lower()


# --- Value counts operation ---

class TestValueCounts:
    def test_value_counts(self, tool, csv_file):
        result = tool.execute(
            file_path=csv_file, operation="value_counts", column="name"
        )
        assert "Alice" in result

    def test_value_counts_missing_column(self, tool, csv_file):
        result = tool.execute(file_path=csv_file, operation="value_counts")
        assert "error" in result.lower() or "required" in result.lower()


# --- Corr operation ---

class TestCorr:
    def test_corr(self, tool, csv_file):
        result = tool.execute(file_path=csv_file, operation="corr")
        assert "age" in result
        assert "score" in result

    def test_corr_json(self, tool, json_file):
        result = tool.execute(file_path=json_file, operation="corr")
        assert "age" in result


# --- Error handling ---

class TestErrorHandling:
    def test_missing_file(self, tool):
        result = tool.execute(file_path="/nonexistent/file.csv", operation="describe")
        assert "error" in result.lower()

    def test_invalid_operation(self, tool, csv_file):
        result = tool.execute(file_path=csv_file, operation="invalid_op")
        assert "error" in result.lower() or "unknown" in result.lower()


# --- File format detection ---

class TestFileFormats:
    def test_csv_format(self, tool, csv_file):
        result = tool.execute(file_path=csv_file, operation="head", n_rows=1)
        assert "Alice" in result

    def test_tsv_format(self, tool, tsv_file):
        result = tool.execute(file_path=tsv_file, operation="head", n_rows=1)
        assert "Alice" in result

    def test_json_format(self, tool, json_file):
        result = tool.execute(file_path=json_file, operation="head", n_rows=1)
        assert "Alice" in result
