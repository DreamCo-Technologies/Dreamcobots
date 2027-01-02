#!/usr/bin/env python3
"""Offline, attributed occupational reference importer.

No inferred occupational codes, tools, legal requirements, or completed course
labs. Source files are explicit and content-bound. Source descriptions/tasks
are licensed reference material, not automatically approved training or steps.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import re
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit
from xml.etree import ElementTree

SOC_BASE = re.compile(r"[0-9]{2}-[0-9]{4}\Z")
ONET_CODE = re.compile(r"[0-9]{2}-[0-9]{4}[.][0-9]{2}\Z")
SHA = re.compile(r"[0-9a-f]{64}\Z")
MAX_SOURCE = 20_000_000
MAX_ROWS = 150_000
SCHEMA = "dreamco.sim_college.occupational_catalog.v1"
ATTRIBUTION = "O*NET® database, U.S. Department of Labor, Employment and Training Administration; CC BY 4.0. DreamCo reformatted records and added independent lab links. USDOL/ETA has not endorsed these changes."
LICENSE_URL = "https://creativecommons.org/licenses/by/4.0/"
BLS_SOURCE = (
    "https://www.bls.gov/emp/tables/occupational-projections-and-characteristics.htm"
)
PINNED_RELEASE = "31.0"
LEGACY_TOOLS_RELEASE = "30.2"
LEGACY_TOOLS_FILENAME = "tools_used_30_2.txt"
LEGACY_TOOLS_SHA256 = "ae2e9b4367e543546b3b6ec0f01d45147fd57b606a2b179fea134651ed6536f6"
LEGACY_TOOLS_URL = (
    "https://www.onetcenter.org/dl_files/database/db_30_2_text/Tools%20Used.txt"
)
BLS_PINNED_FILENAME = "bls-2025-35-table12.csv"
BLS_PINNED_EXPORT_SHA256 = (
    "cae702cb105f56cfd8ad3dd7186083b01c60b4ce1450cc676c9ba9e759f1fbd5"
)
BLS_WORKBOOK_SHA256 = "3c3dfeb1eb0b151884a3937cf288d869edb4e85ee06c0845958e54d6af9f8f5f"
BLS_WORKBOOK_URL = "https://www.bls.gov/emp/ind-occ-matrix/occupation.xlsx"
PINNED = {
    "occupations": (
        "occupation_data.csv",
        "a09eae1d6609686e44e05b7290993a1c8b523d8ca224bc0eedc194c855c3ee02",
        1016,
    ),
    "tasks": (
        "task_statements.csv",
        "4568e14d8db6f05551ad37e056e909b13ebae4a26bcb5ff915bb5f281d582c57",
        18838,
    ),
    "software_skills": (
        "software_skills.csv",
        "6aabb96b464288db849580e6510530efff3f80e25dde2bb23f1fc36bb526b016",
        31821,
    ),
}
MAJOR_GROUPS = {
    "11": "management",
    "13": "business_financial",
    "15": "computer_mathematical",
    "17": "architecture_engineering",
    "19": "life_physical_social_science",
    "21": "community_social_service",
    "23": "legal",
    "25": "education_library",
    "27": "arts_design_media",
    "29": "healthcare_practitioners",
    "31": "healthcare_support",
    "33": "protective_service",
    "35": "food_preparation_serving",
    "37": "building_grounds",
    "39": "personal_care_service",
    "41": "sales",
    "43": "office_administrative",
    "45": "farming_fishing_forestry",
    "47": "construction_extraction",
    "49": "installation_maintenance_repair",
    "51": "production",
    "53": "transportation_material_moving",
    "55": "military_specific",
}
# Explicit, narrow starter-course associations. These are practice topics,
# not occupational qualifications or complete job task rubrics.
AUTHORED_LAB_LINKS = {
    "49-3023.00": ("replace-engine-air-filter", "change-flat-tire"),
    "47-2081.00": ("patch-drywall-hole",),
    "15-1252.00": ("dreamcodelab-fix-a-bug-with-a-test-first",),
    "15-2051.00": ("dreamdata-clean-a-customer-spreadsheet",),
    "17-2199.08": ("dreamrobotics-test-a-robot-task-safely",),
    "13-1081.00": ("dreamtrade-compare-two-suppliers",),
    "13-2011.00": ("dreamfinance-build-a-monthly-budget",),
    "25-2021.00": ("dreameducation-write-a-short-lesson-with-a-practice-check",),
    "27-4021.00": ("dreamarts-photograph-artwork-for-a-portfolio",),
    "45-2092.00": ("dreamagriculture-check-soil-moisture-before-watering",),
    "53-3032.00": ("dreamtransport-do-a-pre-trip-vehicle-check",),
    "53-7065.00": ("dreamretail-do-a-cycle-count-of-inventory",),
}


def canonical(value: Any) -> bytes:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False
    ).encode()


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


@dataclass(frozen=True)
class Source:
    kind: str
    path: Path
    release: str
    source_url: str
    sha256: str


def normalize_pinned_bls_workbook(workbook: Path, output: Path) -> None:
    """Recreate the exact pinned CSV from the official 2025–35 Table 1.2 workbook.

    Only the observed workbook hash is accepted, so this does not parse arbitrary uploads.
    """
    if (
        workbook.is_symlink()
        or not workbook.is_file()
        or workbook.stat().st_size > MAX_SOURCE
    ):
        raise ValueError("Pinned BLS workbook missing or oversized.")
    data = workbook.read_bytes()
    if sha(data) != BLS_WORKBOOK_SHA256:
        raise ValueError("BLS workbook does not match the pinned 2025–35 release.")
    ns = {"x": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    headers = [
        "2025 National Employment Matrix title",
        "2025 National Employment Matrix code",
        "Occupation type",
        "Typical education needed for entry",
        "Related Occupational Outlook Handbook (OOH) content",
    ]
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        strings = [
            "".join(el.itertext())
            for el in ElementTree.fromstring(
                archive.read("xl/sharedStrings.xml")
            ).findall("x:si", ns)
        ]
        sheet = ElementTree.fromstring(archive.read("xl/worksheets/sheet3.xml"))
        rows = sheet.findall("x:sheetData/x:row", ns)

        def cells(row):
            answer = {}
            for cell in row.findall("x:c", ns):
                col = re.match(r"[A-Z]+", cell.get("r", ""))
                value = cell.findtext("x:v", default="", namespaces=ns)
                if cell.get("t") == "s":
                    value = strings[int(value)]
                if col:
                    answer[col.group()] = value
            return answer

        table_header = cells(next(row for row in rows if row.get("r") == "2"))
        columns = [
            next(key for key, val in table_header.items() if val == header)
            for header in headers
        ]
        buffer = io.StringIO(newline="")
        writer = csv.writer(buffer, lineterminator="\n")
        writer.writerow(headers)
        for row in rows:
            if int(row.get("r", "0")) <= 2:
                continue
            values = cells(row)
            selected = [values.get(col, "") for col in columns]
            if not SOC_BASE.fullmatch(selected[1]):
                continue
            selected[0] = selected[0].strip()
            writer.writerow(selected)
    result = buffer.getvalue().encode("utf-8")
    if sha(result) != BLS_PINNED_EXPORT_SHA256:
        raise ValueError("BLS normalization bytes differ from pinned evidence.")
    with output.open("xb") as handle:
        handle.write(result)


def pinned_sources(directory: Path) -> list[Source]:
    """Only named official files, with verified observed pinned byte hashes."""
    result = []
    for kind, (filename, digest, _) in PINNED.items():
        path = directory / filename
        if kind != "occupations" and not path.is_file():
            continue
        result.append(
            Source(
                kind,
                path,
                PINNED_RELEASE,
                f"https://www.onetcenter.org/dl_files/database/db_31_0_csv/{filename}",
                digest,
            )
        )
    legacy = directory / LEGACY_TOOLS_FILENAME
    if legacy.is_file():
        result.append(
            Source(
                "legacy_tools",
                legacy,
                LEGACY_TOOLS_RELEASE,
                LEGACY_TOOLS_URL,
                LEGACY_TOOLS_SHA256,
            )
        )
    bls = directory / BLS_PINNED_FILENAME
    if bls.is_file():
        result.append(
            Source(
                "bls_ooh", bls, "2025-35", BLS_WORKBOOK_URL, BLS_PINNED_EXPORT_SHA256
            )
        )
    return result


def normalized(key: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", key.lower()).strip("_")


def row_value(row: dict, *keys: str, limit: int = 1000, optional: bool = False) -> str:
    matches = [row[k] for k in keys if k in row]
    meaningful = [str(v).strip() for v in matches if v is not None and str(v).strip()]
    if not meaningful and optional:
        return ""
    if (
        len(set(meaningful)) != 1
        or len(meaningful[0]) > limit
        or "\x00" in meaningful[0]
    ):
        raise ValueError("Missing, ambiguous, or oversized source field.")
    return meaningful[0]


def checked_rows(source: Source) -> tuple[list[dict], dict]:
    if source.kind not in (*PINNED, "legacy_tools", "bls_ooh"):
        raise ValueError("Unsupported explicit occupational source kind.")
    if not re.fullmatch(r"[0-9]{2,4}(?:[.-][0-9]{1,4}){0,2}", source.release):
        raise ValueError("Invalid release identifier.")
    parsed = urlsplit(source.source_url)
    expected_host = "www.bls.gov" if source.kind == "bls_ooh" else "www.onetcenter.org"
    if (
        parsed.scheme != "https"
        or parsed.netloc != expected_host
        or parsed.username
        or parsed.password
    ):
        raise ValueError("Authoritative HTTPS source URL required.")
    if (
        not SHA.fullmatch(source.sha256)
        or source.path.is_symlink()
        or not source.path.is_file()
        or source.path.stat().st_size > MAX_SOURCE
    ):
        raise ValueError("Source missing, oversized, unsafe, or without a digest.")
    data = source.path.read_bytes()
    if sha(data) != source.sha256:
        raise ValueError("Source SHA-256 mismatch.")
    text = data.decode("utf-8-sig")
    suffix = source.path.suffix.lower()
    if suffix == ".json":
        parsed_data = json.loads(text)
        if isinstance(parsed_data, dict):
            raw = parsed_data.get("rows")
        else:
            raw = parsed_data
        if not isinstance(raw, list):
            raise ValueError("Expected explicit JSON row array.")
    elif suffix in (".csv", ".tsv", ".txt"):
        reader = csv.DictReader(
            io.StringIO(text), delimiter="," if suffix == ".csv" else "\t"
        )
        if not reader.fieldnames or len(set(map(normalized, reader.fieldnames))) != len(
            reader.fieldnames
        ):
            raise ValueError("Missing or ambiguous source columns.")
        raw = list(reader)
    else:
        raise ValueError("Only CSV, TSV, TXT and JSON row exports supported.")
    if not raw or len(raw) > MAX_ROWS:
        raise ValueError("Empty source or excessive row count.")
    rows = []
    for row in raw:
        if not isinstance(row, dict) or any(
            not isinstance(k, str) or not isinstance(v, (str, int, float, type(None)))
            for k, v in row.items()
        ):
            raise ValueError("Malformed source row.")
        keys = [normalized(k) for k in row]
        if len(set(keys)) != len(keys):
            raise ValueError("Ambiguous normalized columns.")
        rows.append({normalized(k): v for k, v in row.items()})
    pinned = PINNED.get(source.kind)
    verified = bool(
        source.release == PINNED_RELEASE and pinned and source.sha256 == pinned[1]
    )
    if verified and len(rows) != pinned[2]:
        raise ValueError("Pinned source row-count mismatch.")
    record = {
        "kind": source.kind,
        "release": source.release,
        "source_url": source.source_url,
        "sha256": source.sha256,
        "row_count": len(rows),
        "verification": (
            "pinned_official_bytes_verified"
            if verified
            else "caller_supplied_digest_matches_not_independently_verified"
        ),
        "license": (
            "BLS_public_domain_material" if source.kind == "bls_ooh" else "CC-BY-4.0"
        ),
    }
    if source.kind == "legacy_tools":
        record["usage"] = "historical_equipment_reference_not_current_qualification"
        if source.sha256 == LEGACY_TOOLS_SHA256:
            if (
                source.release != LEGACY_TOOLS_RELEASE
                or source.source_url != LEGACY_TOOLS_URL
                or len(rows) != 41662
            ):
                raise ValueError(
                    "Pinned historical equipment source provenance mismatch."
                )
            record["verification"] = (
                "pinned_official_historical_equipment_bytes_verified"
            )
    if source.kind == "bls_ooh" and source.sha256 == BLS_PINNED_EXPORT_SHA256:
        if (
            source.release != "2025-35"
            or source.source_url != BLS_WORKBOOK_URL
            or len(rows) != 1112
        ):
            raise ValueError("Pinned BLS conversion provenance mismatch.")
        record["verification"] = "pinned_normalized_csv_from_official_workbook"
        record["original_workbook_sha256"] = BLS_WORKBOOK_SHA256
        record["normalization"] = (
            "Table 1.2, selected 5 columns, SOC rows only, UTF-8 LF CSV"
        )
    return rows, record


def course_catalog() -> dict:
    root = Path(__file__).resolve().parents[1]
    labs = {}
    for file in ("skill-sims.json", "division-jobs.json"):
        path = root / "website" / "data" / file
        data = json.loads(path.read_text(encoding="utf-8"))
        for item in data["sims"]:
            if item["id"] in labs:
                raise ValueError("Duplicate authored lab identity.")
            labs[item["id"]] = {
                "id": item["id"],
                "title": item["title"],
                "source": file,
                "sha256": sha(canonical(item)),
            }
    for lab_ids in AUTHORED_LAB_LINKS.values():
        if not set(lab_ids) <= set(labs):
            raise ValueError("Explicit lab linkage refers to missing authored task.")
    return labs


def import_catalog(sources: list[Source]) -> dict:
    if not sources or len({s.kind for s in sources}) != len(sources):
        raise ValueError("Choose a nonduplicated explicit source set.")
    by_kind = {s.kind: s for s in sources}
    if not ("occupations" in by_kind or "bls_ooh" in by_kind):
        raise ValueError("Occupation data required; no invented fallback.")
    releases = {s.release for s in sources if s.kind not in ("bls_ooh", "legacy_tools")}
    legacy = by_kind.get("legacy_tools")
    if (
        legacy
        and legacy.release not in releases
        and not (
            releases == {PINNED_RELEASE}
            and legacy.release == LEGACY_TOOLS_RELEASE
            and legacy.sha256 == LEGACY_TOOLS_SHA256
            and legacy.source_url == LEGACY_TOOLS_URL
        )
    ):
        raise ValueError(
            "Historical equipment release requires explicit reviewed compatibility."
        )

    if len(releases) > 1:
        raise ValueError("O*NET releases must not be silently mixed.")
    data = {}
    receipts = []
    for kind in sorted(by_kind):
        data[kind], receipt = checked_rows(by_kind[kind])
        receipts.append(receipt)
    occupations = {}
    for row in data.get("occupations", []):
        code = row_value(
            row, "o_net_soc_code", "onetsoc_code", "onet_soc_code", limit=10
        )
        if (
            not ONET_CODE.fullmatch(code)
            or code in occupations
            or code[:2] not in MAJOR_GROUPS
        ):
            raise ValueError("Invalid or duplicate O*NET-SOC identity.")
        occupations[code] = {
            "onet_code": code,
            "soc_base": code.split(".")[0],
            "title": row_value(row, "title", limit=150),
            "description": row_value(row, "description", limit=1000),
            "sector": MAJOR_GROUPS[code[:2]],
            "task_ids": [],
            "tool_ids": [],
        }
    tasks = {}
    tools = {}
    for row in data.get("tasks", []):
        code = row_value(
            row, "o_net_soc_code", "onetsoc_code", "onet_soc_code", limit=10
        )
        task_id = row_value(row, "task_id", limit=16)
        if code not in occupations or not task_id.isdigit():
            raise ValueError("Unmatched or invalid task occupation.")
        key = code + ":" + task_id
        if key in tasks:
            raise ValueError("Duplicate occupational task identity.")
        tasks[key] = {
            "onet_code": code,
            "task_id": task_id,
            "description": row_value(row, "task", limit=2500),
            "usage": "reference_only_not_an_executable_lab",
        }
        occupations[code]["task_ids"].append(key)
    for kind in ("software_skills", "legacy_tools"):
        seen = set()
        for row in data.get(kind, []):
            code = row_value(
                row, "o_net_soc_code", "onetsoc_code", "onet_soc_code", limit=10
            )
            if code not in occupations:
                raise ValueError("Tool or software row has unknown occupation.")
            label = row_value(
                row, "workplace_example", "example", limit=300, optional=True
            )
            if not label and kind == "legacy_tools":
                label = row_value(row, "commodity_title", limit=300)
            if not label:
                raise ValueError("Missing tool or software name.")
            category = row_value(
                row, "element_id", "commodity_code", limit=32, optional=True
            )
            link = (code, label, category)
            if link in seen:
                raise ValueError("Duplicate occupational tool association.")
            seen.add(link)
            tool_id = kind + ":" + sha(canonical([kind, label, category]))[:24]
            item = tools.setdefault(
                tool_id,
                {
                    "tool_id": tool_id,
                    "title": label,
                    "kind": kind,
                    "category": category,
                    "occupations": [],
                },
            )
            if code not in item["occupations"]:
                item["occupations"].append(code)
            if tool_id not in occupations[code]["tool_ids"]:
                occupations[code]["tool_ids"].append(tool_id)
    bls = {}
    omitted_summary = 0
    for row in data.get("bls_ooh", []):
        kind = row_value(row, "occupation_type", optional=True, limit=30)
        if kind.lower() == "summary":
            omitted_summary += 1
            continue
        if kind and kind.lower() not in ("detailed", "line item"):
            raise ValueError("Unknown BLS occupation type.")
        codes = [
            key
            for key in row
            if re.fullmatch(r"\d{4}_national_employment_matrix_code", key)
        ] + ["soc_code", "ooh_soc_code", "ooh_code", "code"]
        titles = [
            key
            for key in row
            if re.fullmatch(r"\d{4}_national_employment_matrix_title", key)
        ] + ["title", "occupation"]
        code = row_value(row, *codes, limit=7)
        if not SOC_BASE.fullmatch(code) or code in bls:
            raise ValueError("Invalid or duplicate BLS SOC identity.")
        bls[code] = {
            "soc_code": code,
            "title": row_value(row, *titles, limit=300),
            "source": "BLS occupation projection/OOH reference export; not an O*NET-SOC subcode",
            "education": row_value(
                row,
                "typical_education_needed_for_entry",
                "education",
                optional=True,
                limit=300,
            ),
            "related_ooh": row_value(
                row,
                "related_occupational_outlook_handbook_ooh_content",
                "ooh_url",
                optional=True,
                limit=1000,
            ),
        }
    labs = course_catalog()
    lab_rows = []
    for code, occ in sorted(occupations.items()):
        mapped = AUTHORED_LAB_LINKS.get(code, ())
        occ["bls_soc_match"] = occ["soc_base"] if occ["soc_base"] in bls else None
        occ["task_ids"].sort()
        occ["tool_ids"].sort()
        lab_rows.append(
            {
                "occupation_code": code,
                "lab_ids": list(mapped),
                "lab_status": (
                    "existing_narrow_practice_linked"
                    if mapped
                    else "requires_occupation_specific_authoring"
                ),
                "generic_orientation_available": True,
                "credential_awarded": False,
                "training_admitted": False,
            }
        )
    for item in tools.values():
        item["occupations"].sort()
    result = {
        "schema": SCHEMA,
        "onet_release": next(iter(releases), None),
        "sources": receipts,
        "attribution": ATTRIBUTION,
        "license_url": LICENSE_URL,
        "bls_attribution": "U.S. Bureau of Labor Statistics",
        "occupations": dict(sorted(occupations.items())),
        "bls_records": dict(sorted(bls.items())),
        "tasks": dict(sorted(tasks.items())),
        "tools": dict(sorted(tools.items())),
        "authored_labs": labs,
        "occupation_lab_links": lab_rows,
        "bls_lab_candidates": [
            {
                "soc_code": code,
                "lab_status": "requires_occupation_specific_authoring",
                "generic_orientation_available": True,
                "credential_awarded": False,
            }
            for code in sorted(bls)
        ],
        "counts": {
            "onet_occupations": len(occupations),
            "bls_detailed_records": len(bls),
            "bls_summary_rows_excluded": omitted_summary,
            "onet_tasks": len(tasks),
            "distinct_tool_or_software_records": len(tools),
            "software_skill_source_rows": len(data.get("software_skills", [])),
            "legacy_tool_source_rows": len(data.get("legacy_tools", [])),
            "distinct_historical_equipment_records": sum(
                x["kind"] == "legacy_tools" for x in tools.values()
            ),
            "occupations_with_historical_equipment": sum(
                bool(
                    set(occ["tool_ids"])
                    & {k for k in occ["tool_ids"] if k.startswith("legacy_tools:")}
                )
                for occ in occupations.values()
            ),
            "occupation_lab_candidates": len(lab_rows),
            "occupations_with_existing_narrow_lab": sum(
                bool(x["lab_ids"]) for x in lab_rows
            ),
            "occupation_specific_authoring_needed": sum(
                not x["lab_ids"] for x in lab_rows
            ),
        },
        "truth_boundary": "Occupational reference data and practice links, not auto-generated occupation mastery, real safety qualifications or approved model training.",
    }
    result["catalog_sha256"] = sha(canonical(result))
    return result


def verify_catalog(data: dict) -> None:
    bare = {k: v for k, v in data.items() if k != "catalog_sha256"}
    if data.get("schema") != SCHEMA or data.get("catalog_sha256") != sha(
        canonical(bare)
    ):
        raise ValueError("Catalog integrity mismatch.")
    if not data.get("occupations") and not data.get("bls_records"):
        raise ValueError("Empty catalog.")
    occupations, tasks, tools, bls = (
        data[name] for name in ("occupations", "tasks", "tools", "bls_records")
    )
    if not all(isinstance(x, dict) for x in (occupations, tasks, tools, bls)):
        raise ValueError("Malformed catalog sections.")
    counts = data["counts"]
    for key, actual in (
        ("onet_occupations", len(occupations)),
        ("onet_tasks", len(tasks)),
        ("distinct_tool_or_software_records", len(tools)),
        ("bls_detailed_records", len(bls)),
    ):
        if counts.get(key) != actual:
            raise ValueError("Catalog count mismatch.")
    for code, occ in occupations.items():
        if (
            not ONET_CODE.fullmatch(code)
            or occ.get("onet_code") != code
            or any(
                key not in tasks or tasks[key].get("onet_code") != code
                for key in occ["task_ids"]
            )
            or any(
                key not in tools or code not in tools[key]["occupations"]
                for key in occ["tool_ids"]
            )
        ):
            raise ValueError("Invalid catalog occupation association.")
    for code, row in bls.items():
        if not SOC_BASE.fullmatch(code) or row.get("soc_code") != code:
            raise ValueError("Invalid catalog BLS identity.")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--pinned-directory", type=Path)
    g.add_argument(
        "--sources",
        type=Path,
        help="JSON array of Source descriptors with explicit file paths, release, URL and hashes",
    )
    p.add_argument(
        "--bls-workbook",
        type=Path,
        help="Optional exact pinned BLS workbook, normalized into the pinned directory",
    )
    p.add_argument("--output", required=True, type=Path)
    args = p.parse_args()
    if args.bls_workbook:
        if not args.pinned_directory:
            p.error("--bls-workbook requires --pinned-directory")
        target = args.pinned_directory / BLS_PINNED_FILENAME
        if target.exists():
            if (
                sha(target.read_bytes()) != BLS_PINNED_EXPORT_SHA256
                or sha(args.bls_workbook.read_bytes()) != BLS_WORKBOOK_SHA256
            ):
                raise ValueError("Existing BLS evidence does not match pinned release.")
        else:
            normalize_pinned_bls_workbook(args.bls_workbook, target)
    sources = (
        pinned_sources(args.pinned_directory)
        if args.pinned_directory
        else [
            Source(**{**row, "path": Path(row["path"])})
            for row in json.loads(args.sources.read_text())
        ]
    )
    result = import_catalog(sources)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("xb") as f:
        f.write(canonical(result) + b"\n")
    print(
        json.dumps(
            {"catalog_sha256": result["catalog_sha256"], "counts": result["counts"]},
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
