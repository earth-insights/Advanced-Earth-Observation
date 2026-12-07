"""Offline tests for catalog integrity, rendering safety, and static navigation.

Run from the repository root with ``python -m unittest discover -s tests -v``.
The real-source tests derive counts from maintained Markdown rather than freezing
the collection at a particular number of papers or research themes.
"""
from __future__ import annotations

import contextlib
from datetime import date, datetime, timezone
from html.parser import HTMLParser
import io
import json
from pathlib import Path
import re
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from urllib.parse import unquote, urlparse
import xml.etree.ElementTree as ET


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build_site  # noqa: E402
import sync_catalog  # noqa: E402
import guide_content  # noqa: E402
import sync_affiliations  # noqa: E402


class ParsedHTML(HTMLParser):
    """Collect actual DOM attributes/text rather than matching escaped strings."""

    def __init__(self, source):
        super().__init__(convert_charrefs=True)
        self.references = []
        self.ids = set()
        self.elements = []
        self.jsonld = []
        self._jsonld = None
        self.feed(source)
        self.close()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        self.elements.append((tag, attrs))
        if attrs.get("id"):
            self.ids.add(attrs["id"])
        for attribute in ("href", "src"):
            if attribute in attrs:
                self.references.append((tag, attribute, attrs[attribute]))
        if tag == "script" and attrs.get("type") == "application/ld+json":
            self._jsonld = []

    def handle_data(self, data):
        if self._jsonld is not None:
            self._jsonld.append(data)

    def handle_endtag(self, tag):
        if tag == "script" and self._jsonld is not None:
            self.jsonld.append(json.loads("".join(self._jsonld)))
            self._jsonld = None


def sample_paper(pid="arxiv-2401.00001"):
    return {
        "id": pid,
        "title": "A small remote sensing study",
        "year": 2024,
        "venue": "arXiv",
        "arxiv": "2401.00001",
        "authors": ["First Author", "Second Author"],
        "published": "2024-01-02T12:00:00Z",
        "doi": "10.1234/example",
        "abstract": "An independently sourced test abstract.",
        "abstractSource": "arXiv metadata (CC0)",
        "metadataSource": "https://arxiv.org/abs/2401.00001",
        "alphaXivUrl": "https://www.alphaxiv.org/abs/2401.00001",
        "links": [{"label": "Paper", "url": "https://www.alphaxiv.org/abs/2401.00001"}],
        "topics": ["sample"],
        "sourceOrder": 1,
        "guide": {
            "id": pid,
            "basis": "abstract",
            "en": {"question": "The research question?", "method": "The method.", "contribution": "The contribution."},
            "zh": {"question": "研究问题？", "method": "研究方法。", "contribution": "研究贡献。"},
        },
    }


