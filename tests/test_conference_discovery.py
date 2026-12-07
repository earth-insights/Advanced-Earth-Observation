"""Offline identity and track checks for the maintenance discovery utility."""
import sys
import importlib.util
from pathlib import Path
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from discover_conference_papers import parse_index


@unittest.skipUnless(importlib.util.find_spec("bs4"), "Optional maintenance dependency beautifulsoup4 is unavailable")
class DiscoveryIndexTests(unittest.TestCase):
    def test_cvf_requires_matching_venue_and_year(self):
        with self.assertRaisesRegex(ValueError, "identity mismatch"):
            parse_index('<title>ICCV 2025 Open Access</title><dt class="ptitle"><a href="/paper">Satellite Learning</a></dt>',
                        "https://openaccess.thecvf.com/CVPR2025", "cvf", "CVPR", 2025)

    def test_cvf_parses_title_links_once(self):
        _, papers = parse_index('<title>CVPR 2025 Open Access</title><dt class="ptitle"><a href="/paper">Geo Learning</a></dt><a href="/download.pdf">PDF</a>',
                                "https://openaccess.thecvf.com/CVPR2025", "cvf", "CVPR", 2025)
        self.assertEqual(papers, [{"title":"Geo Learning", "url":"https://openaccess.thecvf.com/paper"}])

    def test_acl_excludes_frontmatter_and_separates_findings(self):
        html = '<title>ACL Anthology</title><p>2025</p>'
        for identifier in ['2025.acl-long.0', '2025.acl-long.1', '2025.findings-acl.2']:
            html += f'<strong><a class="align-middle" href="/{identifier}/">{identifier}</a></strong>'
        _, papers = parse_index(html, "https://aclanthology.org/events/acl-2025/", "acl", "ACL", 2025)
        self.assertEqual(len(papers), 2)
        self.assertEqual([p['track'] for p in papers], ['Main conference', 'Findings'])

    def test_neurips_never_counts_creative_track_as_main(self):
        html = '<title>2025</title><a href="/paper_files/paper/2025/hash/a-Abstract-Creative_AI_Track.html">Geo Art</a><a href="/paper_files/paper/2025/hash/b-Abstract-Conference.html">Geo Model</a>'
        _, papers = parse_index(html, "https://proceedings.neurips.cc/paper_files/paper/2025", "neurips", "NeurIPS", 2025)
        self.assertEqual(len(papers), 1)
        self.assertEqual(papers[0]['title'], 'Geo Model')

    def test_neurips_datasets_track_has_separate_coverage(self):
        html = '<title>NeurIPS 2023</title>'
        html += '<a href="/paper_files/paper/2023/hash/a-Abstract-Conference.html">Geo Model</a>'
        html += '<a href="/paper_files/paper/2023/hash/b-Abstract-Datasets_and_Benchmarks.html">ClimSim</a>'
        html += '<a href="/paper_files/paper/2023/hash/d-Abstract-Datasets_and_Benchmarks_Track.html">ClimateSet</a>'
        html += '<a href="/paper_files/paper/2023/hash/c-Abstract-Creative_AI_Track.html">Geo Art</a>'
        _, main = parse_index(html, 'https://proceedings.neurips.cc/paper_files/paper/2023', 'neurips', 'NeurIPS', 2023)
        _, datasets = parse_index(html, 'https://proceedings.neurips.cc/paper_files/paper/2023', 'neurips-datasets', 'NeurIPS', 2023)
        self.assertEqual([p['title'] for p in main], ['Geo Model'])
        self.assertEqual([p['title'] for p in datasets], ['ClimSim', 'ClimateSet'])
        self.assertEqual(datasets[0]['track'], 'Datasets and Benchmarks')

    def test_acl_preserves_words_split_by_fixed_case_spans(self):
        html = '<title>ACL Anthology</title><p>2025</p><strong><a class="align-middle" href="/2025.acl-long.1/"><span>G</span>eo<span>A</span>gent: Geographic Reasoning</a></strong>'
        _, papers = parse_index(html, 'https://aclanthology.org/events/acl-2025/', 'acl', 'ACL', 2025)
        self.assertEqual(papers[0]['title'], 'GeoAgent: Geographic Reasoning')

    def test_iclr_excludes_workshops_and_wrong_year(self):
        html = '<title>Downloads</title><h2>Downloads 2025</h2><a class="Workshop" href="/virtual/2025/workshop/1">Geo Workshop</a><a class="Poster" href="/virtual/2025/poster/2">Geo Model</a><a class="Poster" href="/virtual/2024/poster/3">Old Model</a>'
        _, papers = parse_index(html, 'https://iclr.cc/Downloads/2025', 'iclr', 'ICLR', 2025)
        self.assertEqual([p['title'] for p in papers], ['Geo Model'])

    def test_ecva_selects_edition_and_html_only(self):
        html = '<title>European Computer Vision Association</title>2024<a href="papers/eccv_2024/papers_ECCV/html/1.php">Geo Model</a><a href="papers/eccv_2022/papers_ECCV/html/2.php">Old Model</a><a href="papers/eccv_2024/papers_ECCV/papers/1.pdf">PDF</a>'
        _, papers = parse_index(html, 'https://www.ecva.net/papers.php', 'ecva', 'ECCV', 2024)
        self.assertEqual([p['title'] for p in papers], ['Geo Model'])

    def test_ijcai_does_not_assume_main_track(self):
        html = '<title>International Joint Conference on Artificial Intelligence 2025</title><a class="title" href="/proceedings/2025/123">Geo Model</a><a class="title" href="/proceedings/2024/1">Old Model</a>'
        _, papers = parse_index(html, 'https://ijcai.org/proceedings/2025/', 'ijcai', 'IJCAI', 2025)
        self.assertEqual(len(papers), 1)
        self.assertIn('requires review', papers[0]['track'])

    def test_downloads_reject_wrong_host_and_edition(self):
        html = '<title>Downloads</title><h2>Downloads 2026</h2><a class="Poster" href="/virtual/2026/poster/2">Geo Model</a>'
        with self.assertRaisesRegex(ValueError, 'host mismatch'):
            parse_index(html, 'https://example.com/Downloads/2026', 'downloads', 'ICML', 2026)
        with self.assertRaisesRegex(ValueError, 'edition|year'):
            parse_index(html, 'https://icml.cc/Downloads/2025', 'downloads', 'ICML', 2025)

    def test_downloads_preserve_track_uncertainty_and_filter_other_links(self):
        html = '<title>Downloads</title><h2>Downloads 2026</h2><a class="Poster" href="/virtual/2026/poster/2">Geo Model</a><a class="Workshop" href="/virtual/2026/workshop/3">Geo Workshop</a><a class="Poster" href="/virtual/2025/poster/4">Old Geo Model</a>'
        _, papers = parse_index(html, 'https://neurips.cc/Downloads/2026', 'downloads', 'NeurIPS', 2026)
        self.assertEqual([p['title'] for p in papers], ['Geo Model'])
        self.assertIn('individual track requires review', papers[0]['track'])

    def test_eccv_accepted_list_excludes_login_and_other_years(self):
        html = '<title>List of Accepted Papers</title><h2>ECCV 2026 Accepted Papers:</h2><a href="/accounts/login?nextp=/virtual/2026/poster/1">Login</a><a href="/virtual/2026/poster/2">Geo Model</a><a href="/virtual/2024/poster/3">Old Geo Model</a>'
        _, papers = parse_index(html, 'https://eccv.ecva.net/Conferences/2026/AcceptedPapers', 'accepted-ecva', 'ECCV', 2026)
        self.assertEqual([p['title'] for p in papers], ['Geo Model'])
        self.assertEqual(papers[0]['track'], 'Main conference accepted list')


if __name__ == '__main__':
    unittest.main()
