"""Offline regression tests for original overview provenance and rich content."""
from __future__ import annotations

import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build_site
import guide_content as gc
import test_catalog as fixtures

ParsedHTML = fixtures.ParsedHTML
sample_paper = fixtures.sample_paper


def imported_guide(pid="arxiv-2401.00001"):
    guide = {"id": pid, "basis": "alphaxiv-overview", "source": {"name": "alphaXiv", "arxiv": "2401.00001", "languages": {}}}
    for language in ("en", "zh"):
        body = '<h2>Original heading</h2><p>' + (("The original overview describes the method and its evidence. " * 6) if language == "en" else ("原导读说明研究方法与实验证据。" * 12)) + '</p><table><tr><th>Model</th><th>Score</th></tr><tr><td>A</td><td>42.5</td></tr></table><math xmlns="http://www.w3.org/1998/Math/MathML"><msup><mi>x</mi><mn>2</mn></msup></math>'
        guide[language] = {"summary": "Original excerpt." if language == "en" else "原文摘录。", "html": body}
        guide["source"]["languages"][language] = {"url": "https://www.alphaxiv.org/" + ("zh/" if language == "zh" else "") + "abs/2401.00001", "sha256": gc.content_hash(body), "checkedAt": "2026-12-06T00:00:00+00:00", "kind": "alphaxiv"}
    return guide


def independent_guide(pid="arxiv-2401.00001"):
    guide = imported_guide(pid)
    guide.update(basis="paper", format="longform-v1")
    guide["source"] = {
        "name": "Official conference paper", "url": "https://openaccess.thecvf.com/paper.pdf",
        "paperSha256": "a" * 64, "checkedAt": "2026-12-06T00:00:00+00:00",
        "languages": {lang: {"sha256": gc.content_hash(guide[lang]["html"])} for lang in ("en", "zh")},
    }
    return guide


class RichOverviewTests(unittest.TestCase):
    def test_independent_longform_keeps_rich_body_and_own_provenance(self):
        paper = sample_paper()
        paper["guide"] = independent_guide()
        page = build_site.paper_page(paper, {"sample": {"name": "Sample"}})
        self.assertEqual(page.count("Original heading"), 2)
        self.assertEqual(page.count("<table>"), 2)
        self.assertIn("Official conference paper", page)
        self.assertIn("independently based", page)
        self.assertNotIn('data-guide-origin="alphaxiv"', page)
        self.assertFalse(gc.is_imported(paper["guide"]))
        self.assertTrue(gc.is_rich(paper["guide"]))

    def test_sanitizer_removes_execution_and_keeps_paper_semantics(self):
        raw = '<h2 onclick="bad()">Method</h2><script>alert(1)</script><iframe src="https://evil.test"></iframe><a href="javascript:alert(1)">unsafe</a><img src="https://paper-assets.alphaxiv.org/figure.png" onerror="bad()" alt="A figure"><table><tr><td>42.5</td></tr></table><math><mfrac><mi>x</mi><mn>2</mn></mfrac></math>'
        rendered = gc.sanitize_html(raw)
        parsed = ParsedHTML(rendered)
        self.assertFalse(any(tag in ("script", "iframe") for tag, _ in parsed.elements))
        self.assertFalse(any(key.startswith("on") for _, attrs in parsed.elements for key in attrs))
        self.assertFalse(any("javascript:" in url for _, _, url in parsed.references))
        self.assertIn("42.5", rendered)
        self.assertTrue({"table", "math", "mfrac", "img"} <= {tag for tag, _ in parsed.elements})
        self.assertIn('loading="lazy"', rendered)
        self.assertEqual(gc.sanitize_html(rendered), rendered)

    def test_static_page_has_both_complete_languages_and_correct_attribution(self):
        paper = sample_paper()
        paper["guide"] = imported_guide()
        page = build_site.paper_page(paper, {"sample": {"name": "Sample"}})
        self.assertIn('data-guide-origin="alphaxiv"', page)
        self.assertIn('data-guide-content="zh"', page)
        self.assertNotIn("independently based", page)
        self.assertEqual(page.count("Original heading"), 2)
        self.assertEqual(page.count("<table>"), 2)
        self.assertEqual(page.count("<math"), 2)
        self.assertIn("https://www.alphaxiv.org/zh/abs/2401.00001#overview", page)

    def test_imported_static_page_escapes_source_body_and_attributes(self):
        paper = sample_paper()
        guide = imported_guide()
        guide["en"]["html"] += '<img src=x onerror="bad()"><script id="injected">bad()</script>'
        paper["guide"] = guide
        parsed = ParsedHTML(build_site.paper_page(paper, {"sample": {"name": "Sample"}}))
        self.assertNotIn("injected", parsed.ids)
        self.assertFalse(any("onerror" in attrs for _, attrs in parsed.elements))


class ImportedCatalogTests(unittest.TestCase):
    setUp = fixtures.StrictCatalogFixtureTests.setUp
    write_fixture = fixtures.StrictCatalogFixtureTests.write_fixture
    catalog = fixtures.StrictCatalogFixtureTests.catalog

    def test_independent_longform_validation_preserves_rich_content(self):
        self.paper["guide"] = independent_guide(self.pid)
        self.write_fixture()
        catalog, errors = self.catalog()
        self.assertEqual(errors, [])
        self.assertEqual(catalog["papers"][0]["guide"], self.paper["guide"])

    def test_independent_longform_requires_source_and_unchanged_bodies(self):
        self.paper["guide"] = independent_guide(self.pid)
        self.paper["guide"]["source"]["paperSha256"] = ""
        self.write_fixture()
        with self.assertRaisesRegex(ValueError, "paper checksum"):
            self.catalog()
        self.paper["guide"] = independent_guide(self.pid)
        self.paper["guide"]["zh"]["html"] += "Changed."
        self.write_fixture()
        with self.assertRaisesRegex(ValueError, "longform checksum"):
            self.catalog()
        self.paper["guide"] = independent_guide(self.pid)
        self.paper["guide"]["source"]["name"] = "alphaXiv"
        self.write_fixture()
        with self.assertRaisesRegex(ValueError, "independent longform source"):
            self.catalog()

    def test_imported_guide_validates_without_legacy_three_part_rewrite(self):
        self.paper["guide"] = imported_guide(self.pid)
        self.write_fixture()
        catalog, errors = self.catalog()
        self.assertEqual(errors, [])
        self.assertEqual(catalog["papers"][0]["guide"], self.paper["guide"])

    def test_imported_guide_rejects_wrong_paper_and_changed_original(self):
        self.paper["guide"] = imported_guide(self.pid)
        self.paper["guide"]["source"]["arxiv"] = "2401.99999"
        self.write_fixture()
        with self.assertRaisesRegex(ValueError, "Mismatched alphaXiv"):
            self.catalog()
        self.paper["guide"] = imported_guide(self.pid)
        self.paper["guide"]["en"]["html"] += "Changed original."
        self.write_fixture()
        with self.assertRaisesRegex(ValueError, "checksum"):
            self.catalog()

    def test_imported_guide_rejects_false_source_and_missing_translation(self):
        self.paper["guide"] = imported_guide(self.pid)
        self.paper["guide"]["source"]["languages"]["en"]["url"] = "https://example.org/abs/2401.00001"
        self.write_fixture()
        with self.assertRaisesRegex(ValueError, "Invalid en alphaXiv source"):
            self.catalog()
        self.paper["guide"] = imported_guide(self.pid)
        self.paper["guide"]["zh"]["html"] = ""
        self.write_fixture()
        with self.assertRaisesRegex(ValueError, "Missing zh alphaXiv overview"):
            self.catalog()
