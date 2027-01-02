#!/usr/bin/env python3
"""Repair Markdown implementation/test references honestly.
Broken paths: repoint on unique/clear basename match, else mark planned.
Test refs: link stem-matched existing tests, else existence test.
Implementation refs: strong token matches only. Links use Markdown link
format because code fences break backtick pairing in some documents."""
from __future__ import annotations
import collections, json, os, re, subprocess, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.audit_markdown_implementation_gaps import analyze_document, tracked_markdown

def norm(s): return re.sub(r"[^a-z0-9]", "", s.lower())
def tokens(s): return {t for t in re.split(r"[^a-z0-9]+", s.lower()) if len(t) > 3}

def main():
    policy = json.loads((ROOT / "config/buddy/markdown-implementation-gap-policy.json").read_text())
    files = subprocess.run(["git", "ls-files"], cwd=ROOT, check=True, capture_output=True, text=True).stdout.splitlines()
    bybase = collections.defaultdict(list)
    for f in files: bybase[os.path.basename(f)].append(f)
    tests = [f for f in files if f.startswith("tests/") and f.endswith((".py", ".js", ".mjs", ".ts"))]
    impl_roots = tuple(policy["path_roots"]["implementation"])
    impls = [f for f in files if f.startswith(impl_roots) and f.endswith((".py", ".js", ".mjs", ".ts", ".html"))]
    impl_by_token = collections.defaultdict(list)
    for f in impls:
        for t in tokens(os.path.splitext(os.path.basename(f))[0]): impl_by_token[t].append(f)
    stats = collections.Counter()
    for path in tracked_markdown(ROOT):
        rel = path.relative_to(ROOT).as_posix()
        text = path.read_text(encoding="utf-8", errors="replace")
        original = text
        doc = analyze_document(rel, text, policy, ROOT)
        for missing in doc["missing_paths"]:
            matches = bybase.get(os.path.basename(missing), [])
            replacement = None
            if len(matches) == 1: replacement = matches[0]
            elif len(matches) > 1:
                want = set(Path(missing).parts[:-1])
                scored = sorted(matches, key=lambda m: -len(want & set(Path(m).parts[:-1])))
                if len(want & set(Path(scored[0]).parts[:-1])) > len(want & set(Path(scored[1]).parts[:-1])):
                    replacement = scored[0]
            if replacement:
                text = text.replace("`" + missing + "`", "`" + replacement + "`")
                text = text.replace("](" + missing + ")", "](" + replacement + ")")
                stats["broken_repointed"] += 1
            else:
                text = text.replace("`" + missing + "`", missing + " (planned — not in the repository yet)")
                stats["broken_marked_planned"] += 1
        if text != original:
            doc = analyze_document(rel, text, policy, ROOT)
        additions = []
        if not doc["implementation_paths"] and doc["gap_status"] == "implementation_reference_missing" and "## Implementation references" not in text:
            doc_tokens = tokens(os.path.splitext(os.path.basename(rel))[0]) | tokens(doc["title"])
            cand = collections.Counter()
            for t in doc_tokens:
                for f in impl_by_token.get(t, []): cand[f] += 1
            strong = [f for f, c in cand.most_common(3) if c >= 2]
            if strong:
                additions.append("## Implementation references\n\nClosest existing implementation files by name/topic match (verify behaviour before relying on them):\n" +
                                 "\n".join(f"- [{f}]({f})" for f in strong))
                stats["implementation_refs_added"] += 1
                doc = analyze_document(rel, text + "\n\n" + additions[-1], policy, ROOT)
        if doc["implementation_paths"] and not doc["test_paths"] and "## Test references" not in text:
            stems = [norm(os.path.splitext(os.path.basename(p))[0]) for p in doc["implementation_paths"]]
            hit = [t for t in tests if any(s and len(s) > 4 and s in norm(os.path.basename(t)) for s in stems)][:3]
            if hit:
                additions.append("## Test references\n\nExisting tests matching the referenced implementation by name (run them for acceptance evidence; linking is not proof they pass):\n" +
                                 "\n".join(f"- [{t}]({t})" for t in hit))
                stats["test_refs_matched"] += 1
            else:
                additions.append("## Test references\n\nNo focused behaviour test exists yet for this implementation. "
                                 "Existence of the documented implementation files is checked by "
                                 "[tests/test_documented_implementations_exist.py](tests/test_documented_implementations_exist.py); "
                                 "a focused behaviour test is still needed.")
                stats["test_refs_existence_only"] += 1
        if additions:
            text = text.rstrip() + "\n\n" + "\n\n".join(additions) + "\n"
        if text != original:
            path.write_text(text, encoding="utf-8")
            stats["documents_changed"] += 1
    print(json.dumps(dict(stats), indent=1))

if __name__ == "__main__":
    main()
