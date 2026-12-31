import json
import shutil
import subprocess

import pytest

from reverse_engineer import deep
from reverse_engineer.__main__ import main

pytest.importorskip("capstone")
if not shutil.which("gcc"):
    pytest.skip("gcc is needed to build the sample program", allow_module_level=True)

OK = {"authorized": True, "target_kind": "user_owned"}
CODE = """#include <stdio.h>
#include <string.h>
int score(int hits, int combo) { if (combo > 5) return hits * 3 + 1; return hits * combo; }
int check(const char *n) { puts("checking the player name"); return strcmp(n, "iran"); }
int main(int c, char **v) { printf("score is %d", score(c, 7)); return check(v[0]); }
"""


@pytest.fixture(scope="module")
def programs(tmp_path_factory):
    folder = tmp_path_factory.mktemp("programs")

    def build(name, code):
        source = folder / f"{name}.c"
        source.write_text(code)
        subprocess.run(
            ["gcc", "-O0", "-o", str(folder / name), str(source)], check=True
        )
        return folder / name

    new = CODE.replace("hits * 3 + 1", "hits * 4 + hits + 2").replace(
        "int main", "int bonus(int x) { return x * 9; }\nint main"
    )
    return build("old", CODE), build("new", new)


def test_functions_callers_words_and_system_calls(programs):
    report = deep.functions(programs[0], OK)
    rows = {row["name"]: row for row in report["functions"]}
    assert {"check", "score"} <= set(rows["main"]["calls"])
    assert rows["score"]["called_by"] == ["main"]
    assert "strcmp" in rows["check"]["uses"]
    assert "checking the player name" in rows["check"]["text"]
    assert report["executed"] is False


def test_listing_names_calls_and_words(programs):
    lines = "\n".join(deep.listing(programs[0], "check", OK)["lines"])
    assert "; strcmp" in lines
    assert "; checking the player name" in lines
    with pytest.raises(ValueError, match="no function called"):
        deep.listing(programs[0], "missing", OK)


def test_compare_finds_only_the_real_changes(programs):
    found = deep.compare(*programs, OK)
    assert found["added"] == ["bonus"]
    assert found["removed"] == []
    assert list(found["changed"]) == ["score"]


def test_permission_comes_first_and_damage_is_reported(programs, tmp_path):
    with pytest.raises(PermissionError):
        deep.functions(programs[0], {})
    body = bytearray(programs[0].read_bytes())
    for cut in (20, 70, 600, len(body) // 2):
        broken = tmp_path / "broken"
        broken.write_bytes(body[:cut])
        with pytest.raises(ValueError):
            deep.functions(broken, OK)


def test_decompile_says_what_is_missing(programs, monkeypatch):
    monkeypatch.delenv("GHIDRA_INSTALL_DIR", raising=False)
    with pytest.raises(RuntimeError, match="needs Ghidra"):
        deep.decompile(programs[0], "main", OK)


def test_command_line(programs, capsys):
    assert main([str(programs[0]), "--functions", "--i-am-allowed", "user_owned"]) == 0
    assert (
        json.loads(capsys.readouterr().out)["report"]["schema"]
        == "dreamco.functions.v1"
    )
    assert main([str(programs[0]), "--functions"]) == 1
