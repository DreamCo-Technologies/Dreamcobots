"""DreamCo's own reader for compiled programs, archives, databases and model files.

Original code using only the Python standard library. It reads bytes and never
runs the target. Supported: ELF (Linux), PE (Windows), Mach-O (Mac), ZIP/JAR/APK,
SQLite and safetensors. Any other file still gets its size, hash, entropy and text.
"""

import hashlib
import io
import json
import math
import re
import sqlite3
import struct
import zipfile
from collections import Counter
from pathlib import Path

from .policy_gate import PII, SECRET, PolicyGate

MAX_BYTES = 512 * 1024 * 1024
ELF_MACHINES = {
    3: "x86",
    40: "arm",
    62: "x86-64",
    183: "arm64",
    243: "riscv",
    8: "mips",
}
PE_MACHINES = {0x14C: "x86", 0x8664: "x86-64", 0xAA64: "arm64", 0x1C4: "arm"}
MACHO_CPUS = {7: "x86", 0x01000007: "x86-64", 12: "arm", 0x0100000C: "arm64"}


def _text(data, offset):
    if not 0 <= offset < len(data):
        raise ValueError("Text offset is outside the file.")
    end = data.find(b"\0", offset, offset + 4096)
    return data[offset : end if end != -1 else offset + 4096].decode("utf-8", "replace")


def _elf(data):
    wide, order = data[4] == 2, "<" if data[5] == 1 else ">"
    if data[4] not in (1, 2) or data[5] not in (1, 2):
        raise ValueError("Not a valid ELF header.")

    def unpack(fmt, offset):
        return struct.unpack_from(order + fmt, data, offset)

    kind, machine = unpack("HH", 16)
    phoff, shoff = unpack("QQ" if wide else "II", 32 if wide else 28)
    phsize, phnum, shsize, shnum = unpack("HHHH", 54 if wide else 42)
    segments = []
    for index in range(phnum):
        at = phoff + index * phsize
        if wide:
            tag, flags, offset, vaddr, _, filesz = unpack("IIQQQQ", at)
        else:
            tag, offset, vaddr, _, filesz, _, flags = unpack("IIIIIII", at)
        segments.append((tag, flags, offset, vaddr, filesz))

    def place(address):
        for tag, _, offset, vaddr, filesz in segments:
            if tag == 1 and vaddr <= address < vaddr + filesz:
                return offset + address - vaddr
        raise ValueError("Address is not in the file.")

    entries = []
    for tag, _, offset, _, filesz in segments:
        if tag == 2:
            size = 16 if wide else 8
            for at in range(offset, offset + filesz - size + 1, size):
                key, value = unpack("qQ" if wide else "iI", at)
                if key == 0:
                    break
                entries.append((key, value))
    dynamic = dict(entries)
    strings = place(dynamic[5]) if 5 in dynamic else None
    libraries = [
        _text(data, strings + value)
        for key, value in entries
        if key == 1 and strings is not None
    ]
    exports, imports = [], []
    for index in range(shnum if shoff else 0):
        at = shoff + index * shsize
        if wide:
            _, sh_type, _, _, offset, size, link, _, _, entsize = unpack(
                "IIQQQQIIQQ", at
            )
        else:
            _, sh_type, _, _, offset, size, link, _, _, entsize = unpack(
                "IIIIIIIIII", at
            )
        if sh_type != 11 or not entsize:
            continue
        table = (
            unpack("Q", shoff + link * shsize + 24)[0]
            if wide
            else unpack("I", shoff + link * shsize + 16)[0]
        )
        for symbol in range(offset + entsize, offset + size - entsize + 1, entsize):
            if wide:
                name, info, _, section = unpack("IBBH", symbol)
            else:
                name, _, _, info, _, section = unpack("IIIBBH", symbol)
            if name and info >> 4 in (1, 2):
                (exports if section else imports).append(_text(data, table + name))
    flags, flags1 = dynamic.get(30, 0), dynamic.get(0x6FFFFFFB, 0)
    stack = next((f for tag, f, *_ in segments if tag == 0x6474E551), None)
    relro = any(tag == 0x6474E552 for tag, *_ in segments)
    now = bool(flags & 8 or flags1 & 1 or 24 in dynamic)
    return {
        "format": "elf",
        "system": "Linux or Unix",
        "architecture": ELF_MACHINES.get(machine, f"machine {machine}"),
        "bits": 64 if wide else 32,
        "libraries": libraries,
        "exports": sorted(set(exports)),
        "imports": sorted(set(imports)),
        "protections": {
            "position_independent": kind == 3,
            "no_execute_stack": None if stack is None else not stack & 1,
            "read_only_relocations": ("full" if now else "partial") if relro else False,
            "stack_canary_seen": any(n.startswith("__stack_chk_fail") for n in imports),
        },
    }


