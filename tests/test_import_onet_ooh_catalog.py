"""CLI contracts for the occupational importer, including fail-closed inputs."""

import hashlib
import json
import subprocess
import sys
from pathlib import Path

from scripts.import_onet_ooh_catalog import verify_catalog

ROOT = Path(__file__).resolve().parents[1]


def _source(tmp_path, text):
    source = tmp_path / "occupation_data.tsv"
    source.write_text(text, encoding="utf-8")
    descriptors = tmp_path / "sources.json"
    descriptors.write_text(
        json.dumps(
            [
                {
                    "kind": "occupations",
                    "path": str(source),
                    "release": "31.0",
                    "source_url": "https://www.onetcenter.org/reference",
                    "sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
                }
            ]
        ),
        encoding="utf-8",
    )
    return source, descriptors


def _cli(manifest, output):
    return subprocess.run(
        [
            sys.executable,
            "-m",
            "scripts.import_onet_ooh_catalog",
            "--sources",
            str(manifest),
            "--output",
            str(output),
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )


HEADER = "O*NET-SOC Code\tTitle\tDescription\n"
ROW = "49-3023.00\tAutomotive technicians\tSynthetic source fixture.\n"


def test_cli_imports_explicit_fixture_and_preserves_existing_output(tmp_path):
    _, manifest = _source(tmp_path, HEADER + ROW)
    output = tmp_path / "catalog.json"
    result = _cli(manifest, output)
    assert result.returncode == 0, result.stderr
    catalog = json.loads(output.read_text())
    verify_catalog(catalog)
    assert catalog["counts"]["onet_occupations"] == 1
    assert catalog["counts"]["occupations_with_existing_narrow_lab"] == 1
    original = output.read_bytes()
    repeated = _cli(manifest, output)
    assert repeated.returncode != 0
    assert output.read_bytes() == original


def test_cli_rejects_modified_source_digest_without_writing_output(tmp_path):
    source, manifest = _source(tmp_path, HEADER + ROW)
    source.write_text(HEADER + ROW + "\n")
    output = tmp_path / "catalog.json"
    result = _cli(manifest, output)
    assert result.returncode != 0
    assert "SHA-256 mismatch" in result.stderr
    assert not output.exists()


def test_cli_rejects_duplicate_code_without_writing_output(tmp_path):
    _, manifest = _source(tmp_path, HEADER + ROW + ROW)
    output = tmp_path / "catalog.json"
    result = _cli(manifest, output)
    assert result.returncode != 0
    assert "duplicate O*NET-SOC" in result.stderr
    assert not output.exists()
