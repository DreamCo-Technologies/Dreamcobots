"""Look inside a compiled program: its functions, who calls whom, and what each one uses.

DreamCo's own code. It reads bytes and never runs the target. Turning bytes into
instructions needs the free Capstone library. Turning them into C-like text needs a
copy of the free Ghidra tool that the person has installed. Both are optional, and
the report says plainly when one is missing.
"""

import hashlib
import os
import re
import struct
import subprocess
import tempfile
from collections import defaultdict
from pathlib import Path

from .native import MAX_BYTES, PE_MACHINES, _text
from .policy_gate import PII, SECRET, PolicyGate

MOST_FUNCTIONS = 20_000
MOST_CODE = 64 * 1024 * 1024
GHIDRA_SCRIPT = """import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.*;
import ghidra.program.model.listing.*;
import java.io.*;
public class DreamCoDecompile extends GhidraScript {
  public void run() throws Exception {
    String[] args = getScriptArgs();
    DecompInterface tool = new DecompInterface();
    tool.openProgram(currentProgram);
    try (PrintWriter out = new PrintWriter(args[0], "UTF-8")) {
      for (Function f : currentProgram.getFunctionManager().getFunctions(true)) {
        if (!f.getName().equals(args[1])) continue;
        DecompileResults made = tool.decompileFunction(f, 60, monitor);
        if (made.getDecompiledFunction() != null) out.println(made.getDecompiledFunction().getC());
      }
    }
  }
}
"""


def _allow(permission):
    gate = PolicyGate().authorize_and_scrub("", permission or {})
    if not gate.allowed:
        raise PermissionError(gate.reason)


def _scrub(text):
    for pattern in (*SECRET, *PII):
        text = pattern.sub("[REDACTED]", text)
    return text


def _elf(data):
    if data[4] not in (1, 2) or data[5] not in (1, 2):
        raise ValueError("Not a valid ELF header.")
    wide, order = data[4] == 2, "<" if data[5] == 1 else ">"

    def unpack(fmt, offset):
        return struct.unpack_from(order + fmt, data, offset)

    machine = unpack("H", 18)[0]
    entry = unpack("Q" if wide else "I", 24)[0]
    shoff = unpack("Q" if wide else "I", 40 if wide else 32)[0]
    shsize, shnum, names_at = unpack("HHH", 58 if wide else 46)
    rows = [
        unpack("IIQQQQIIQQ" if wide else "IIIIIIIIII", shoff + i * shsize)
        for i in range(shnum if shoff else 0)
    ]
    names = rows[names_at][4] if names_at < len(rows) else None
    sections, functions, imports = [], {}, {}
    for row in rows:
        name, kind, flags, address, offset, size = row[:6]
        if address and kind != 8:
            sections.append(
                {
                    "name": _text(data, names + name) if names is not None else "",
                    "address": address,
                    "offset": offset,
                    "size": size,
                    "code": bool(flags & 4),
                }
            )
    symbols = {}
    for index, row in enumerate(rows):
        if row[1] not in (2, 11) or not row[9]:
            continue
        table, found = rows[row[6]][4], []
        for at in range(row[4], row[4] + row[5] - row[9] + 1, row[9]):
            if wide:
                name, info, _, home, value, size = unpack("IBBHQQ", at)
            else:
                name, value, size, info, _, home = unpack("IIIBBH", at)
            label = _text(data, table + name) if name else ""
            found.append(label)
            if info & 15 == 2 and home and value and label:
                functions[value] = {"name": label, "size": size}
        symbols[index] = found
    jumps = {}
    for row in rows:
        if row[1] not in (4, 9) or not row[9] or row[6] not in symbols:
            continue
        for at in range(row[4], row[4] + row[5] - row[9] + 1, row[9]):
            where, info = unpack("QQ" if wide else "II", at)
            number = info >> (32 if wide else 8)
            if number < len(symbols[row[6]]) and symbols[row[6]][number]:
                jumps[where] = symbols[row[6]][number]
    imports.update(jumps)
    chip = {3: ("x86", 32), 62: ("x86", 64), 40: ("arm", 32), 183: ("arm64", 64)}
    return {
        "chip": chip.get(machine),
        "big": order == ">",
        "entry": entry,
        "sections": sections,
        "functions": functions,
        "imports": imports,
    }