def _pe(data):
    start = struct.unpack_from("<I", data, 0x3C)[0]
    if data[start : start + 4] != b"PE\0\0":
        raise ValueError("Not a valid PE header.")
    machine, count, _, _, _, optional_size, _ = struct.unpack_from(
        "<HHIIIHH", data, start + 4
    )
    optional = start + 24
    wide = struct.unpack_from("<H", data, optional)[0] == 0x20B
    flags = struct.unpack_from("<H", data, optional + 70)[0]
    directories = optional + (112 if wide else 96)
    total = struct.unpack_from("<I", data, directories - 4)[0]
    sections = []
    for index in range(count):
        at = optional + optional_size + index * 40
        sections.append(struct.unpack_from("<IIII", data, at + 8))

    def place(rva):
        for virtual_size, address, raw_size, raw in sections:
            if address <= rva < address + max(virtual_size, raw_size):
                return raw + rva - address
        raise ValueError("Address is not in the file.")

    def directory(index):
        return (
            struct.unpack_from("<II", data, directories + index * 8)
            if index < total
            else (0, 0)
        )

    libraries, imports, exports = [], [], []
    rva, _ = directory(1)
    at = place(rva) if rva else None
    while at is not None:
        names, _, _, name, first = struct.unpack_from("<IIIII", data, at)
        if not name:
            break
        libraries.append(_text(data, place(name)))
        entry, size = place(names or first), 8 if wide else 4
        while value := struct.unpack_from("<Q" if wide else "<I", data, entry)[0]:
            if not value >> (size * 8 - 1):
                imports.append(_text(data, place(value & 0x7FFFFFFF) + 2))
            entry += size
        at += 20
    rva, _ = directory(0)
    if rva:
        at = place(rva)
        named, names = (
            struct.unpack_from("<I", data, at + 24)[0],
            struct.unpack_from("<I", data, at + 32)[0],
        )
        exports = [
            _text(data, place(struct.unpack_from("<I", data, place(names) + i * 4)[0]))
            for i in range(named)
        ]
    return {
        "format": "pe",
        "system": "Windows",
        "architecture": PE_MACHINES.get(machine, f"machine {machine}"),
        "bits": 64 if wide else 32,
        "libraries": libraries,
        "exports": sorted(set(exports)),
        "imports": sorted(set(imports)),
        "protections": {
            "position_independent": bool(flags & 0x40),
            "no_execute_stack": bool(flags & 0x100),
            "control_flow_guard": bool(flags & 0x4000),
        },
    }


def _macho(data):
    order = "<" if data[0] in (0xCE, 0xCF) else ">"
    wide = 0xCF in (data[0], data[3])
    cpu, _, _, count, _, flags = struct.unpack_from(order + "IIIIII", data, 4)
    libraries, at = [], 32 if wide else 28
    for _ in range(count):
        command, size = struct.unpack_from(order + "II", data, at)
        if size < 8:
            raise ValueError("Broken Mach-O load command.")
        if command & 0x7FFFFFFF in (0xC, 0x18, 0x1F, 0x23):
            libraries.append(
                _text(data, at + struct.unpack_from(order + "I", data, at + 8)[0])
            )
        at += size
    return {
        "format": "mach-o",
        "system": "Mac or iPhone",
        "architecture": MACHO_CPUS.get(cpu, f"cpu {cpu}"),
        "bits": 64 if wide else 32,
        "libraries": libraries,
        "protections": {
            "position_independent": bool(flags & 0x200000),
            "no_execute_stack": not flags & 0x20000,
        },
        "not_read": ["exports", "imports"],
    }


def _zip(data):
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        rows = archive.infolist()
    names = {row.filename for row in rows}
    kind = (
        "android app"
        if "AndroidManifest.xml" in names
        else "java archive"
        if "META-INF/MANIFEST.MF" in names
        else "zip archive"
    )
    return {
        "format": "zip",
        "kind": kind,
        "file_count": len(rows),
        "files": [
            {"name": row.filename, "bytes": row.file_size} for row in rows[:2000]
        ],
    }


def _sqlite(data):
    connection = sqlite3.connect(":memory:")
    try:
        connection.deserialize(data)
        connection.execute("PRAGMA trusted_schema=OFF")
        tables = {}
        for (name,) in connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
        ).fetchall():
            quoted = '"' + name.replace('"', '""') + '"'
            tables[name] = [
                {"name": row[1], "type": row[2]}
                for row in connection.execute(f"PRAGMA table_info({quoted})")
            ]
    except sqlite3.Error as error:
        raise ValueError(f"The database could not be read: {error}") from error
    finally:
        connection.close()
    return {"format": "sqlite", "tables": tables, "row_values_read": False}


def _safetensors(data):
    size = struct.unpack_from("<Q", data)[0]
    header = json.loads(data[8 : 8 + size])
    tensors = [
        {"name": name, "type": row["dtype"], "shape": row["shape"]}
        for name, row in header.items()
        if name != "__metadata__"
    ]
    return {
        "format": "safetensors",
        "tensors": tensors,
        "parameters": sum(math.prod(row["shape"]) for row in tensors),
    }


