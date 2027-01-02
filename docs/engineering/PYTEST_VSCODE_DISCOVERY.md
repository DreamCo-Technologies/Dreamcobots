# Pytest discovery: VS Code and command-line parity

## Why the VS Code error is misleading

The Python extension launches pytest in a separate discovery process. An exit
code of 3 is a pytest internal/configuration error, not proof that the VS Code
Test Explorer itself is broken. The terminal can succeed while discovery fails
if the interpreter, working directory, environment variables, arguments,
plugins, or pytest configuration differ.

The legacy traceback mentioning
`ms-python.python-2019.4.11987` is from a very old Python extension. Do not
copy its deprecated `python.pythonPath` setting into a current workspace.
Select the project's interpreter with **Python: Select Interpreter** instead.

## Repository defaults

- `pytest.ini` sets conventional Python test names without restricting discovery to one folder; nested division and study-pack suites remain discoverable from the repository root.
- `.vscode/settings.json` enables pytest only, uses the workspace root as the
  working directory, and disables pytest's cache plugin for discovery.
- The selected VS Code interpreter is authoritative. Install pytest and the
  project's declared test dependencies into that same environment.
- Do not add `--cov`, `--cov-report`, HTML report destinations, or other
  coverage/reporting plugins to discovery arguments. Run coverage separately
  in CI or a dedicated test command.
- Do not pin a developer-specific `.venv` executable in shared settings.
- Do not add `media_studio/tests/__init__.py` or alter import paths blindly. Package layout
  differs; first use collection output to identify the actual import failure.

## First-line diagnosis

From the repository root, with the intended virtual environment activated:

```bash
python -m pytest --version
python -m pytest --collect-only -q -p no:cacheprovider --rootdir=. tests
python tools/pytest_discovery_preflight.py
```

On Windows PowerShell, the same commands work with the selected interpreter.
If the command reports a missing dependency, install the repository's declared
development/test requirements into that interpreter; do not install random
packages until the traceback identifies what is missing.

## Failure interpretation

| Result | Meaning | Correct next action |
|---|---|---|
| `COLLECTION_OK` | pytest can import and collect the suite | Make VS Code use this exact interpreter and workspace root; refresh discovery |
| `NO_TESTS_COLLECTED` | The target path/pattern found no tests | Check `testpaths`, file names, and the workspace folder opened in VS Code |
| `IMPORT_OR_DEPENDENCY_ERROR` | A test or conftest import failed | Fix the first traceback/import or install the declared dependency in the selected environment |
| `INVALID_PYTEST_ARGUMENTS_OR_PLUGIN_CONFIGURATION` | An option/plugin is unavailable or invalid | Remove unsupported discovery options; verify the relevant plugin is installed only if required |
| `TEST_COLLECTION_ERROR` | Syntax or collection-time code failed | Fix the first collection error; inspect conftest hooks and import-time side effects |
| `PYTEST_INTERNAL_OR_CONFIGURATION_ERROR` | pytest/config/plugin failure remains | Compare interpreter, pytest version, cwd, environment, and loaded plugins |

## VS Code recovery sequence

1. Open the repository root (not a nested source or tests folder).
2. Run **Python: Select Interpreter** and select the same environment used by
   the successful terminal command.
3. Run **Python: Configure Tests**, choose pytest, and choose `tests`.
4. Run **Test: Refresh Tests**.
5. Open **View → Output**, select **Python** or **Python Test Log**, and inspect
   the full pytest output. Resolve the first error, not just the final adapter
   exit code.
6. If terminal collection succeeds but VS Code still fails, compare the
   interpreter path, working directory, environment file, pytest version, and
   discovery arguments shown in the output log.
7. Update the Microsoft Python and Python Debugger extensions if the legacy
   2019 adapter is still installed. Restart VS Code after extension updates.

## Common traps

- A circular import, missing dependency, syntax error, or import-time side
  effect in any imported test module or `conftest.py`.
- A different interpreter in VS Code than in the terminal.
- A nested workspace root or incorrect `python.testing.cwd`.
- Invalid `addopts` in pytest configuration or a plugin that is missing from
  the VS Code interpreter.
- Coverage options such as `--cov` without pytest-cov installed. Keep coverage
  out of discovery so Test Explorer can enumerate tests reliably.
- Tests whose parameter IDs change randomly between collection and execution.
  Keep parametrization deterministic.
- Missing dependencies in the selected virtual environment.
- Stale `.pytest_cache` or `__pycache__` can occasionally confuse a local
  environment, but cache deletion is a last resort, not the primary fix.

## Safety and truthfulness

The preflight is read-only except for an explicitly requested JSON report.
It does not install dependencies, delete caches, change source imports, or
silence collection errors. A successful collection is not a passing test run;
run the tests after discovery succeeds. Never mark a division or repository
production-ready solely because pytest discovered its tests.

## Implementation references

Closest existing implementation files by name/topic match (verify behaviour before relying on them):
- [tools/pytest_discovery_preflight.py](tools/pytest_discovery_preflight.py)

## Test references

Existing tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):
- [tests/test_pytest_discovery_preflight.py](tests/test_pytest_discovery_preflight.py)