def _pe(data):
    start = struct.unpack_from("<I", data, 0x3C)[0]
    if data[start : start + 4] != b"PE\0\0":
        raise ValueError("Not a valid PE header.")
    machine, count = struct.unpack_from("<HH", data, start + 4)
    optional_size = struct.unpack_from("<H", data, start + 20)[0]
    optional = start + 24
    wide = struct.unpack_from("<H", data, optional)[0] == 0x20B
    entry = struct.unpack_from("<I", data, optional + 16)[0]
    base = struct.unpack_from(
        "<Q" if wide else "<I", data, optional + (24 if wide else 28)
    )[0]
    directories = optional + (112 if wide else 96)
    sections = []
    for index in range(count):
        at = optional + optional_size + index * 40
        size, address, raw_size, raw = struct.unpack_from("<IIII", data, at + 8)
        flags = struct.unpack_from("<I", data, at + 36)[0]
        sections.append(
            {
                "name": data[at : at + 8].rstrip(b"\0").decode("latin-1"),
                "address": base + address,
                "offset": raw,
                "size": min(raw_size, size or raw_size),
                "code": bool(flags & 0x20000020),
            }
        )

    def place(rva):
        for row in sections:
            if row["address"] <= base + rva < row["address"] + row["size"]:
                return row["offset"] + base + rva - row["address"]
        raise ValueError("Address is not in the file.")

    def directory(index):
        return struct.unpack_from("<I", data, directories + index * 8)[0]

    functions, imports = {}, {}
    if directory(0):
        at = place(directory(0))
        named, table, names, numbers = struct.unpack_from("<IIII", data, at + 24)
        for i in range(min(named, MOST_FUNCTIONS)):
            number = struct.unpack_from("<H", data, place(numbers) + i * 2)[0]
            value = struct.unpack_from("<I", data, place(table) + number * 4)[0]
            label = struct.unpack_from("<I", data, place(names) + i * 4)[0]
            functions[base + value] = {"name": _text(data, place(label)), "size": 0}
    if directory(1):
        at, size = place(directory(1)), 8 if wide else 4
        while True:
            lookup, _, _, name, first = struct.unpack_from("<IIIII", data, at)
            if not name:
                break
            slot, entry_at = first, place(lookup or first)
            while value := struct.unpack_from("<Q" if wide else "<I", data, entry_at)[
                0
            ]:
                if not value >> (size * 8 - 1):
                    imports[base + slot] = _text(data, place(value & 0x7FFFFFFF) + 2)
                slot, entry_at = slot + size, entry_at + size
            at += 20
    chip = {
        "x86": ("x86", 32),
        "x86-64": ("x86", 64),
        "arm64": ("arm64", 64),
        "arm": ("arm", 32),
    }
    return {
        "chip": chip.get(PE_MACHINES.get(machine)),
        "big": False,
        "entry": base + entry,
        "sections": sections,
        "functions": functions,
        "imports": imports,
    }


def _open(path):
    path = Path(path)
    if not path.is_file():
        raise ValueError("Choose one file.")
    if path.stat().st_size > MAX_BYTES:
        raise ValueError("The file is larger than 512 MB.")
    data = path.read_bytes()
    try:
        if data[:4] == b"\x7fELF":
            return data, _elf(data)
        if data[:2] == b"MZ":
            return data, _pe(data)
    except (struct.error, IndexError, KeyError) as error:
        raise ValueError(f"The file looks damaged: {error}") from error
    raise ValueError("This view reads Linux (ELF) and Windows (PE) programs.")


def _engine(program):
    try:
        import capstone
    except ImportError as error:
        raise RuntimeError(
            "Reading instructions needs the free Capstone library: pip install capstone"
        ) from error
    if program["chip"] is None:
        raise ValueError("This processor type is not supported yet.")
    name, bits = program["chip"]
    kinds = {
        "x86": (
            capstone.CS_ARCH_X86,
            capstone.CS_MODE_64 if bits == 64 else capstone.CS_MODE_32,
        ),
        "arm64": (capstone.CS_ARCH_ARM64, capstone.CS_MODE_ARM),
        "arm": (capstone.CS_ARCH_ARM, capstone.CS_MODE_ARM),
    }
    arch, mode = kinds[name]
    engine = capstone.Cs(
        arch, mode | (capstone.CS_MODE_BIG_ENDIAN if program["big"] else 0)
    )
    engine.skipdata = True
    return engine