def entropy(data):
    total = len(data)
    return (
        round(-sum(n / total * math.log2(n / total) for n in Counter(data).values()), 4)
        + 0.0
        if total
        else 0.0
    )


def printable(data, shortest=6, limit=500):
    """Readable text inside the file, with secrets and personal details hidden."""
    rows = []
    for match in re.finditer(rb"[\x20-\x7e]{%d,400}" % shortest, data):
        text = match[0].decode("ascii")
        for pattern in (*SECRET, *PII):
            text = pattern.sub("[REDACTED]", text)
        rows.append({"offset": match.start(), "text": text})
        if len(rows) == limit:
            break
    return rows


def _reader(data):
    if data[:4] == b"\x7fELF":
        return _elf
    if data[:2] == b"MZ":
        return _pe
    if data[:4] in (
        b"\xce\xfa\xed\xfe",
        b"\xcf\xfa\xed\xfe",
        b"\xfe\xed\xfa\xce",
        b"\xfe\xed\xfa\xcf",
    ):
        return _macho
    if data[:4] == b"PK\x03\x04":
        return _zip
    if data[:16] == b"SQLite format 3\0":
        return _sqlite
    if (
        len(data) > 9
        and data[8:9] == b"{"
        and struct.unpack_from("<Q", data)[0] <= len(data) - 8
    ):
        return _safetensors
    return None


def inspect(path, permission, find=None):
    """Read one file. Raises PermissionError without a stated right to study it."""
    gate = PolicyGate().authorize_and_scrub("", permission or {})
    if not gate.allowed:
        raise PermissionError(gate.reason)
    path = Path(path)
    if not path.is_file():
        raise ValueError("Choose one file.")
    if path.stat().st_size > MAX_BYTES:
        raise ValueError("The file is larger than 512 MB.")
    data = path.read_bytes()
    report = {
        "schema": "dreamco.native_inspection.v1",
        "name": path.name,
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "entropy": entropy(data),
        "executed": False,
        "format": "unknown",
        "warnings": [],
    }
    reader = _reader(data)
    if reader:
        try:
            report.update(reader(data))
        except (
            struct.error,
            ValueError,
            KeyError,
            TypeError,
            LookupError,
            AttributeError,
            OverflowError,
            NotImplementedError,
            RuntimeError,
            zipfile.BadZipFile,
        ) as error:
            report["warnings"].append(f"The file looks damaged or unusual: {error}")
    rows = printable(data, limit=100_000 if find else 200)
    report["text"] = [
        row for row in rows if not find or find.lower() in row["text"].lower()
    ][:200]
    return report


def answer(report, question):
    """A plain sentence, or None when this reader cannot answer the question."""

    def listed(names, limit=20):
        return ", ".join(names[:limit]) + (
            f" and {len(names) - limit} more" if len(names) > limit else ""
        )

    q = question.lower()
    if (
        re.search(r"harden|secure|protect|exploit|mitigation", q)
        and "protections" in report
    ):
        words = {True: "on", False: "off", None: "unknown"}
        return (
            "Protections: "
            + "; ".join(
                f"{k.replace('_', ' ')} {words.get(v, v)}"
                for k, v in report["protections"].items()
            )
            + "."
        )
    if re.search(r"librar|depend|needs? to run|linked", q) and "libraries" in report:
        return (
            f"It needs {listed(report['libraries'])}."
            if report["libraries"]
            else "It lists no outside libraries."
        )
    if "export" in q and "exports" in report:
        return (
            f"It exports {len(report['exports'])}: {listed(report['exports'])}."
            if report["exports"]
            else "It exports nothing by name."
        )
    if "import" in q and "imports" in report:
        return (
            f"It imports {len(report['imports'])}: {listed(report['imports'])}."
            if report["imports"]
            else "It imports nothing by name."
        )
    if re.search(r"table|database|schema|column", q) and "tables" in report:
        return (
            "Tables: "
            + "; ".join(
                f"{t} ({listed([c['name'] for c in cols])})"
                for t, cols in report["tables"].items()
            )
            + "."
        )
    if re.search(r"weights?|tensor|model|parameter", q) and "tensors" in report:
        return f"A model file with {len(report['tensors'])} tensors and {report['parameters']:,} parameters."
    if re.search(r"encrypt|compress|packed|random|entropy", q):
        return f"Entropy is {report['entropy']} out of 8. " + (
            "It is probably compressed or encrypted."
            if report["entropy"] >= 7.2
            else "It does not look compressed or encrypted."
        )
    if re.search(r"files|inside|contain", q) and "files" in report:
        return f"This {report['kind']} holds {report['file_count']} files: {listed([row['name'] for row in report['files']])}."
    if (
        re.search(r"what (is|kind|type)|identify|about", q)
        and report["format"] != "unknown"
    ):
        extra = (
            f" for {report['system']}, {report['bits']}-bit {report['architecture']}"
            if "system" in report
            else ""
        )
        return f"It is a {report['format']} file{extra}, {report['bytes']:,} bytes."
    return None
