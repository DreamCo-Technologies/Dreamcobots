from __future__ import annotations

import os
import unittest
from unittest.mock import patch

from buddy.hustler_rnd.collectors import ResearchCollectors

PUBMED_XML = b"""<PubmedArticleSet><PubmedArticle><MedlineCitation><PMID>123</PMID><Article>
<ArticleTitle>A title</ArticleTitle><Abstract>
<AbstractText Label="METHODS">First part.</AbstractText>
<AbstractText Label="RESULTS">Second part.</AbstractText>
</Abstract></Article></MedlineCitation></PubmedArticle></PubmedArticleSet>"""


class Response:
    status = 200

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        return False

    def read(self, _limit):
        return PUBMED_XML


class PubMedCollectorTests(unittest.TestCase):
    def test_pubmed_sections_are_separated_by_real_newlines(self):
        collectors = ResearchCollectors(opener=lambda *_args, **_kwargs: Response())
        with (
            patch.dict(os.environ, {"NCBI_EMAIL": "test@example.invalid"}),
            patch.object(collectors, "_require_source_authorization"),
            patch.object(collectors._ncbi_rate, "wait"),
        ):
            record = collectors.pubmed_abstracts(["123"])["records"][0]
        self.assertEqual(record["abstract"], "METHODS: First part.\nRESULTS: Second part.")
        self.assertTrue(record["finding"].startswith("A title\nMETHODS"))
        self.assertIs(record["training_eligible"], False)


if __name__ == "__main__":
    unittest.main()