def _string(data, program, address):
    for row in program["sections"]:
        if not row["code"] and row["address"] <= address < row["address"] + row["size"]:
            at = row["offset"] + address - row["address"]
            found = re.match(
                rb"[\x09\x0a\x0d\x20-\x7e]{4,200}(?=\0)", data[at : at + 201]
            )
            return _scrub(found[0].decode("ascii").strip()) if found else None
    return None


CALL = re.compile(r"^(?:call|bl)$")
JUMP = re.compile(r"^(?:jmp|b)$")
NUMBER = re.compile(r"^#?(0x[0-9a-f]+)$")
RELATIVE = re.compile(r"\[(?:rip|eip) ([+-]) (0x[0-9a-f]+|\d+)\]")
ABSOLUTE = re.compile(r"(?:\[|, |^)#?(0x[0-9a-f]{4,})\]?")


def _walk(data, program):
    """Read every instruction once. Gives functions, calls, words and imports used."""
    engine = _engine(program)
    code = [row for row in program["sections"] if row["code"] and row["size"]]
    if sum(row["size"] for row in code) > MOST_CODE:
        raise ValueError(
            "The program has more than 64 MB of code. Study one library at a time."
        )
    lines, targets, stubs = [], set(), {}
    for row in code:
        stub = row["name"].startswith(".plt")
        page, seen = {}, None
        body = data[row["offset"] : row["offset"] + row["size"]]
        for address, size, word, rest in engine.disasm_lite(body, row["address"]):
            used = None
            if hit := RELATIVE.search(rest):
                used = address + size + int(hit[2], 0) * (1 if hit[1] == "+" else -1)
            elif word == "adrp":
                register, value = rest.split(", ")
                page[register] = int(value.lstrip("#"), 0)
            elif word in ("add", "ldr") and (
                part := re.search(r"(?:, |\[)(x\d+), #?(0x[0-9a-f]+|\d+)\]?$", rest)
            ):
                if part[1] in page:
                    used = page[part[1]] + int(part[2], 0)
            elif program["chip"][1] == 32 and (hit := ABSOLUTE.search(rest)):
                used = int(hit[1], 0)
            # Compilers mark places that may be reached through a pointer. They are function starts.
            if word == "endbr64" and not stub:
                targets.add(address)
            goes = None
            if (CALL.match(word) or JUMP.match(word)) and (hit := NUMBER.match(rest)):
                goes = int(hit[1], 0)
                if CALL.match(word):
                    targets.add(goes)
            if stub:
                if word.startswith("endbr") or seen is None:
                    seen = address
                if used in program["imports"]:
                    stubs[seen] = program["imports"][used]
                    seen = None
                elif word in ("push", "nop") and seen == address:
                    seen = None
            else:
                lines.append((address, size, word, rest, goes, used))
    known = dict(program["functions"])
    spans = [(row["address"], row["address"] + row["size"]) for row in code]
    for address in (*sorted(targets), program["entry"]):
        if (
            address not in known
            and address not in stubs
            and any(a <= address < b for a, b in spans)
        ):
            known[address] = {"name": f"sub_{address:x}", "size": 0}
    return lines, known, stubs


def functions(path, permission):
    """Every function: its name, place, size, callers, callees, words and system calls."""
    _allow(permission)
    data, program = _open(path)
    lines, known, stubs = _walk(data, program)
    order = sorted(known)[:MOST_FUNCTIONS]
    rows = {
        at: {
            "name": known[at]["name"],
            "address": hex(at),
            "bytes": known[at]["size"],
            "instructions": 0,
            "calls": set(),
            "called_by": set(),
            "uses": set(),
            "text": [],
            "code": hashlib.sha256(),
        }
        for at in order
    }
    position, now = 0, None
    for address, size, word, rest, goes, used in lines:
        while position < len(order) and order[position] <= address:
            now = order[position]
            position += 1
        if now is None:
            continue
        limit = known[now]["size"]
        if limit and address >= now + limit:
            continue
        row = rows[now]
        row["instructions"] += 1
        # Places move between builds, so the fingerprint leaves them out and keeps everything else.
        plain = "near" if goes is not None and now <= goes <= address + 4096 else "far"
        row["code"].update(
            f"{word} {plain if goes is not None or used is not None or word == 'adrp' else rest}\n".encode()
        )
        if not limit:
            row["bytes"] = address + size - now
        if goes in stubs:
            row["uses"].add(stubs[goes])
        elif goes in rows and goes != now:
            row["calls"].add(known[goes]["name"])
            rows[goes]["called_by"].add(row["name"])
        if used in program["imports"] and (CALL.match(word) or JUMP.match(word)):
            row["uses"].add(program["imports"][used])
        elif used is not None and len(row["text"]) < 40:
            said = _string(data, program, used)
            if said and said not in row["text"]:
                row["text"].append(said)
    out = []
    for at in order:
        row = rows[at]
        for key in ("calls", "called_by", "uses"):
            row[key] = sorted(row[key])
        row["code"] = row["code"].hexdigest()[:16]
        out.append(row)
    return {
        "schema": "dreamco.functions.v1",
        "architecture": "-".join(map(str, program["chip"])),
        "entry": hex(program["entry"]),
        "count": len(out),
        "named": sum(not row["name"].startswith("sub_") for row in out),
        "functions": out,
        "executed": False,
        "limits": "Functions reached only through pointers can be missed when names were removed.",
    }


