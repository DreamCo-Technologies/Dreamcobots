"""CSV/JSON schema inference; never emits data row values."""

import csv
import io
import json
from collections import Counter


def kind(value):
    value = str(value).strip()
    if not value:
        return "null"
    if value.lower() in {"true", "false"}:
        return "boolean"
    try:
        int(value)
        return "integer"
    except ValueError:
        pass
    try:
        float(value)
        return "number"
    except ValueError:
        return "string"


def column(name, values):
    counts = Counter(kind(value) for value in values)
    nonnull = sum(count for key, count in counts.items() if key != "null")
    return {
        "name": name,
        "inferred_types": sorted(
            key for key, count in counts.items() if key != "null"
        )
        or ["unknown"],
        "null_count": counts.get("null", 0),
        "non_null_count": nonnull,
        "unique_count": len(
            {value for value in values if str(value).strip()}
        ),
    }


def parse_csv(content):
    reader = csv.DictReader(io.StringIO(content))
    if not reader.fieldnames:
        raise ValueError("CSV header row required")
    rows = list(reader)
    columns = [
        column(name, [row.get(name, "") or "" for row in rows])
        for name in reader.fieldnames
    ]
    keys = [
        item["name"]
        for item in columns
        if item["non_null_count"] == len(rows)
        and item["unique_count"] == len(rows)
    ]
    return {
        "artifact_type": "data",
        "facts": {
            "format": "csv",
            "row_count": len(rows),
            "columns": columns,
            "candidate_keys": keys,
            "source_values_retained": False,
        },
        "warnings": [
            "Candidate keys are heuristic; foreign keys and business meaning require owner confirmation."
        ],
    }


def parse_json_data(content):
    value = json.loads(content)
    rows = value if isinstance(value, list) else [value]
    if not rows or not all(isinstance(row, dict) for row in rows):
        return {
            "artifact_type": "data",
            "facts": {
                "format": "json",
                "top_level_type": type(value).__name__,
                "source_values_retained": False,
            },
            "warnings": [
                "Nested or non-record JSON requires domain-specific schema review."
            ],
        }
    names = sorted(set().union(*(row.keys() for row in rows)))
    columns = [
        column(
            str(name),
            [
                "" if row.get(name) is None else str(row.get(name))
                for row in rows
            ],
        )
        for name in names
    ]
    return {
        "artifact_type": "data",
        "facts": {
            "format": "json",
            "row_count": len(rows),
            "columns": columns,
            "source_values_retained": False,
        },
        "warnings": ["Type inference does not establish primary or foreign keys."],
    }