class SafetyAndOrderingTests(unittest.TestCase):
    def test_affiliations_are_escaped_without_a_visible_source_link(self):
        paper = sample_paper()
        paper['affiliations'] = ['Research Institute <script id="attack">x</script> & University']
        paper['affiliationSource'] = {'url': 'https://arxiv.org/html/2401.00001'}
        page = build_site.paper_page(paper, {'sample': {'name': 'Sample'}})
        parsed = ParsedHTML(page)
        self.assertNotIn('attack', parsed.ids)
        self.assertIn('affiliation-list', page)
        self.assertIn('&amp; University', page)
        self.assertNotIn('affiliation-source', page)

    def test_affiliation_extraction_excludes_funders_contacts_and_author_names(self):
        html = '''<h1 class="ltx_title_document">Paper<span class="ltx_note"><span class="ltx_note_content">A. Author is with the Example University (e-mail: a@example.org).</span></span></h1>
        <div class="ltx_authors"><span class="ltx_role_affiliation">Another University<a href="https://project.org">Project</a> https://project.org</span>
        <span class="ltx_role_affiliation">First Author, Second Author</span>
        <span class="ltx_note_content">This work was funded by the Research Council.</span></div>'''
        names, digest = sync_affiliations.extract_affiliations(html)
        self.assertEqual(names, ['Another University', 'Example University'])
        self.assertRegex(digest, r'^[0-9a-f]{64}$')

    def test_numbered_institution_rows_are_separated_from_authors(self):
        html = '<div class="ltx_authors"><span class="ltx_personname">First Author<sup>1</sup> Second Author<sup>2</sup><br/><sup>1</sup>Example University <sup>2</sup>Another Research Institute</span></div>'
        names, _ = sync_affiliations.extract_affiliations(html, ['First Author','Second Author'])
        self.assertEqual(names, ['Example University','Another Research Institute'])

    def test_ieee_notes_separate_multiple_author_affiliation_statements(self):
        html = '<div class="ltx_authors">Authors<span class="ltx_note_content">First Author is with the Example University; Second Author is with Another Research Institute, Third Author is with Third University.</span></div>'
        names, _ = sync_affiliations.extract_affiliations(html)
        self.assertEqual(names, ['Example University','Another Research Institute','Third University'])

    def test_first_page_bottom_affiliations_do_not_include_body_or_funders(self):
        html = '''<article><div class="ltx_authors">First Author</div>
        <div class="ltx_abstract">A collaboration with Unrelated University.</div>
        <div class="ltx_logical-block ltx_align_bottom"><p class="ltx_p"><sup>1</sup>Cornell University</p>
        <p class="ltx_p">This work was funded by the Research Council.</p></div>
        <section><p>Previous work at Stanford University.</p></section></article>'''
        self.assertEqual(sync_affiliations.extract_affiliations(html)[0], ['Cornell University'])

    def test_address_soft_wraps_keep_one_institution_and_remove_contact(self):
        html = '''<article><div class="ltx_authors">First Author</div>
        <span class="ltx_role_address"><span class="ltx_contact_name">Address:</span>
        Department of Geography,<br/>University of Hong Kong, China</span></article>'''
        self.assertEqual(sync_affiliations.extract_affiliations(html)[0], ['Department of Geography, University of Hong Kong, China'])

    def test_explicit_university_aliases_and_company_names_are_not_discarded(self):
        html = '''<div class="ltx_authors"><span class="ltx_role_affiliation">Politecnico di Torino</span>
        <span class="ltx_role_affiliation">CINI</span><span class="ltx_role_affiliation">Aspia Space Ltd.</span></div>'''
        self.assertEqual(sync_affiliations.extract_affiliations(html)[0], ['Politecnico di Torino', 'CINI', 'Aspia Space Ltd'])

    def test_turkish_author_identity_is_preserved(self):
        self.assertEqual(sync_affiliations.normalize_identity('A. Aydın Alatan'), sync_affiliations.normalize_identity('A. Aydin Alatan'))

    def test_publisher_deposit_affiliations_use_the_publication_and_doi(self):
        paper = {'title': 'One Paper', 'doi': '10.1234/example', 'authors': ['First Author']}
        response = SimpleNamespace(status_code=200, url='https://api.crossref.org/works/10.1234/example',
                                   json=lambda: {'message': {'title': ['One Paper'], 'author': [{'given': 'First', 'family': 'Author', 'affiliation': [{'name': 'Example University; Research Lab &amp; Institute'}]}]}})
        row, status = sync_affiliations.publisher_affiliations(paper, lambda url: response)
        self.assertEqual(row['names'], ['Example University', 'Research Lab & Institute'])
        self.assertEqual(row['source']['url'], response.url)
        self.assertEqual(status['status'], 'verified-paper-frontmatter')

    def test_publisher_fallback_rejects_mismatches_and_records_http_failures(self):
        paper = {'title': 'One Paper', 'doi': '10.1234/example', 'authors': ['First Author']}
        mismatch = SimpleNamespace(status_code=200, url='https://api.crossref.org/works/10.1234/example',
                                   json=lambda: {'message': {'title': ['Different Paper'], 'author': [{'given': 'Wrong', 'family': 'Author', 'affiliation': [{'name': 'Wrong University'}]}]}})
        row, status = sync_affiliations.publisher_affiliations(paper, lambda url: mismatch)
        self.assertIsNone(row)
        self.assertEqual(status['attemptedSources'][0]['status'], 'identity-review')
        row, status = sync_affiliations.publisher_affiliations(paper, lambda url: SimpleNamespace(status_code=429))
        self.assertIsNone(row)
        self.assertEqual(status['attemptedSources'][0]['status'], 429)
    def test_abstract_display_unwraps_prose_formatting_and_keeps_source_safe(self):
        source = r"We introduce \textit{CityGPT} and \textbf{nested \emph{SWFT}}; $x_{t}$ <script>x</script>."
        display = build_site.abstract_text(source)
        self.assertEqual(display, 'We introduce CityGPT and nested SWFT; $x_{t}$ <script>x</script>.')
        self.assertIn(r'\textit{CityGPT}', source)
        self.assertNotIn('<script>', build_site.esc(display))

    def test_public_urls_reject_active_local_and_credential_schemes(self):
        rejected = [None, "", "javascript:alert(1)", "data:text/html,<script>x</script>",
                    "file:///etc/passwd", "//example.org/paper", "https:///paper",
                    "https://name:secret@example.org/", "https://name@example.org/"]
        for value in rejected:
            with self.subTest(value=value):
                self.assertFalse(sync_catalog.public_url(value))
                with self.assertRaises(ValueError):
                    build_site.link(value, "Paper")
        for value in ("https://arxiv.org/abs/2401.00001", "http://example.org/path?q=a&v=2#part"):
            self.assertTrue(sync_catalog.public_url(value))

    def test_links_escape_attribute_values_and_labels(self):
        value = 'https://example.org/?q="quoted"&next=<tag>'
        label = '<img src=x onerror="alert(1)">'
        parsed = ParsedHTML(build_site.link(value, label))
        self.assertEqual([tag for tag, _ in parsed.elements], ["a"])
        attrs = parsed.elements[0][1]
        self.assertEqual(attrs["href"], value)
        self.assertEqual(attrs["rel"], "noopener noreferrer")
        self.assertNotIn("onerror", attrs)

    def test_repository_year_then_arxiv_id_then_source_order(self):
        rows = [
            {"year": 2025, "arxiv": None, "sourceOrder": 1, "id": "year-only"},
            {"year": 2024, "arxiv": "2501.10000", "sourceOrder": 9, "id": "venue-year-wins"},
            {"year": 2025, "arxiv": "2301.10000", "sourceOrder": 8, "id": "first-id-later-row"},
            {"year": 2025, "arxiv": "2301.10000", "sourceOrder": 2, "id": "first-id-first-row"},
            {"year": 2025, "arxiv": "2401.10000", "sourceOrder": 3, "id": "second-id"},
        ]
        self.assertEqual([p["id"] for p in sorted(rows, key=sync_catalog.chrono)],
                         ["venue-year-wins", "first-id-first-row", "first-id-later-row", "second-id", "year-only"])

    def test_paper_rendering_escapes_all_untrusted_text_and_jsonld(self):
        paper = sample_paper()
        attack = '</script><script id="injected">alert("x")</script><img src=x onerror="x"> & text'
        for field in ("title", "venue", "abstract", "abstractSource"):
            paper[field] = attack
        paper["authors"] = [attack]
        for language in ("en", "zh"):
            for field in ("question", "method", "contribution"):
                paper["guide"][language][field] = attack
        rendered = build_site.paper_page(paper, {"sample": {"name": attack}})
        parsed = ParsedHTML(rendered)
        self.assertNotIn("injected", parsed.ids)
        self.assertFalse(any("onerror" in attrs for _, attrs in parsed.elements))
        self.assertEqual(sum(tag == "script" for tag, _ in parsed.elements), 2)
        self.assertIn("&lt;img", rendered)
        self.assertEqual(len(parsed.jsonld), 1)
        self.assertEqual(parsed.jsonld[0]["headline"], attack)
        self.assertEqual(parsed.jsonld[0]["abstract"], attack)
        self.assertEqual(parsed.jsonld[0]["author"][0]["name"], attack)

    def test_bibtex_contains_citable_arxiv_and_publisher_fields(self):
        paper = sample_paper()
        paper["title"] = "A {Foundation} Model & Earth"
        citation = build_site.bibtex(paper)
        self.assertTrue(citation.startswith("@misc{arxiv240100001,"))
        self.assertIn("title = {A Foundation Model & Earth}", citation)
        self.assertIn("author = {First Author and Second Author}", citation)
        self.assertIn("eprint = {2401.00001}", citation)
        self.assertIn("archivePrefix = {arXiv}", citation)
        self.assertIn("doi = {10.1234/example}", citation)
        self.assertIn("url = {https://www.alphaxiv.org/abs/2401.00001}", citation)
        self.assertEqual(citation.count("{"), citation.count("}"))
        paper["arxiv"] = None
        paper["links"] = []
        publisher_citation = build_site.bibtex(paper)
        self.assertTrue(publisher_citation.startswith("@article{"))
        self.assertNotIn("eprint =", publisher_citation)
        self.assertIn("url = {https://arxiv.org/abs/2401.00001}", publisher_citation)


class StrictCatalogFixtureTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / "data/guides").mkdir(parents=True)
        self.paper = sample_paper()
        self.pid = self.paper["id"]
        self.write_fixture()

    def write_fixture(self):
        metadata = {k: v for k, v in self.paper.items() if k not in ("id", "guide", "topics", "links", "sourceOrder")}
        metadata["identityUrls"] = [self.paper["metadataSource"]]
        (self.root / "data/paper-metadata.json").write_text(json.dumps({"updatedAt": "2026-12-06", "papers": {self.pid: metadata}}), encoding="utf-8")
        (self.root / "data/topics.json").write_text(json.dumps([{"id": "sample", "name": "Sample", "nameZh": "示例"}]), encoding="utf-8")
        (self.root / "sample.md").write_text("## A section\n- A small remote sensing study. arXiv'24. [[Paper](https://arxiv.org/abs/2401.00001)]\n", encoding="utf-8")
        (self.root / f"data/guides/{self.pid}.json").write_text(json.dumps(self.paper["guide"]), encoding="utf-8")

    def catalog(self, **kwargs):
        with patch.object(sync_catalog, "ROOT", self.root):
            return sync_catalog.make_catalog(**kwargs)

    def test_missing_guide_fails_closed(self):
        (self.root / f"data/guides/{self.pid}.json").unlink()
        with self.assertRaisesRegex(ValueError, "Missing bilingual guide"):
            self.catalog()

    def test_subsection_retains_parent_and_topic(self):
        (self.root / 'sample.md').write_text("## Tool Use\n### Navigation\n- A small remote sensing study. arXiv'24. [[Paper](https://arxiv.org/abs/2401.00001)]\n", encoding='utf-8')
        catalog, errors = self.catalog()
        self.assertEqual(errors, [])
        membership = catalog['papers'][0]['memberships'][0]
        self.assertEqual((membership['topic'],membership['section'],membership['subsection']), ('sample','Tool Use','Navigation'))

    def test_affiliation_provenance_is_required(self):
        path = self.root / 'data/paper-affiliations.json'
        path.write_text(json.dumps({'papers': {self.pid: {'names':['Example University'], 'source':{}}}}), encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'Missing affiliation provenance'):
            self.catalog()

    def test_blank_translation_fails_closed(self):
        self.paper["guide"]["zh"]["method"] = "  "
        self.write_fixture()
        with self.assertRaisesRegex(ValueError, r"Missing zh\.method"):
            self.catalog()

    def test_untrusted_metadata_url_fails_closed(self):
        self.paper["metadataSource"] = "javascript:alert(1)"
        self.write_fixture()
        with self.assertRaisesRegex(ValueError, "Unsafe or missing URL"):
            self.catalog()

    def test_future_publication_fails_closed(self):
        self.paper["published"] = "2999-01-01T00:00:00Z"
        self.write_fixture()
        with self.assertRaisesRegex(ValueError, "Future first-publication date"):
            self.catalog()

    def test_partial_publication_date_is_not_fabricated(self):
        self.paper["published"] = None
        self.paper["publicationDate"] = "2024-01"
        self.write_fixture()
        catalog, errors = self.catalog()
        self.assertEqual(errors, [])
        self.assertIsNone(catalog["papers"][0]["published"])
        self.assertEqual(catalog["papers"][0]["publicationDate"], "2024-01")


