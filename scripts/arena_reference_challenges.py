"""Bounded deterministic Python reference kernels for the eight spec-only Arena challenges.

These are correctness oracles and local fixtures, not four-language completion evidence.
They do not execute untrusted submissions or authorize model training.
"""
from __future__ import annotations

import ast
import csv
import io
import json
import math
import re
from datetime import datetime
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any


def normalize_event_lines(lines: list[str]) -> dict[str, Any]:
    """Normalize bounded JSONL records using the shared VC-LOG-001 contract."""
    accepted: dict[str, dict[str, Any]] = {}
    malformed: list[dict[str, Any]] = []
    valid_count = 0
    max_safe_number = 9_007_199_254_740_991

    def reject_constant(_value: str) -> None:
        raise ValueError("invalid_json")

    def is_scalar(value: Any) -> bool:
        if value is None or isinstance(value, (str, bool)):
            return True
        if isinstance(value, int):
            return abs(value) <= max_safe_number
        return isinstance(value, float) and math.isfinite(value) and abs(value) <= max_safe_number

    for line_number, line in enumerate(lines, 1):
        if len(line.encode("utf-8")) > 65_536:
            malformed.append({"line": line_number, "error": "line_exceeds_size_limit"})
            continue
        try:
            row = json.loads(line, parse_constant=reject_constant)
        except (json.JSONDecodeError, ValueError, TypeError):
            malformed.append({"line": line_number, "error": "invalid_json"})
            continue
        if not isinstance(row, dict):
            malformed.append({"line": line_number, "error": "record_must_be_object"})
            continue

        normalized: dict[str, Any] = {}
        for key, value in row.items():
            clean_key = str(key).strip(" \t\r\n\v\f")
            if clean_key:
                normalized[clean_key] = value
        if any(not is_scalar(value) for value in normalized.values()):
            malformed.append({"line": line_number, "error": "optional_fields_must_be_scalar"})
            continue

        required = [normalized.get("event_id"), normalized.get("timestamp"), normalized.get("event_type")]
        if any(
            not isinstance(value, str)
            or not value.strip(" \t\r\n\v\f")
            or not value.strip(" \t\r\n\v\f").isascii()
            or any(ord(character) < 0x20 or ord(character) == 0x7f
                   for character in value.strip(" \t\r\n\v\f"))
            for value in required
        ):
            malformed.append({
                "line": line_number,
                "error": "required_fields_must_be_nonempty_ascii_strings",
            })
            continue

        event_id = required[0].strip(" \t\r\n\v\f")
        timestamp = required[1].strip(" \t\r\n\v\f")
        event_type = required[2].strip(" \t\r\n\v\f").lower()
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{6}Z", timestamp):
            malformed.append({"line": line_number, "error": "timestamp_must_be_canonical_utc_microseconds"})
            continue
        try:
            datetime.strptime(timestamp, "%Y-%m-%dT%H:%M:%S.%fZ")
        except ValueError:
            malformed.append({"line": line_number, "error": "timestamp_must_be_canonical_utc_microseconds"})
            continue

        normalized.update({"event_id": event_id, "timestamp": timestamp, "event_type": event_type})
        valid_count += 1
        previous = accepted.get(event_id)
        canonical = json.dumps(normalized, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        previous_canonical = (
            json.dumps(previous, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
            if previous is not None else ""
        )
        # Newest timestamp wins; equal timestamps use content-based ordering so
        # the winner is independent of the input order in every runtime.
        if previous is None or timestamp > previous["timestamp"] or (
            timestamp == previous["timestamp"] and canonical > previous_canonical
        ):
            accepted[event_id] = normalized

    records = sorted(accepted.values(), key=lambda row: (row["timestamp"], row["event_id"]))
    return {
        "records": records,
        "malformed": malformed,
        "duplicate_ids_resolved": valid_count - len(records),
    }


def extract_python_ast_graph(source: str) -> dict[str, Any]:
    """Extract a language-neutral graph from Python source; other languages are not implied."""
    tree = ast.parse(source)
    functions = [
        {"name": node.name, "line": node.lineno, "end_line": node.end_lineno}
        for node in ast.walk(tree) if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    ]
    defined = {row["name"] for row in functions}
    calls: list[dict[str, Any]] = []
    control_flow: list[dict[str, Any]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name):
                target = node.func.id
            elif isinstance(node.func, ast.Attribute):
                target = node.func.attr
            else:
                target = "<dynamic>"
            calls.append({"target": target, "line": node.lineno, "resolved": target in defined})
        elif isinstance(node, (ast.If, ast.For, ast.AsyncFor, ast.While, ast.Try, ast.With)):
            control_flow.append({"kind": type(node).__name__.lower(), "line": node.lineno, "end_line": node.end_lineno})
    functions.sort(key=lambda row: (row["line"], row["name"]))
    calls.sort(key=lambda row: (row["line"], row["target"]))
    control_flow.sort(key=lambda row: (row["line"], row["kind"]))
    return {"language": "python", "functions": functions, "calls": calls,
            "unresolved_calls": [row for row in calls if not row["resolved"]],
            "control_flow": control_flow}


def parse_concatenated_json(chunks: list[bytes], max_buffer_bytes: int = 1_048_576) -> dict[str, Any]:
    """Parse concatenated JSON objects/arrays with chunk-independent byte offsets."""
    buffer = bytearray()
    records: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []
    absolute = 0
    for chunk_index, chunk in enumerate(chunks):
        buffer.extend(chunk)
        if len(buffer) > max_buffer_bytes:
            raise ValueError("maximum parser buffer exceeded")
        while True:
            while buffer and buffer[0] in b" \t\r\n":
                buffer.pop(0)
                absolute += 1
            if not buffer:
                break
            if buffer[0] not in (ord("{"), ord("[")):
                errors.append({"byte_offset": absolute, "error": "expected JSON object or array"})
                buffer.pop(0)
                absolute += 1
                continue
            depth = 0
            in_string = False
            escaped = False
            end = None
            for index, value in enumerate(buffer):
                char = chr(value)
                if in_string:
                    if escaped:
                        escaped = False
                    elif char == "\\":
                        escaped = True
                    elif char == '"':
                        in_string = False
                    continue
                if char == '"':
                    in_string = True
                elif char in "{[":
                    depth += 1
                elif char in "}]":
                    depth -= 1
                    if depth == 0:
                        end = index + 1
                        break
                    if depth < 0:
                        errors.append({"byte_offset": absolute + index, "error": "unbalanced closing delimiter"})
                        end = index + 1
                        break
            if end is None:
                break
            raw = bytes(buffer[:end])
            try:
                value = json.loads(raw.decode("utf-8"))
                records.append({"value": value, "start_byte": absolute, "end_byte": absolute + end})
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                errors.append({"byte_offset": absolute, "error": str(exc)})
            del buffer[:end]
            absolute += end
    if buffer.strip():
        errors.append({"byte_offset": absolute, "error": "truncated JSON record at end of stream"})
    return {"records": records, "errors": errors, "buffered_bytes": len(buffer)}


def lex_source(source: str) -> dict[str, Any]:
    """Tokenize a small C-like subset with nested block comments and UTF-8 byte spans."""
    tokens: list[dict[str, Any]] = []
    diagnostics: list[dict[str, Any]] = []
    operators = ("==", "!=", "<=", ">=", "->", "&&", "||", "++", "--", "+=", "-=", "*=", "/=", "{", "}", "(", ")", "[", "]", ";", ",", ".", ":", "=", "+", "-", "*", "/", "<", ">", "!")
    i = 0
    byte_offset = 0
    while i < len(source):
        start = i
        char = source[i]
        if char.isspace():
            byte_offset += len(char.encode("utf-8")); i += 1; continue
        if source.startswith("//", i):
            end = source.find("\n", i)
            if end < 0: end = len(source)
            byte_offset += len(source[i:end].encode("utf-8")); i = end; continue
        if source.startswith("/*", i):
            depth = 1; i += 2
            while i < len(source) and depth:
                if source.startswith("/*", i): depth += 1; i += 2
                elif source.startswith("*/", i): depth -= 1; i += 2
                else: i += 1
            if depth:
                diagnostics.append({"kind": "unterminated_block_comment", "byte_offset": byte_offset})
            byte_offset += len(source[start:i].encode("utf-8")); continue
        if char in "'\"":
            quote = char; i += 1; escaped = False
            while i < len(source):
                current = source[i]; i += 1
                if escaped: escaped = False
                elif current == "\\": escaped = True
                elif current == quote: break
            else:
                diagnostics.append({"kind": "unterminated_string", "byte_offset": byte_offset})
            lexeme = source[start:i]
            tokens.append({"kind": "string", "lexeme": lexeme, "start_byte": byte_offset,
                           "end_byte": byte_offset + len(lexeme.encode("utf-8"))})
            byte_offset += len(lexeme.encode("utf-8")); continue
        if char.isalpha() or char == "_" or ord(char) >= 128:
            i += 1
            while i < len(source) and (source[i].isalnum() or source[i] == "_" or ord(source[i]) >= 128): i += 1
            lexeme = source[start:i]
            tokens.append({"kind": "identifier", "lexeme": lexeme, "start_byte": byte_offset,
                           "end_byte": byte_offset + len(lexeme.encode("utf-8"))})
            byte_offset += len(lexeme.encode("utf-8")); continue
        if char.isdigit():
            i += 1
            while i < len(source) and (source[i].isalnum() or source[i] in "._"): i += 1
            lexeme = source[start:i]
            tokens.append({"kind": "number", "lexeme": lexeme, "start_byte": byte_offset,
                           "end_byte": byte_offset + len(lexeme.encode("utf-8"))})
            byte_offset += len(lexeme.encode("utf-8")); continue
        operator = next((op for op in operators if source.startswith(op, i)), None)
        if operator:
            i += len(operator)
            tokens.append({"kind": "operator", "lexeme": operator, "start_byte": byte_offset,
                           "end_byte": byte_offset + len(operator.encode("utf-8"))})
            byte_offset += len(operator.encode("utf-8")); continue
        diagnostics.append({"kind": "unexpected_character", "character": char, "byte_offset": byte_offset})
        byte_offset += len(char.encode("utf-8")); i += 1
    return {"tokens": tokens, "diagnostics": diagnostics}


def update_sqlite_fts(db_path: str | Path, documents: list[dict[str, str]],
                      deletions: list[str] | None = None, query: str | None = None) -> dict[str, Any]:
    """Apply idempotent FTS5 upserts/deletes and return stable ranked IDs."""
    with sqlite3.connect(str(db_path)) as conn:
        conn.execute("CREATE VIRTUAL TABLE IF NOT EXISTS docs_fts USING fts5(doc_id UNINDEXED, content)")
        conn.execute("BEGIN")
        for doc_id in deletions or []:
            conn.execute("DELETE FROM docs_fts WHERE doc_id = ?", (doc_id,))
        for row in documents:
            conn.execute("DELETE FROM docs_fts WHERE doc_id = ?", (row["doc_id"],))
            conn.execute("INSERT INTO docs_fts(doc_id, content) VALUES (?, ?)", (row["doc_id"], row["content"]))
        conn.commit()
        count = conn.execute("SELECT COUNT(*) FROM docs_fts").fetchone()[0]
        results = []
        if query:
            results = [{"doc_id": row[0], "rank": float(row[1])} for row in conn.execute(
                "SELECT doc_id, bm25(docs_fts) FROM docs_fts WHERE docs_fts MATCH ? ORDER BY bm25(docs_fts), doc_id",
                (query,),
            )]
        integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
    return {"indexed_count": count, "results": results, "integrity": integrity}


def infer_binary_schema(samples: list[dict[str, Any]], field_values: dict[str, list[Any]]) -> dict[str, Any]:
    """Find offsets/widths/endian that match every labelled sample; retain ambiguity."""
    if not samples or any(len(sample.get("hex", "")) % 2 for sample in samples):
        raise ValueError("samples must contain even-length hexadecimal frames")
    frames = [bytes.fromhex(sample["hex"]) for sample in samples]
    candidates: dict[str, list[dict[str, Any]]] = {}
    for field, expected_values in field_values.items():
        matches = []
        for width in (1, 2, 4):
            if any(len(frame) < width for frame in frames): continue
            max_offset = min(len(frame) for frame in frames) - width
            for offset in range(max_offset + 1):
                for endian in (("big", "little") if width > 1 else ("big",)):
                    actual = [int.from_bytes(frame[offset:offset + width], endian) for frame in frames]
                    if actual == expected_values:
                        matches.append({"offset": offset, "width": width, "endianness": endian, "confidence": 1.0})
        candidates[field] = matches
    return {
        "fields": {name: {"candidates": rows, "status": "unique" if len(rows) == 1 else ("ambiguous" if rows else "unresolved")}
                   for name, rows in candidates.items()},
        "holdout_samples_used": 0,
        "sample_count": len(samples),
    }


def deterministic_map_reduce(events: list[dict[str, Any]], worker_count: int = 1,
                              group_key: str = "group", value_key: str = "value") -> list[dict[str, Any]]:
    if worker_count < 1 or worker_count > 32:
        raise ValueError("worker_count must be between 1 and 32")
    partitions = [events[index::worker_count] for index in range(worker_count)]
    def map_partition(rows: list[dict[str, Any]]) -> dict[str, list[float]]:
        partial: dict[str, list[float]] = {}
        for row in rows:
            key = str(row[group_key])
            partial.setdefault(key, []).append(float(row[value_key]))
        return partial
    with ThreadPoolExecutor(max_workers=worker_count) as pool:
        partials = list(pool.map(map_partition, partitions))
    grouped: dict[str, list[float]] = {}
    for partial in partials:
        for key, values in partial.items():
            grouped.setdefault(key, []).extend(values)
    import math
    return [{"group": key, "count": len(grouped[key]), "sum": math.fsum(sorted(grouped[key]))}
            for key in sorted(grouped)]


def reconstruct_delimited_exports(data: bytes) -> dict[str, Any]:
    """Decode CSV/TSV exports, union drifting columns, and preserve rejected rows."""
    if data.startswith(b"\xef\xbb\xbf"):
        encoding = "utf-8-sig"
    elif data.startswith((b"\xff\xfe", b"\xfe\xff")):
        encoding = "utf-16"
    else:
        try:
            data.decode("utf-8")
            encoding = "utf-8"
        except UnicodeDecodeError:
            encoding = "cp1252"
    text = data.decode(encoding, errors="strict")
    sample = text[:8192]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",\t;|")
        delimiter = dialect.delimiter
    except csv.Error:
        delimiter = "\t" if sample.count("\t") > sample.count(",") else ","
    reader = csv.reader(io.StringIO(text, newline=""), delimiter=delimiter, strict=True)
    try:
        headers = next(reader)
    except StopIteration:
        return {"encoding": encoding, "delimiter": delimiter, "columns": [], "records": [], "rejected": []}
    columns = [header.strip() for header in headers]
    records: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []
    for line_number, values in enumerate(reader, 2):
        if len(values) > len(columns):
            rejected.append({"line": line_number, "reason": "extra_columns", "values": values})
            continue
        row = {name: (values[index].strip() if index < len(values) and values[index].strip() else None)
               for index, name in enumerate(columns)}
        records.append(row)
    return {"encoding": encoding, "delimiter": delimiter, "columns": columns,
            "records": records, "rejected": rejected}
