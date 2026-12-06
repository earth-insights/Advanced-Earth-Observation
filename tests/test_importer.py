"""Offline checks for incremental overview imports and temporary-file cleanup."""
from __future__ import annotations

import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import guide_content as gc
import import_alphaxiv as importer
from test_overviews import imported_guide


class SourceTextExtractionTests(unittest.TestCase):
    def source(self, token):
        return '<link rel="canonical" href="https://www.alphaxiv.org/abs/2401.00001"><section id="overview"><div class="markdown-content blog-post"><p>' + ('The reported localization metric is evaluated on held-out observations. ' * 5) + token + '</p></div></section>'

    def test_preserves_metric_instead_of_email_protection_placeholder(self):
        token = '<a class="__cf_email__" data-cfemail="90d1f3f3d0a0bea5a0" href="/cdn-cgi/l/email-protection">[email protected]</a>'
        row = importer.extract_overview(self.source(token), '2401.00001', 'en', 'https://www.alphaxiv.org/abs/2401.00001')
        self.assertIn('Acc@0.50', row['html'])
        self.assertNotIn('email-protection', row['html'])
        self.assertNotIn('[email protected]', row['html'])
        self.assertEqual(row['sourceNormalizations']['cloudflareTextTokensDecoded'], 1)
        self.assertEqual(len(row['sourceHtmlSha256']), 64)

    def test_decoded_text_is_escaped_and_malformed_encoding_fails_closed(self):
        raw = b'<script>alert(1)</script>'
        encoded = bytes([37, *(value ^ 37 for value in raw)]).hex()
        row = importer.extract_overview(self.source('<span data-cfemail="' + encoded + '">hidden</span>'), '2401.00001', 'en', 'https://www.alphaxiv.org/abs/2401.00001')
        self.assertIn('&lt;script&gt;', row['html'])
        self.assertNotIn('<script>', row['html'])
        with self.assertRaisesRegex(ValueError, 'Invalid encoded source text'):
            importer.extract_overview(self.source('<span data-cfemail="xyz">hidden</span>'), '2401.00001', 'en', 'https://www.alphaxiv.org/abs/2401.00001')

    def test_pinned_version_accepts_shared_canonical_only_with_exact_identity(self):
        source = '<meta name="citation_title" content="Original geographic model"><meta name="citation_author" content="First Author"><meta name="citation_author" content="Second Author">' + self.source('')
        identity = {"identifier": "2401.00001v1", "title": "Original geographic model", "authors": ["First Author", "Second Author"]}
        row = importer.extract_overview(source, identity['identifier'], 'en', 'https://www.alphaxiv.org/abs/2401.00001v1', version_identity=identity)
        self.assertEqual(row['sourceNormalizations']['versionIdentity']['identifier'], '2401.00001v1')
        with self.assertRaisesRegex(ValueError, 'canonical URL'):
            importer.extract_overview(source, identity['identifier'], 'en', 'https://www.alphaxiv.org/abs/2401.00001v1')
        with self.assertRaisesRegex(ValueError, 'ordered author identity'):
            importer.extract_overview(source.replace('Original geographic model', 'Expanded geographic model'), identity['identifier'], 'en', 'https://www.alphaxiv.org/abs/2401.00001v1', version_identity=identity)
        with self.assertRaisesRegex(ValueError, 'ordered author identity'):
            importer.extract_overview(source, identity['identifier'], 'en', 'https://www.alphaxiv.org/abs/2401.00001v1', version_identity={**identity, 'authors': list(reversed(identity['authors']))})
        with self.assertRaisesRegex(ValueError, 'canonical URL'):
            importer.extract_overview(source.replace('/abs/2401.00001', '/abs/2401.99999'), identity['identifier'], 'en', 'https://www.alphaxiv.org/abs/2401.00001v1', version_identity=identity)

    def test_pinned_localized_version_uses_original_jsonld_identity(self):
        identity = {"identifier": "2401.00001v1", "title": "Original geographic model", "authors": ["First Author", "Second Author"]}
        article = {"@type": "ScholarlyArticle", "headline": identity['title'], "author": [{"name": name} for name in identity['authors']]}
        source = '<script type="application/ld+json">' + json.dumps(article) + '</script>' + self.source('中文概述内容。' * 30)
        row = importer.extract_overview(source, identity['identifier'], 'zh', 'https://www.alphaxiv.org/zh/abs/2401.00001v1', version_identity=identity)
        self.assertEqual(row['sourceNormalizations']['versionIdentity']['identitySource'], 'scholarly-article-jsonld')
        with self.assertRaisesRegex(ValueError, 'ordered author identity'):
            importer.extract_overview(source.replace('Original geographic model', 'Expanded geographic model'), identity['identifier'], 'zh', row['url'], version_identity=identity)
        with self.assertRaisesRegex(ValueError, 'ordered author identity'):
            importer.extract_overview(source, identity['identifier'], 'zh', row['url'], version_identity={**identity, 'authors': list(reversed(identity['authors']))})


class IncrementalImportTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.root, self.cache = self.base / "repo", self.base / "cache"
        (self.root / "data/guides").mkdir(parents=True)
        self.cache.mkdir()
        self.addCleanup(patch.stopall)
        patch.object(importer, "ROOT", self.root).start()
        self.ids = ["arxiv-2401.0000" + str(i) for i in range(1, 4)]
        self.metadata = {pid: {"arxiv": pid.removeprefix("arxiv-")} for pid in self.ids}
        self.old_guide = imported_guide(self.ids[0])
        self.path(self.ids[0]).write_text(json.dumps(self.old_guide), encoding="utf-8")
        for pid in self.ids[1:]:
            self.path(pid).write_text(json.dumps({"id": pid, "basis": "abstract"}), encoding="utf-8")
        self.previous = {"checkedAt": "2026-12-06T00:00:00+00:00", "imported": 1, "papers": {
            self.ids[0]: {"arxiv": "2401.00001", "en": {"status": "available"}, "zh": {"status": "available"}},
            **{pid: {"arxiv": self.metadata[pid]["arxiv"], "en": {"status": "missing"}, "zh": {"status": "not-checked"}} for pid in self.ids[1:]}}}
        self.audit.write_text(json.dumps(self.previous), encoding="utf-8")

    @property
    def audit(self):
        return self.root / "data/alphaxiv-status.json"

    def path(self, pid):
        return self.root / "data/guides" / (pid + ".json")

    def ready_row(self, pid):
        identifier = self.metadata[pid]["arxiv"]
        row = {"arxiv": identifier}
        for language in ("en", "zh"):
            body = self.old_guide[language]["html"]
            data = {"status": "available", "identifier": identifier, "language": language,
                    "html": body, "summary": "Verified source excerpt.", "sha256": gc.content_hash(body),
                    "url": "https://www.alphaxiv.org/" + ("zh/" if language == "zh" else "") + "abs/" + identifier,
                    "checkedAt": "2026-12-06T01:00:00+00:00"}
            (self.cache / (identifier + "." + language + ".json")).write_text(json.dumps(data), encoding="utf-8")
            row[language] = {key: value for key, value in data.items() if key not in ("html", "summary")}
        return row

    def install(self, rows):
        report = {"checkedAt": "2026-12-06T01:00:00+00:00", "papers": rows}
        with contextlib.redirect_stdout(io.StringIO()):
            importer.install(report, self.cache, self.metadata, {})
        return report, json.loads(self.audit.read_text(encoding="utf-8"))

    def test_partial_apply_preserves_unselected_guides_and_full_audit(self):
        original = self.path(self.ids[0]).read_bytes()
        pending = self.ready_row(self.ids[2])
        pending["zh"] = {"status": "missing-translation"}
        report, audit = self.install({self.ids[1]: self.ready_row(self.ids[1]), self.ids[2]: pending})
        self.assertEqual(set(audit["papers"]), set(self.metadata))
        self.assertEqual(audit["imported"], 2)
        self.assertEqual(audit["papers"][self.ids[0]], self.previous["papers"][self.ids[0]])
        self.assertEqual(self.path(self.ids[0]).read_bytes(), original)
        self.assertEqual(json.loads(self.path(self.ids[1]).read_text(encoding="utf-8"))["basis"], "alphaxiv-overview")
        self.assertEqual(json.loads(self.path(self.ids[2]).read_text(encoding="utf-8"))["basis"], "abstract")
        self.assertEqual(audit["papers"][self.ids[2]], pending)

    def test_failed_recheck_keeps_published_overview_and_records_attempt(self):
        original = self.path(self.ids[0]).read_bytes()
        failed = {"arxiv": "2401.00001", "en": {"status": "unavailable"}, "zh": {"status": "not-checked"}}
        _, audit = self.install({self.ids[0]: failed})
        self.assertEqual(audit["imported"], 1)
        self.assertEqual(audit["papers"][self.ids[0]]["en"]["status"], "available")
        self.assertEqual(audit["papers"][self.ids[0]]["lastCheck"], failed)
        self.assertEqual(self.path(self.ids[0]).read_bytes(), original)

    def test_partial_apply_without_complete_previous_audit_fails_before_writing(self):
        row = self.ready_row(self.ids[1])
        self.audit.unlink()
        before = self.path(self.ids[1]).read_bytes()
        with self.assertRaisesRegex(ValueError, "full-library audit"):
            self.install({self.ids[1]: row})
        self.assertEqual(self.path(self.ids[1]).read_bytes(), before)

    def test_changed_response_cache_is_not_published(self):
        row = self.ready_row(self.ids[1])
        path = self.cache / "2401.00002.en.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        data["html"] += "Tampered text."
        path.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError, "checksum"):
            self.install({self.ids[1]: row})
        self.assertEqual(json.loads(self.path(self.ids[1]).read_text(encoding="utf-8"))["basis"], "abstract")

    def test_cleanup_only_removes_identified_responses_outside_repository(self):
        row = self.ready_row(self.ids[1])
        unrelated = self.cache / "notes.json"
        unrelated.write_text('{"keep":true}')
        report, _ = self.install({self.ids[1]: row})
        result = importer.clean_cache(report, self.cache)
        self.assertEqual(result["files"], 2)
        self.assertGreater(result["bytes"], 0)
        self.assertTrue(unrelated.exists())
        self.assertTrue(self.path(self.ids[1]).exists())
        self.assertEqual(importer.clean_cache(report, self.cache)["files"], 0)
        with self.assertRaisesRegex(ValueError, "outside the repository"):
            importer.clean_cache(report, self.root / "data/guides")