def listing(path, name, permission):
    """The instructions of one function, with calls and words written beside them."""
    _allow(permission)
    data, program = _open(path)
    lines, known, stubs = _walk(data, program)
    start = next((a for a, row in known.items() if name in (row["name"], hex(a))), None)
    if start is None:
        raise ValueError(f"There is no function called {name}.")
    later = [a for a in known if a > start]
    end = (
        start + known[start]["size"]
        if known[start]["size"]
        else min(later, default=1 << 64)
    )
    out = []
    for address, _, word, rest, goes, used in lines:
        if not start <= address < end:
            continue
        note = stubs.get(goes) or (known[goes]["name"] if goes in known else None)
        if used is not None and note is None:
            note = program["imports"].get(used) or _string(data, program, used)
        out.append(
            f"{address:x}: {word} {rest}".rstrip() + (f"    ; {note}" if note else "")
        )
        if len(out) >= 5000:
            break
    return {
        "name": known[start]["name"],
        "address": hex(start),
        "lines": out,
        "executed": False,
    }


def decompile(path, name, permission):
    """C-like text for one function, using a copy of Ghidra the person installed."""
    _allow(permission)
    home = os.environ.get("GHIDRA_INSTALL_DIR", "")
    tool = (
        Path(home)
        / "support"
        / ("analyzeHeadless.bat" if os.name == "nt" else "analyzeHeadless")
    )
    if not home or not tool.is_file():
        raise RuntimeError(
            "C-like text needs Ghidra, which is free. Install it, then set GHIDRA_INSTALL_DIR to its folder."
        )
    if not re.fullmatch(r"[\w.$@?:~<>-]{1,300}", name):
        raise ValueError("That is not a function name.")
    path = Path(path).resolve()
    if not path.is_file():
        raise ValueError("Choose one file.")
    with tempfile.TemporaryDirectory(prefix="dreamco-re-") as work:
        folder = Path(work)
        (folder / "DreamCoDecompile.java").write_text(GHIDRA_SCRIPT, "utf-8")
        result = folder / "result.c"
        done = subprocess.run(
            [
                str(tool),
                work,
                "study",
                "-import",
                str(path),
                "-scriptPath",
                work,
                "-postScript",
                "DreamCoDecompile.java",
                str(result),
                name,
                "-deleteProject",
            ],
            capture_output=True,
            text=True,
            timeout=1800,
            check=False,
        )
        text = result.read_text("utf-8", "replace") if result.is_file() else ""
    if not text.strip():
        last = (done.stderr or done.stdout).strip().splitlines()[-1:]
        raise RuntimeError("Ghidra gave no result for that function. " + "".join(last))
    return {"name": name, "text": _scrub(text), "tool": "Ghidra", "executed": False}


def compare(before, after, permission):
    """Which functions were added, removed or changed between two versions."""
    old, new = (functions(path, permission)["functions"] for path in (before, after))
    first, second = (
        {row["name"]: row for row in rows if not row["name"].startswith("sub_")}
        for rows in (old, new)
    )
    changed = defaultdict(dict)
    for name in first.keys() & second.keys():
        for key in ("instructions", "calls", "uses", "text", "code"):
            if first[name][key] != second[name][key]:
                changed[name][key] = {
                    "before": first[name][key],
                    "after": second[name][key],
                }
    return {
        "schema": "dreamco.version_compare.v1",
        "added": sorted(second.keys() - first.keys()),
        "removed": sorted(first.keys() - second.keys()),
        "changed": dict(sorted(changed.items())),
        "same": len(first.keys() & second.keys()) - len(changed),
        "limits": "Only functions that still have names can be matched.",
    }
