"""DreamCo's own reader, checked against files we make and the compiler's own tools."""

import json
import os
import sqlite3
import struct
import subprocess
import zipfile

import pytest

from reverse_engineer import native
from reverse_engineer.__main__ import main

MINE = {"authorized": True, "target_kind": "user_owned"}


@pytest.fixture
def program(tmp_path):
    (tmp_path / "a.c").write_text(
        "#include <stdio.h>\n#include <math.h>\nint dream_add(int a,int b){return a+b;}\n"
        'int main(int c,char**v){printf("dreamco says %f password=hunter2\\n",sqrt(c));return dream_add(c,-1);}\n'
    )
    subprocess.run(
        [
            "gcc",
            "-O0",
            "-fPIE",
            "-pie",
            "-Wl,-z,relro,-z,now",
            "a.c",
            "-o",
            "app",
            "-lm",
        ],
        cwd=tmp_path,
        check=True,
    )
    subprocess.run(
        ["gcc", "-no-pie", "-Wl,-z,norelro,-z,execstack", "a.c", "-o", "weak", "-lm"],
        cwd=tmp_path,
        check=True,
        stderr=subprocess.DEVNULL,
    )
    subprocess.run(
        ["gcc", "-shared", "-fPIC", "a.c", "-o", "lib.so", "-lm"],
        cwd=tmp_path,
        check=True,
    )
    return tmp_path


def go_build(folder, system):
    (folder / "go.mod").write_text("module dream.test/x\ngo 1.21\n")
    (folder / "main.go").write_text(
        'package main\nimport "fmt"\nfunc main(){fmt.Println("hi")}\n'
    )
    subprocess.run(
        ["go", "build", "-o", system, "."],
        cwd=folder,
        check=True,
        env={**os.environ, "GOOS": system, "GOARCH": "amd64", "CGO_ENABLED": "0"},
    )
    return folder / system


def test_permission_is_required(tmp_path):
    (tmp_path / "x").write_bytes(b"x")
    for permission in (None, {}, {"authorized": True, "target_kind": "stolen"}):
        with pytest.raises(PermissionError):
            native.inspect(tmp_path / "x", permission)


def test_linux_program(program):
    good, weak, lib = (
        native.inspect(program / name, MINE) for name in ("app", "weak", "lib.so")
    )
    assert good["libraries"] == ["libm.so.6", "libc.so.6"]
    assert good["protections"] | {"stack_canary_seen": None} == {
        "position_independent": True,
        "no_execute_stack": True,
        "read_only_relocations": "full",
        "stack_canary_seen": None,
    }
    assert weak["protections"] | {"stack_canary_seen": None} == {
        "position_independent": False,
        "no_execute_stack": False,
        "read_only_relocations": False,
        "stack_canary_seen": None,
    }
    assert "dream_add" in lib["exports"] and "sqrt" in lib["imports"]
    assert (
        "hunter2" not in json.dumps(good)
        and native.inspect(program / "app", MINE, "dreamco says")["text"]
    )


def test_windows_and_mac_programs(tmp_path):
    windows, mac = (
        native.inspect(go_build(tmp_path, "windows"), MINE),
        native.inspect(go_build(tmp_path, "darwin"), MINE),
    )
    assert (windows["format"], windows["architecture"]) == ("pe", "x86-64")
    assert [n.lower() for n in windows["libraries"]] == [
        "kernel32.dll"
    ] and "WriteFile" in windows["imports"]
    assert (mac["format"], mac["architecture"]) == ("mach-o", "x86-64")
    assert "/usr/lib/libSystem.B.dylib" in mac["libraries"]


def test_data_files(tmp_path):
    db = sqlite3.connect(tmp_path / "shop.db")
    db.execute("create table orders(id integer primary key, total real)")
    db.execute("insert into orders values(1, 987654)")
    db.commit()
    db.close()
    report = native.inspect(tmp_path / "shop.db", MINE)
    assert (
        native.answer(report, "what tables are in it?") == "Tables: orders (id, total)."
    )
    head = json.dumps(
        {"w": {"dtype": "F32", "shape": [2, 3], "data_offsets": [0, 24]}}
    ).encode()
    (tmp_path / "m.safetensors").write_bytes(
        struct.pack("<Q", len(head)) + head + bytes(24)
    )
    assert native.inspect(tmp_path / "m.safetensors", MINE)["parameters"] == 6
    with zipfile.ZipFile(tmp_path / "a.apk", "w") as archive:
        archive.writestr("AndroidManifest.xml", "x")
    assert native.inspect(tmp_path / "a.apk", MINE)["kind"] == "android app"
    (tmp_path / "r").write_bytes(os.urandom(65536))
    assert "probably compressed or encrypted" in native.answer(
        native.inspect(tmp_path / "r", MINE), "is it encrypted?"
    )


