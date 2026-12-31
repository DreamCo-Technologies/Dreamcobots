"""Contract and behaviour tests for the Agent Warehouse page (docs/AGENT_WAREHOUSE_SPEC.md)."""

import json
import subprocess
import unittest
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "website" / "agent-warehouse.html"
NAV = ROOT / "website" / "nav.js"


class ScriptCollector(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.scripts = {}
        self.current = None

    def handle_starttag(self, tag, attrs):
        if tag == "script":
            self.current = dict(attrs).get("id")
            if self.current:
                self.scripts[self.current] = ""

    def handle_endtag(self, tag):
        if tag == "script":
            self.current = None

    def handle_data(self, data):
        if self.current:
            self.scripts[self.current] += data


def scripts():
    collector = ScriptCollector()
    collector.feed(PAGE.read_text(encoding="utf-8"))
    return collector.scripts


def run_core(body):
    code = (
        scripts()["aw-core"]
        + f"\nconst W = AgentWarehouse;\nconsole.log(JSON.stringify((() => {{ {body} }})()));"
    )
    out = subprocess.run(
        ["node", "-"],
        input=code,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    if out.returncode:
        raise AssertionError(out.stderr)
    return json.loads(out.stdout)


class AgentWarehouseStaticTests(unittest.TestCase):
    def setUp(self):
        self.html = PAGE.read_text(encoding="utf-8")

    def test_nav_links_the_warehouse_without_replacing_buddy_command_center(self):
        nav = NAV.read_text(encoding="utf-8")
        self.assertIn("href: 'agent-warehouse.html'", nav)
        self.assertIn("href: 'buddy-command-center.html'", nav)
        self.assertIn(
            "/agent-warehouse.html</loc>",
            (ROOT / "website/sitemap.xml").read_text(encoding="utf-8"),
        )
        self.assertIn('<script src="nav.js">', self.html)

    def test_no_credentials_writes_or_html_injection(self):
        for bad in (
            "innerHTML",
            "Authorization",
            "ghp_",
            "github_pat_",
            "Bearer ",
            "eval(",
            "method:",
        ):
            self.assertNotIn(bad, self.html)

    def test_handoff_disclosure(self):
        self.assertIn("does not control them directly", self.html)
        self.assertIn("Muse executes its assigned task directly", self.html)
        self.assertIn("Sample assignment — live GitHub data unavailable", self.html)


class AgentWarehouseLogicTests(unittest.TestCase):
    def test_scripts_parse(self):
        found = scripts()
        self.assertEqual(set(found), {"aw-core", "aw-app"})
        for name, code in found.items():
            out = subprocess.run(
                ["node", "--check", "-"],
                input=code,
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(out.returncode, 0, name + out.stderr)

    def test_five_agents_with_distinct_seeds(self):
        rows = run_core("return W.AGENTS.map(a => [a.name, a.seed.number]);")
        self.assertEqual(
            [n for n, _ in rows],
            ["Muse", "ChatGPT / Codex", "Claude", "Google Antigravity", "Grok"],
        )
        self.assertEqual(len({n for _, n in rows}), 5)

    def test_counts_keep_the_full_issue_total(self):
        rows = run_core(
            "return W.counts([{draft:true},{draft:false},{draft:true}], 2062);"
        )
        self.assertEqual(rows, {"prs": 3, "draft": 2, "ready": 1, "issues": 2062})

    def test_prompt_and_record_link(self):
        r = run_core(
            """
          const a = W.agentById('grok');
          const t = {number: 42, kind: 'issue', title: 'Fix the <thing> & more', blockers: 'waiting'};
          return {p: W.buildPrompt(a, t), u: W.recordUrl(a, t), rules: W.RULES, b: W.branchFor(a, t)};
        """
        )
        self.assertEqual(len(r["rules"]), 5)
        for rule in r["rules"]:
            self.assertIn(rule, r["p"])
        self.assertIn(
            "https://github.com/DreamCo-Technologies/Dreamcobots/issues/42", r["p"]
        )
        self.assertEqual(r["b"], "grok/42-fix-the-thing-more")
        self.assertIn("work only on this assignment", r["p"])
        url = urlsplit(r["u"])
        self.assertEqual(url.path, "/DreamCo-Technologies/Dreamcobots/issues/new")
        query = parse_qs(url.query)
        self.assertIn("#42", query["title"][0])
        self.assertIn("Fix the <thing> & more", query["body"][0])

    def test_one_owner_rule_and_persistence(self):
        r = run_core(
            """
          const item = {number: 7, kind: 'pr', title: 't', branch: 'x/7', state: 'open'};
          const one = W.assign({}, 'muse', item, 'now');
          const dup = W.assign(one.store, 'grok', item, 'now');
          const sameBranch = W.assign(one.store, 'grok', {...item, number: 8}, 'now');
          const closed = W.assign({}, 'grok', {...item, state: 'closed'}, 'now');
          const back = W.parseStore(JSON.stringify(one.store));
          const cleared = W.clear(back, 'muse');
          return [one.ok, dup.ok, sameBranch.ok, closed.ok, back.muse.number, Object.keys(cleared.store).length];
        """
        )
        self.assertEqual(r, [True, False, False, False, 7, 0])

    def test_bad_storage_is_ignored(self):
        r = run_core(
            """return ['{oops', 'null', '[]', '{"muse":{"number":"1"},"evil":{"number":1,"kind":"pr"}}'].map(W.parseStore);"""
        )
        self.assertEqual(r, [{}, {}, {}, {}])

    def test_ci_is_never_guessed(self):
        r = run_core(
            """
          const c = (conclusion, status='completed', name='x', head_sha='abc') => ({name, status, conclusion, head_sha});
          const s = (list, total=list.length, st=[]) => W.summarizeCi('abc', list, total, st).state;
          return [s([c('success'), c('skipped')]), s([c('success'), c('failure')]), s([c(null, 'queued')]),
                  s([]), s([c('success')], 5), s([c('success'), c('cancelled')]), s([c('success','completed','x','old')]),
                  s([c('success')], 1, [{context:'y', state:'error'}]),
                  W.summarizeCi('abc', [c('success','completed','trusted-code')], 1, []).gates.map(g => g.state)];
        """
        )
        self.assertEqual(
            r,
            [
                "passing",
                "failing",
                "pending",
                "unknown",
                "unknown",
                "unknown",
                "unknown",
                "failing",
                ["passing", "not run"],
            ],
        )

    def test_search(self):
        r = run_core(
            "const i={number:123,title:'Fix Login',branch:'a/b'}; return ['#12','login','a/b','zzz'].map(q=>W.matches(i,q));"
        )
        self.assertEqual(r, [True, True, True, False])


if __name__ == "__main__":
    unittest.main()
