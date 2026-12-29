"""Author bounded, review-required exercises for explicitly mapped metadata records.

No source media, text, data, or code is fetched. Metadata IDs identify subject
associations only. Original prompts and integer answer keys are emitted to a
separate candidate manifest, never promoted or written into the canonical catalog.
"""

import argparse
import calendar
import json
from collections import Counter
from dataclasses import asdict

from buddy.learning.bootcamp_readiness import (
    Exercise,
    classify,
    digest,
    key,
    lesson_revision,
)
from buddy.learning.course_track_registry import load_course_lessons

GENERATOR_VERSION = "dreamco-hydrator-v1"
TRACK = "freecodecamp-video-catalog"
# Explicit, narrow subject associations from the repository's metadata index.
# No fuzzy match of titles, objectives, or arbitrary user-provided content.
MAPPINGS = {
    "fcc-video-zwBMp1U6FII": "month-days",
    "fcc-video-m7ZYJkvWwlE": "fifo",
    "fcc-video-l7-f9gS8VOs": "sort",
    "fcc-video-k1IaYPGel3s": "lifo",
    "fcc-video-ba7e4mksR5I": "sort",
    "fcc-video-bK7I79hcm08": "priority",
    "fcc-video-O1KeXo8lE8A": "lifo",
    "fcc-video-KsoUiNv1SZA": "binary-search",
    "fcc-video-GpOO5iKzOmY": "json-object",
    "fcc-video-Gj5qBheGOEo": "lifo",
    "fcc-video-F95z5Wxd9ks": "hash-bucket",
    "fcc-video-B-k76DMOj2k": "json-object",
    "fcc-video-Aagf3RyK3Lw": "tree-height",
    "fcc-video-5cU1ILGy6dM": "tree-lookup",
}


def template_for(row):
    if (
        row.track_id != TRACK
        or row.content_status != "metadata_only"
        or row.category != "programming_education"
        or row.lesson_id != f"fcc-video-{row.source_video_id}"
    ):
        return None
    return MAPPINGS.get(row.lesson_id)


def task(template, slot):
    """Original, language-neutral exercises on synthetic data; no code execution."""
    a = 100 + slot * 10
    b, c, d = a + 7, a + 2, a + 5
    if template == "month-days":
        year = 2020 + slot
        return (
            f"Use the Gregorian calendar. How many days are in February {year}?",
            calendar.monthrange(year, 2)[1],
        )
    if template == "fifo":
        return (
            f"An initially empty FIFO queue receives {a}, {b}, {c} in order. Remove its first item, append {d}, then remove its first item again. What value is removed on the second removal?",
            b,
        )
    if template == "lifo":
        return (
            f"An empty LIFO stack receives {a}, {b}, {c} in order. Pop once, push {d}, pop once, then pop again. What value is returned by the final pop?",
            b,
        )
    if template == "sort":
        values = [b, a, d, c, b]
        return (
            f"Sort {values} numerically in ascending order, retaining duplicates. What integer is at zero-based index 2?",
            sorted(values)[2],
        )
    if template == "priority":
        return (
            f"Three jobs have (priority, id) pairs [(3, {a}), (1, {b}), (2, {c})]. The scheduler removes the smallest numeric priority first. Which job ID is removed second?",
            c,
        )
    if template == "binary-search":
        values = [a + i * 3 for i in range(9)]
        index = slot % len(values)
        return (
            f"The sorted distinct integers are {values}. Find {values[index]} by binary search. What is its zero-based index?",
            index,
        )
    if template == "json-object":
        payload = json.dumps(
            {"items": [{"quantity": a}, {"quantity": b}], "ignored": c}
        )
        return (
            f"Given JSON data {payload}, sum only the quantity fields inside items. What integer is the sum?",
            a + b,
        )
    if template == "hash-bucket":
        return (
            f"A hash table has 11 buckets numbered 0 through 10. The bucket function is h(k) = k mod 11. How many of the keys [{a}, {a + 11}, {a + 22}, {b}, {c}] share the bucket of key {a}?",
            3,
        )
    if template == "tree-height":
        return (
            f"Insert the keys [{b}, {a}, {d}, {c}] into an empty binary search tree without balancing. Smaller goes left, larger right. What is the resulting tree height measured in edges?",
            3,
        )
    if template == "tree-lookup":
        return (
            f"A binary search tree is built by inserting [{b}, {a}, {d}, {c}] in order with smaller keys on the left. What integer is the parent of {c}?",
            d,
        )
    raise ValueError("unmapped exercise template")


def candidate(row):
    template = template_for(row)
    if template is None:
        raise ValueError("lesson not explicitly mapped")
    # Unique, stable input namespace per mapped source ID.
    slot = sorted(MAPPINGS).index(row.lesson_id)
    prompt, answer = task(template, slot)
    prompt += " Return exactly one JSON integer, without prose."
    revision = lesson_revision(row)
    source_id = f"{GENERATOR_VERSION}:{key(row)}"
    source = json.dumps(
        {
            "generator": GENERATOR_VERSION,
            "lesson_key": key(row),
            "revision": revision,
            "subject_association_id": row.source_video_id,
            "template": template,
            "prompt": prompt,
            "expected_integer": answer,
            "source_material": "original synthetic exercise; metadata association only",
        },
        sort_keys=True,
        separators=(",", ":"),
    )
    exercise = Exercise(
        key(row), revision, source_id, digest(source.encode()), prompt, answer
    )
    return {
        "exercise": asdict(exercise),
        "exercise_sha256": exercise.fingerprint(),
        "source_document": source,
        "evaluator": "exact_json_integer_v1",
        "rights_status": "review_required",
        "catalog_state": classify(row, exercise, source.encode()),
        "approved": False,
    }


def build_manifest(lessons=None, *, limit=10, offset=0):
    if (
        type(limit) is not int
        or not 1 <= limit <= 50
        or type(offset) is not int
        or offset < 0
    ):
        raise ValueError("limit must be 1..50 and offset must be nonnegative")
    rows = list(load_course_lessons() if lessons is None else lessons)
    if not rows or len({key(r) for r in rows}) != len(rows):
        raise ValueError("catalog empty or duplicate canonical lesson")
    metadata = [r for r in rows if r.content_status == "metadata_only"]
    mapped = sorted((r for r in metadata if template_for(r)), key=key)
    batch = mapped[offset : offset + limit]
    remaining = Counter(r.track_id for r in metadata if template_for(r) is None)
    return {
        "schema": "dreamco.bootcamp_candidate_manifest.v1",
        "catalog_records": len(rows),
        "metadata_records": len(metadata),
        "mapped_candidate_count": len(mapped),
        "unmapped_metadata_count": len(metadata) - len(mapped),
        "unmapped_metadata_by_track": dict(sorted(remaining.items())),
        "other_catalog_records_not_in_scope": len(rows) - len(metadata),
        "batch_offset": offset,
        "batch_count": len(batch),
        "next_offset": (
            offset + len(batch) if offset + len(batch) < len(mapped) else None
        ),
        "training_started": False,
        "promoted_count": 0,
        "candidates": [candidate(r) for r in batch],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, default=10)
    parser.add_argument("--offset", type=int, default=0)
    args = parser.parse_args()
    # stdout only: caller can keep a private candidate manifest separately.
    print(
        json.dumps(
            build_manifest(limit=args.limit, offset=args.offset),
            indent=2,
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    main()
