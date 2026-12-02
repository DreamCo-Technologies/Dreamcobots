"""Shared builder adapter for the canonical Markdown capability compiler.

Delegates to one implementation in tools/ rather than creating a second parser
or capability registry.
"""
from tools.markdown_capability_compiler import (
    CompileError, compile_repository, discover_markdown, extract_specs,
    load_registry, validate_spec,
)

__all__ = [
    "CompileError", "compile_repository", "discover_markdown",
    "extract_specs", "load_registry", "validate_spec",
]
