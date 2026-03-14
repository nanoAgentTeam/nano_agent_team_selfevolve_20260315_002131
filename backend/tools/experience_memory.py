"""ExperienceMemoryTool — persistent agent memory for cross-session learning.

Allows agents to save structured lessons from their experiences and retrieve
them later via keyword search or chronological listing. Entries are stored
as JSON Lines in a configurable file for durability across sessions.
"""

import json
import os
import uuid
from datetime import datetime, timezone

from backend.llm.decorators import schema_strict_validator
from backend.tools.base import BaseTool


class ExperienceMemoryTool(BaseTool):
    """Tool for saving and retrieving structured experience lessons."""

    def __init__(self, memory_file: str | None = None):
        self._memory_file = memory_file or os.path.join(
            os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
            "experience_memory.jsonl",
        )

    @property
    def memory_file(self) -> str:
        return self._memory_file

    @property
    def name(self) -> str:
        return "experience_memory"

    @property
    def description(self) -> str:
        return (
            "Persistent memory for agent experiences. Save structured lessons "
            "(task_type, problem, approach, outcome, lesson) and retrieve them "
            "via keyword search or chronological listing. Enables cross-session learning."
        )

    @property
    def parameters_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "operation": {
                    "type": "string",
                    "enum": ["save", "search", "list"],
                    "description": "Operation to perform: save a lesson, search by keyword, or list recent lessons.",
                },
                "task_type": {
                    "type": "string",
                    "description": "(save) Category of the task, e.g. 'debugging', 'feature', 'refactor'.",
                },
                "problem": {
                    "type": "string",
                    "description": "(save) Description of the problem encountered.",
                },
                "approach": {
                    "type": "string",
                    "description": "(save) The approach or solution attempted.",
                },
                "outcome": {
                    "type": "string",
                    "description": "(save) Result: 'success', 'partial', or 'failure'.",
                },
                "lesson": {
                    "type": "string",
                    "description": "(save) The key takeaway or lesson learned.",
                },
                "query": {
                    "type": "string",
                    "description": "(search) Keyword(s) to search across all stored lessons.",
                },
                "max_results": {
                    "type": "integer",
                    "description": "(search) Maximum number of results to return. Default: 5.",
                },
                "limit": {
                    "type": "integer",
                    "description": "(list) Number of recent lessons to return. Default: 10.",
                },
            },
            "required": ["operation"],
        }

    @schema_strict_validator
    def execute(self, **kwargs) -> str:
        operation = kwargs.get("operation", "")
        try:
            if operation == "save":
                return self._save(kwargs)
            elif operation == "search":
                return self._search(kwargs)
            elif operation == "list":
                return self._list(kwargs)
            else:
                return f"Error: Unknown operation '{operation}'. Use 'save', 'search', or 'list'."
        except Exception as e:
            return f"Error: ExperienceMemoryTool — {str(e)}"

    def _save(self, kwargs: dict) -> str:
        entry = {
            "id": str(uuid.uuid4()),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "task_type": kwargs.get("task_type", ""),
            "problem": kwargs.get("problem", ""),
            "approach": kwargs.get("approach", ""),
            "outcome": kwargs.get("outcome", ""),
            "lesson": kwargs.get("lesson", ""),
        }
        parent_dir = os.path.dirname(self._memory_file)
        if parent_dir:
            os.makedirs(parent_dir, exist_ok=True)
        with open(self._memory_file, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        return f"Lesson saved with id={entry['id']}"

    def _search(self, kwargs: dict) -> str:
        query = kwargs.get("query", "").lower()
        max_results = int(kwargs.get("max_results", 5))
        entries = self._load_entries()
        if not entries:
            return "No lessons stored yet."

        matches = []
        for entry in entries:
            searchable = " ".join(
                str(entry.get(f, ""))
                for f in ("task_type", "problem", "approach", "outcome", "lesson")
            ).lower()
            if query in searchable:
                matches.append(entry)

        if not matches:
            return f"No lessons matching '{kwargs.get('query', '')}'."

        matches = matches[-max_results:]  # take most recent matches
        return json.dumps(matches, indent=2, ensure_ascii=False)

    def _list(self, kwargs: dict) -> str:
        limit = int(kwargs.get("limit", 10))
        entries = self._load_entries()
        if not entries:
            return "No lessons stored yet."

        recent = entries[-limit:]
        recent.reverse()  # most recent first
        return json.dumps(recent, indent=2, ensure_ascii=False)

    def _load_entries(self) -> list[dict]:
        """Load all valid entries from the JSONL file, skipping malformed lines."""
        if not os.path.exists(self._memory_file):
            return []
        entries = []
        with open(self._memory_file, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    entries.append(json.loads(line))
                except json.JSONDecodeError:
                    continue  # skip malformed lines
        return entries
