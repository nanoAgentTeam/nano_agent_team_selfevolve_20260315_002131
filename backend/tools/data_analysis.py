"""
Data Analysis Tool — lets agents inspect and query tabular data files.

Supports CSV, TSV, JSON, and Excel formats via pandas.
Operations: describe, head, query, stats, value_counts, corr.
"""

import os
from backend.tools.base import BaseTool
from backend.llm.decorators import schema_strict_validator


class DataAnalysisTool(BaseTool):
    """Analyse tabular data files (CSV, TSV, JSON, Excel)."""

    SUPPORTED_EXTENSIONS = {".csv", ".tsv", ".json", ".xlsx", ".xls"}
    MAX_RESULT_ROWS = 200

    @property
    def name(self) -> str:
        return "data_analysis"

    @property
    def description(self) -> str:
        return (
            "Analyse tabular data files (CSV, TSV, JSON, Excel). "
            "Operations: describe (summary statistics), head (first N rows), "
            "query (pandas query expression), stats (column statistics), "
            "value_counts (frequency counts for a column), corr (correlation matrix)."
        )

    @property
    def parameters_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "file_path": {
                    "type": "string",
                    "description": "Absolute path to the data file (CSV, TSV, JSON, or Excel).",
                },
                "operation": {
                    "type": "string",
                    "enum": ["describe", "head", "query", "stats", "value_counts", "corr"],
                    "description": "The analysis operation to perform.",
                },
                "column": {
                    "type": "string",
                    "description": "Column name (required for stats and value_counts).",
                },
                "query_expr": {
                    "type": "string",
                    "description": "Pandas query expression (required for query operation).",
                },
                "n_rows": {
                    "type": "integer",
                    "description": "Number of rows to return for head operation (default 5).",
                    "default": 5,
                },
            },
            "required": ["file_path", "operation"],
            "additionalProperties": False,
        }

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _detect_format(file_path: str) -> str:
        """Return the file extension (lowercased) for format dispatch."""
        _, ext = os.path.splitext(file_path)
        return ext.lower()

    @staticmethod
    def _load_dataframe(file_path: str):
        """Load a file into a pandas DataFrame based on its extension."""
        import pandas as pd

        ext = DataAnalysisTool._detect_format(file_path)
        if ext == ".csv":
            return pd.read_csv(file_path)
        elif ext == ".tsv":
            return pd.read_csv(file_path, sep="\t")
        elif ext == ".json":
            return pd.read_json(file_path)
        elif ext in (".xlsx", ".xls"):
            return pd.read_excel(file_path)
        else:
            raise ValueError(
                f"Unsupported file format '{ext}'. "
                f"Supported: {', '.join(sorted(DataAnalysisTool.SUPPORTED_EXTENSIONS))}"
            )

    @staticmethod
    def _truncate(text: str, max_lines: int = 200) -> str:
        """Truncate output to *max_lines* to keep responses manageable."""
        lines = text.splitlines()
        if len(lines) <= max_lines:
            return text
        return "\n".join(lines[:max_lines]) + f"\n... (truncated, {len(lines)} total lines)"

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    @schema_strict_validator
    def execute(self, **params) -> str:
        file_path: str = params["file_path"]
        operation: str = params["operation"]
        column: str | None = params.get("column")
        query_expr: str | None = params.get("query_expr")
        n_rows: int = params.get("n_rows", 5)

        # --- Validate file ---
        if not os.path.isfile(file_path):
            return f"Error: file not found — {file_path}"

        ext = self._detect_format(file_path)
        if ext not in self.SUPPORTED_EXTENSIONS:
            return (
                f"Error: unsupported format '{ext}'. "
                f"Supported: {', '.join(sorted(self.SUPPORTED_EXTENSIONS))}"
            )

        try:
            df = self._load_dataframe(file_path)
        except Exception as exc:
            return f"Error loading file: {exc}"

        # --- Dispatch operation ---
        try:
            if operation == "describe":
                return self._truncate(df.describe(include="all").to_string())

            elif operation == "head":
                return self._truncate(df.head(n_rows).to_string())

            elif operation == "query":
                if not query_expr:
                    return "Error: 'query_expr' parameter is required for the query operation."
                result = df.query(query_expr)
                if result.empty:
                    return "Query returned no rows."
                return self._truncate(result.head(self.MAX_RESULT_ROWS).to_string())

            elif operation == "stats":
                if not column:
                    return "Error: 'column' parameter is required for the stats operation."
                if column not in df.columns:
                    return f"Error: column '{column}' not found. Available: {', '.join(df.columns)}"
                return df[column].describe().to_string()

            elif operation == "value_counts":
                if not column:
                    return "Error: 'column' parameter is required for the value_counts operation."
                if column not in df.columns:
                    return f"Error: column '{column}' not found. Available: {', '.join(df.columns)}"
                return self._truncate(df[column].value_counts().to_string())

            elif operation == "corr":
                numeric = df.select_dtypes(include="number")
                if numeric.empty:
                    return "No numeric columns found for correlation."
                return self._truncate(numeric.corr().to_string())

            else:
                return (
                    f"Error: unknown operation '{operation}'. "
                    "Valid: describe, head, query, stats, value_counts, corr."
                )

        except Exception as exc:
            return f"Error during '{operation}': {exc}"
