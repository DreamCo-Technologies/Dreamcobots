"""JSON Schema format checks that never depend on optional packages.

jsonschema skips "date-time" silently unless rfc3339-validator is installed, which
would let a consent grant without a time zone through.
"""

import re
from datetime import datetime

from jsonschema import FormatChecker

RFC3339 = re.compile(
    r"\d{4}-\d{2}-\d{2}[Tt]\d{2}:\d{2}:\d{2}(\.\d+)?([Zz]|[+-]\d{2}:\d{2})"
)


def is_zoned_datetime(value):
    if not isinstance(value, str):
        return True  # The schema's "type" keyword reports wrong types.
    if not RFC3339.fullmatch(value):
        return False
    return datetime.fromisoformat(value.upper()).utcoffset() is not None


def format_checker():
    checker = FormatChecker()
    checker.checks("date-time", raises=ValueError)(is_zoned_datetime)
    return checker
