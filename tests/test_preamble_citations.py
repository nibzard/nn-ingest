# ABOUTME: Tests for the preamble citation extractor (network-science enrichment prototype).
# ABOUTME: Uses real NN preamble/Article-1 text fixtures; covers extraction, kind inference, and live fetch.
from __future__ import annotations

import unittest
from pathlib import Path

from nn_ingest.analysis.preamble_citations import (
    PreambleCitation,
    extract_citations,
    extract_from_html,
    normalize_year,
)

FIXTURES = Path(__file__).parent / "fixtures"


def load(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def has(cites: list[PreambleCitation], year: int, issue: int) -> PreambleCitation | None:
    for c in cites:
        if c.year == year and c.issue == issue:
            return c
    return None


class NormalizeYearTests(unittest.TestCase):
    def test_two_digit_century_2000(self) -> None:
        self.assertEqual(normalize_year("25"), 2025)

    def test_two_digit_century_1900(self) -> None:
        self.assertEqual(normalize_year("90"), 1990)
        self.assertEqual(normalize_year("13"), 2013)

    def test_four_digit_passthrough(self) -> None:
        self.assertEqual(normalize_year("2025"), 2025)
        self.assertEqual(normalize_year("1992"), 1992)


class ExtractCitationsTests(unittest.TestCase):
    def test_finds_legal_basis_as_based_on(self) -> None:
        # Uredba cites its enabling statute: "Na temelju ... Zakona ... (NN broj 67/25)"
        cites = extract_citations(load("preamble_2025_114_1654.txt"))
        c = has(cites, 2025, 67)
        self.assertIsNotNone(c, "expected citation 67/2025 (enabling statute)")
        self.assertEqual(c.kind, "based_on")

    def test_finds_amendment_target_in_article_1(self) -> None:
        # Amendment acts declare their target in Članak 1: "...mijenja Pravilnik ... (NN broj 134/13)"
        cites = extract_citations(load("preamble_2026_1_3.txt"))
        c = has(cites, 2013, 134)
        self.assertIsNotNone(c, "expected amendment target 134/2013")
        self.assertEqual(c.kind, "amends")

    def test_finds_consolidated_history_cluster(self) -> None:
        # Supplement act cites the base law (48/22) plus its full prior amendment history.
        cites = extract_citations(load("preamble_2024_128_2137.txt"))
        self.assertIsNotNone(has(cites, 2022, 48), "base law 48/2022")
        self.assertIsNotNone(has(cites, 2015, 30), "history point 30/2015")
        self.assertIsNotNone(has(cites, 2022, 151), "history point 151/2022")
        self.assertGreaterEqual(len(cites), 5)

    def test_multiple_based_on_bases(self) -> None:
        cites = extract_citations(load("preamble_2026_4_23.txt"))
        self.assertIsNotNone(has(cites, 2013, 80))
        self.assertIsNotNone(has(cites, 2025, 74))

    def test_excludes_administrative_tokens(self) -> None:
        text = (
            "Klasa: 011-01/24-04/01, Urbroj: 50301-05/14-25-7. "
            "Na temelju članka 5. Zakona o igrama na sreću (»Narodne novine«, broj 80/13), "
            "napajanje 220 V, 50/60 Hz."
        )
        cites = extract_citations(text)
        issues = {(c.year, c.issue) for c in cites}
        self.assertIn((2013, 80), issues)
        self.assertNotIn((2024, 4), issues)   # klasa fragment 04/01
        self.assertNotIn((2014, 5), issues)   # urbroj fragment 05/14
        self.assertNotIn((2060, 50), issues)  # 50/60 Hz

    def test_self_issue_excluded(self) -> None:
        text = "NN 114/2025. Na temelju članka 1. Zakona (»Narodne novine«, broj 67/25)."
        cites = extract_citations(text, self_issue_year=(2025, 114))
        issues = {(c.year, c.issue) for c in cites}
        self.assertIn((2025, 67), issues)
        self.assertNotIn((2025, 114), issues)


class KindInferenceTests(unittest.TestCase):
    def test_keyword_to_kind(self) -> None:
        cases = {
            "Na temelju članka 3. Zakona (»Narodne novine«, broj 47/23).": "based_on",
            "Ovim se pravilnikom dopunjuje Pravilnik (»Narodne novine«, broj 47/23).": "amends",
            "Ovaj se propis mijenja (»Narodne novine«, broj 47/23).": "amends",
            "U svezi s odredbama (»Narodne novine«, broj 47/23).": "cites",
        }
        for text, expected in cases.items():
            cites = extract_citations(text)
            self.assertTrue(cites, f"no citation parsed for: {text}")
            self.assertEqual(cites[0].kind, expected, f"kind for: {text}")


class HtmlPipelineTests(unittest.TestCase):
    def test_extract_from_html_strips_tags_and_segments(self) -> None:
        html = (
            "<html><body><div>Upute</div>"
            "<p>NN 1/2026 (2.1.2026.), Naslov</p>"
            "<p>Na temelju članka 2. Zakona (»Narodne novine«, broj 67/25).</p>"
            "<h3>Članak 2.</h3><p>osten</p></body></html>"
        )
        cites = extract_from_html(html, self_issue_year=(2026, 1))
        self.assertIsNotNone(has(cites, 2025, 67))


class LiveFetchE2ETests(unittest.TestCase):
    def test_fetch_and_extract_recent_act(self) -> None:
        from nn_ingest.analysis.preamble_citations import fetch_html

        html = fetch_html(2026, 4, 23)  # real NN HTML embodiment
        cites = extract_from_html(html, self_issue_year=(2026, 4))
        self.assertGreaterEqual(len(cites), 1, "expected at least one citation from a live NN act")


if __name__ == "__main__":
    unittest.main()
