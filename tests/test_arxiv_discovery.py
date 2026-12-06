import sys
from pathlib import Path
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from discover_arxiv_frontier import parse_feed


class ArxivMetadataTests(unittest.TestCase):
    def feed(self, identifier='https://arxiv.org/abs/2502.17066v2', summary='An Earth observation model.'):
        return f'<feed xmlns="http://www.w3.org/2005/Atom" xmlns:o="http://a9.com/-/spec/opensearch/1.1/" xmlns:x="http://arxiv.org/schemas/atom"><o:totalResults>1</o:totalResults><entry><id>{identifier}</id><title>Earth\n Model</title><summary>{summary}</summary><published>2025-02-24T00:00:00Z</published><author><name>A. Researcher</name></author><x:doi>10.1234/example</x:doi></entry></feed>'

    def test_preserves_bibliographic_identity_and_normalizes_line_breaks(self):
        total, papers=parse_feed(self.feed())
        self.assertEqual(total,1)
        self.assertEqual(papers[0]['arxiv'],'2502.17066')
        self.assertEqual(papers[0]['title'],'Earth Model')
        self.assertEqual(papers[0]['doi'],'10.1234/example')

    def test_rejects_api_error_entries_as_papers(self):
        with self.assertRaisesRegex(ValueError,'identity'):
            parse_feed(self.feed(identifier='https://arxiv.org/api/errors#bad-query'))

    def test_rejects_missing_abstract(self):
        with self.assertRaisesRegex(ValueError,'Incomplete'):
            parse_feed(self.feed(summary=''))