class HighlightsTests(unittest.TestCase):
    def selection(self):
        ids = ["paper-" + str(i) for i in range(5)]
        return {"updatedAt": "2026-12-06", "batch": "backfill", "addedPaperIds": ids,
                "papers": [{"id": pid, "label": pid, "reason": {"en": "Source-grounded reason.", "zh": "依据来源的推荐理由。"}} for pid in ids[:4]]}

    def load(self, selection):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "data").mkdir()
            (root / "data/highlights.json").write_text(json.dumps(selection), encoding="utf-8")
            with patch.object(sync_catalog, "ROOT", root):
                return sync_catalog.load_highlights({"paper-" + str(i) for i in range(5)})

    def test_valid_selection_records_update_not_publication_date(self):
        selection = self.selection()
        self.assertEqual(self.load(selection), selection)
        selection["addedPaperIds"] = ["paper-0"]
        selection["papers"] = selection["papers"][:1]
        self.assertEqual(self.load(selection), selection)

    def test_invalid_highlights_fail_before_publication(self):
        for defect in ("duplicate", "out-of-batch", "unknown", "blank-translation", "future"):
            with self.subTest(defect=defect):
                selection = self.selection()
                if defect == "duplicate":
                    selection["papers"][1]["id"] = selection["papers"][0]["id"]
                elif defect == "out-of-batch":
                    selection["addedPaperIds"].remove("paper-0")
                elif defect == "unknown":
                    selection["addedPaperIds"].append("unknown-paper")
                elif defect == "blank-translation":
                    selection["papers"][0]["reason"]["zh"] = " "
                else:
                    selection["updatedAt"] = "2999-01-01"
                with self.assertRaises(ValueError):
                    self.load(selection)


class RepositoryAndStaticSiteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog, cls.errors = sync_catalog.make_catalog()
        cls.metadata = json.loads((ROOT / "data/paper-metadata.json").read_text(encoding="utf-8"))["papers"]
        cls.temp = tempfile.TemporaryDirectory()
        cls.output = Path(cls.temp.name)
        with contextlib.redirect_stdout(io.StringIO()):
            build_site.build(cls.output)
        cls.documents = {path.relative_to(cls.output).as_posix(): ParsedHTML(path.read_text(encoding="utf-8"))
                         for path in cls.output.rglob("*.html")}

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_source_memberships_and_unique_papers_are_preserved(self):
        self.assertEqual(self.errors, [])
        papers = self.catalog["papers"]
        self.assertEqual(len(papers), len({p["id"] for p in papers}))
        self.assertEqual({p["id"] for p in papers}, set(self.metadata))
        topics = self.catalog["topics"]
        declared = {topic["id"] for topic in topics}
        self.assertEqual(len(topics), len(declared))
        maintained = {path.stem for path in ROOT.glob("*.md") if path.name not in ("README.md", "benchmarks.md", "large_dataset.md")}
        self.assertEqual(declared, maintained)
        source_rows = []
        for topic in topics:
            for line_number, text in enumerate((ROOT / (topic["id"] + ".md")).read_text(encoding="utf-8").splitlines(), 1):
                if text.startswith("- ") and re.search(r"\[[^\[\]]+\]\(https?://[^\s)]+\)", text):
                    source_rows.append((topic["id"] + ".md", line_number))
        memberships = [m for p in papers for m in p["memberships"]]
        self.assertEqual(self.catalog["entryCount"], len(source_rows))
        self.assertCountEqual([(m["file"], m["line"]) for m in memberships], source_rows)
        self.assertGreaterEqual(len(memberships), len(papers))
        for paper in papers:
            self.assertEqual(set(paper["topics"]), {m["topic"] for m in paper["memberships"]})
            self.assertTrue(set(paper["topics"]) <= declared)

    def test_resources_are_nested_and_affiliations_have_paper_sources(self):
        topics = {t['id'] for t in self.catalog['topics']}
        self.assertNotIn('benchmarks', topics)
        self.assertNotIn('large_dataset', topics)
        report = json.loads((ROOT / 'research/2026-12-taxonomy-migration.json').read_text(encoding='utf-8'))
        resources = {p['id'] for p in self.catalog['papers'] if any(m['section'] == 'Datasets & Benchmarks' for m in p['memberships'])}
        self.assertTrue(set(report['migratedPaperIds']) <= resources)
        for topic in topics:
            memberships = [(p, m) for p in self.catalog['papers'] for m in p['memberships']
                           if m['topic'] == topic and m['section'] == 'Datasets & Benchmarks']
            self.assertTrue(all(not m.get('subsection') for _, m in memberships))
            in_source_order = sorted(memberships, key=lambda item: item[1]['line'])
            self.assertEqual([p['id'] for p, _ in in_source_order],
                             [p['id'] for p, _ in sorted(in_source_order, key=lambda item: sync_catalog.chrono(item[0]))])
        for paper in self.catalog['papers']:
            if paper.get('affiliations'):
                self.assertTrue(sync_catalog.public_url(paper['affiliationSource']['url']))
                self.assertIn('affiliation-list', (self.output/'papers'/paper['id']/'index.html').read_text(encoding='utf-8'))

    def test_every_paper_has_sourced_metadata_and_complete_bilingual_guide(self):
        today = datetime.now(timezone.utc).date()
        for paper in self.catalog["papers"]:
            with self.subTest(paper=paper["id"]):
                self.assertTrue(paper["title"].strip())
                self.assertIsInstance(paper["year"], int)
                self.assertTrue(paper["authors"])
                self.assertTrue(all(isinstance(a, str) and a.strip() for a in paper["authors"]))
                self.assertTrue(paper["abstract"].strip())
                self.assertTrue(paper["abstractSource"].strip())
                for link in paper["links"] + [{"url": paper["metadataSource"]}]:
                    self.assertTrue(sync_catalog.public_url(link["url"]))
                if paper.get("alphaXivUrl"):
                    self.assertTrue(sync_catalog.public_url(paper["alphaXivUrl"]))
                    self.assertEqual(urlparse(paper["alphaXivUrl"]).hostname, "www.alphaxiv.org")
                guide = paper["guide"]
                self.assertEqual(guide["id"], paper["id"])
                self.assertIn(guide["basis"], ("abstract", "paper", "project-description", "alphaxiv-overview"))
                for language in ("en", "zh"):
                    if guide_content.is_rich(guide):
                        self.assertGreater(len(guide_content.plain_text(guide[language]["html"])), 100)
                        source = guide["source"]["languages"][language]
                        self.assertEqual(source["sha256"], guide_content.content_hash(guide[language]["html"]))
                        if guide_content.is_imported(guide):
                            self.assertEqual(urlparse(source["url"]).hostname, "www.alphaxiv.org")
                            self.assertTrue(source["checkedAt"])
                        else:
                            self.assertTrue(sync_catalog.public_url(guide["source"]["url"]))
                            self.assertTrue(guide["source"]["paperSha256"])
                    else:
                        for field in ("question", "method", "contribution"):
                            self.assertIsInstance(guide[language][field], str)
                            self.assertTrue(guide[language][field].strip())
                if paper.get("published"):
                    self.assertRegex(paper["published"], r"^\d{4}-\d{2}-\d{2}")
                    self.assertLessEqual(date.fromisoformat(paper["published"][:10]), today)
                elif paper.get("publicationDate"):
                    self.assertRegex(paper["publicationDate"], r"^\d{4}(?:-\d{2})?$")
                    self.assertLessEqual(paper["publicationDate"], today.isoformat()[:len(paper["publicationDate"])])

    def test_catalog_and_topic_lists_are_oldest_first(self):
        papers = self.catalog["papers"]
        expected = lambda p: (p["year"], p.get("arxiv") or "9999.99999", p["sourceOrder"])
        self.assertEqual(papers, sorted(papers, key=expected))
        for topic in self.catalog["topics"]:
            subset = [p for p in papers if topic["id"] in p["topics"]]
            self.assertEqual(subset, sorted(subset, key=expected))

    def test_highlights_preserve_batch_membership_and_bilingual_reasons(self):
        selection = self.catalog["highlights"]
        papers = {p["id"]: p for p in self.catalog["papers"]}
        ids = [pick["id"] for pick in selection["papers"]]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertTrue(set(ids) <= set(selection["addedPaperIds"]) <= set(papers))
        self.assertTrue(all(pick["reason"][lang].strip() for pick in selection["papers"] for lang in ("en", "zh")))
        self.assertLessEqual(selection["updatedAt"], self.catalog["updatedAt"])
        emitted = json.loads((self.output / "data/catalog.json").read_text(encoding="utf-8"))
        self.assertEqual(emitted["highlights"], selection)

    def test_complete_index_keeps_datasets_in_normal_topic_chronology(self):
        expected_ids = {p['id'] for p in self.catalog['papers']}
        actual = [url[:-1] for tag, attr, url in self.documents['papers/index.html'].references
                  if tag == 'a' and attr == 'href' and url.endswith('/') and url[:-1] in expected_ids]
        expected = [p['id'] for topic in self.catalog['topics'] for p in self.catalog['papers']
                    if topic['id'] in p['topics']]
        self.assertEqual(actual, expected)

    def test_build_has_one_detail_page_per_paper_and_complete_index(self):
        expected = {p["id"] for p in self.catalog["papers"]}
        actual = {path.parent.name for path in (self.output / "papers").glob("*/index.html")}
        self.assertEqual(actual, expected)
        index = self.documents["papers/index.html"]
        index_links = [url[:-1] for tag, attr, url in index.references
                       if tag == "a" and attr == "href" and url.endswith("/") and url[:-1] in expected]
        self.assertCountEqual(index_links, [p["id"] for p in self.catalog["papers"] for _ in p["topics"]])
        published_catalog = json.loads((self.output / "data/catalog.json").read_text(encoding="utf-8"))
        self.assertEqual(published_catalog["entryCount"], self.catalog["entryCount"])
        self.assertEqual({p["id"] for p in published_catalog["papers"]}, expected)
        self.assertTrue((self.output / ".nojekyll").is_file())

    def test_original_overviews_are_complete_but_loaded_per_paper(self):
        emitted = json.loads((self.output / "data/catalog.json").read_text(encoding="utf-8"))
        originals = {p["id"]: p["guide"] for p in self.catalog["papers"]}
        for paper in emitted["papers"]:
            guide = originals[paper["id"]]
            if not guide_content.is_rich(guide):
                continue
            with self.subTest(paper=paper["id"]):
                self.assertNotIn("html", paper["guide"]["en"])
                self.assertNotIn("html", paper["guide"]["zh"])
                full = json.loads((self.output / paper["guideUrl"]).read_text(encoding="utf-8"))
                self.assertEqual(full, guide)
                rendered = (self.output / "papers" / paper["id"] / "index.html").read_text(encoding="utf-8")
                if guide_content.is_imported(guide):
                    self.assertIn('data-guide-origin="alphaxiv"', rendered)
                else:
                    self.assertNotIn('data-guide-origin="alphaxiv"', rendered)
                for language in ("en", "zh"):
                    source_url = guide["source"]["languages"][language].get("url") or guide["source"].get("url", "")
                    self.assertIn(guide_content.sanitize_html(guide[language]["html"], source_url), rendered)
        status_path = ROOT / "data/alphaxiv-status.json"
        if status_path.exists():
            audit = json.loads(status_path.read_text(encoding="utf-8"))
            self.assertEqual(set(audit["papers"]), set(originals))
            available = {pid for pid, row in audit["papers"].items() if row.get("en", {}).get("status") == row.get("zh", {}).get("status") == "available"}
            self.assertEqual(available, {pid for pid, guide in originals.items() if guide_content.is_imported(guide)})
            self.assertEqual(audit["imported"], len(available))

    def test_all_static_navigation_and_asset_links_resolve(self):
        base_path = urlparse(build_site.BASE_URL).path
        for relative, document in self.documents.items():
            for tag, attribute, value in document.references:
                with self.subTest(page=relative, reference=value):
                    parsed = urlparse(value)
                    if parsed.scheme:
                        self.assertTrue(sync_catalog.public_url(value))
                        if not value.startswith(build_site.BASE_URL):
                            continue
                        target_path = self.output / unquote(parsed.path[len(base_path):])
                    elif parsed.path.startswith(base_path):
                        target_path = self.output / unquote(parsed.path[len(base_path):])
                    elif parsed.path.startswith("/"):
                        self.fail(f"Link escapes the GitHub project prefix: {relative}: {value}")
                    else:
                        target_path = (self.output / relative).parent / unquote(parsed.path)
                    if not parsed.path:
                        target_path = self.output / relative
                    target_path = target_path.resolve()
                    self.assertTrue(target_path.is_relative_to(self.output.resolve()))
                    if target_path.is_dir():
                        target_path /= "index.html"
                    self.assertTrue(target_path.is_file(), f"Broken {tag} {attribute}: {value}")
                    if parsed.fragment and target_path.suffix == ".html":
                        target_relative = target_path.relative_to(self.output).as_posix()
                        self.assertIn(unquote(parsed.fragment), self.documents[target_relative].ids)

    def test_sitemap_contains_all_public_pages_once(self):
        tree = ET.parse(self.output / "sitemap.xml")
        urls = [node.text for node in tree.findall("{http://www.sitemaps.org/schemas/sitemap/0.9}url/{http://www.sitemaps.org/schemas/sitemap/0.9}loc")]
        expected = [build_site.BASE_URL, build_site.BASE_URL + "papers/"]
        expected += [build_site.BASE_URL + "papers/" + p["id"] + "/" for p in self.catalog["papers"]]
        self.assertCountEqual(urls, expected)
        self.assertEqual(len(urls), len(set(urls)))


if __name__ == "__main__":
    unittest.main()