def test_damaged_files_never_crash(tmp_path):
    for start in (
        b"\x7fELF\x02\x01",
        b"MZ",
        b"\xcf\xfa\xed\xfe",
        b"PK\x03\x04",
        b"SQLite format 3\0",
        b"\x05" + bytes(7) + b"{xxxxx",
    ):
        for tail in (b"", b"\xff" * 300, bytes(300)):
            (tmp_path / "bad").write_bytes(start + tail)
            assert native.inspect(tmp_path / "bad", MINE)["executed"] is False


def test_damaged_program_never_crashes(program):
    data = (program / "app").read_bytes()
    for at in range(0, 1200, 3):
        (program / "bad").write_bytes(data[:at] + b"\xff\xff\xff" + data[at + 3 :])
        native.inspect(program / "bad", MINE)


def test_command_line(program, capsys):
    assert (
        main(
            [
                str(program / "app"),
                "what libraries does it need?",
                "--i-am-allowed",
                "user_owned",
            ]
        )
        == 0
    )
    assert (
        json.loads(capsys.readouterr().out)["plain_answer"]
        == "It needs libm.so.6, libc.so.6."
    )
    assert main([str(program / "app")]) == 1


def test_exports_match_the_compiler_tools(program):
    for name in ("app", "weak", "lib.so"):
        listed = subprocess.run(
            ["nm", "-D", "--defined-only", program / name],
            capture_output=True,
            text=True,
            check=True,
        ).stdout
        expected = {row.split()[-1].split("@")[0] for row in listed.splitlines()}
        assert set(native.inspect(program / name, MINE)["exports"]) == expected, name


def test_a_bot_can_study_a_file_but_only_with_permission(tmp_path):
    from buddy.fleet_runtime import FleetExecutor
    from buddy.fleet_runtime.contract import load_manifests

    (tmp_path / "shop.py").write_text("def add_order(a):\n    return a\n")
    slug = next(b["slug"] for b in load_manifests()["bots"] if b["run"] == "allowed")
    executor = FleetExecutor(env={}, customizations={}, allow_local_files=True)
    ask = {
        "target": str(tmp_path / "shop.py"),
        "question": "what parts does it have?",
        "permission": MINE,
    }
    allowed = executor.run(
        slug, {"objective": "study", "input": {"reverse_engineer": ask}}
    )
    assert allowed["status"] == "ok", allowed
    assert "add_order" in allowed["result"]["summary"]
    refused = executor.run(
        slug,
        {
            "objective": "study",
            "input": {"reverse_engineer": {**ask, "permission": {}}},
        },
    )
    assert refused["status"] == "needs_input"


def test_a_web_request_cannot_choose_a_file_on_the_server(tmp_path, monkeypatch):
    testclient = pytest.importorskip("fastapi.testclient")
    from buddy.fleet_runtime.contract import load_manifests
    from buddy_os.server import app as server_app

    (tmp_path / "private.py").write_text("def hidden_name():\n    return 1\n")
    seen = []
    real_run = server_app.FleetExecutor.run

    def recording_run(self, *args, **kwargs):
        seen.append(real_run(self, *args, **kwargs))
        return seen[-1]

    monkeypatch.setattr(server_app.FleetExecutor, "run", recording_run)
    monkeypatch.setattr(server_app, "DB_PATH", tmp_path / "receipts.db")
    slug = next(b["slug"] for b in load_manifests()["bots"] if b["run"] == "allowed")
    response = testclient.TestClient(server_app.app).post(
        "/api/missions/dispatch",
        json={
            "task_id": "file-probe",
            "objective": "study",
            "bot_slug": slug,
            "context": {
                "reverse_engineer": {
                    "target": str(tmp_path / "private.py"),
                    "question": "what parts does it have?",
                    "permission": MINE,
                }
            },
        },
    )
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "needs_input"
    assert "hidden_name" not in response.text + str(seen)
