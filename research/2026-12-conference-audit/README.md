# 2022–2026 conference and citation audit

This resumable maintenance pass runs until **2026-12-07 13:30 Asia/Shanghai**.
It supplements the original library rather than replacing its editorial scope.

- `plan.json`: scope, baseline paper IDs, deadline and next actions.
- `coverage.json`: conference/year targets, actual URLs, title counts, hashes,
  parser errors and the level of coverage achieved. An unchecked cell does not
  assert that a conference edition exists or that its proceedings are public.
- `candidates.json`: deduplicated bibliographic candidates, discovery paths,
  possible existing-library matches, reviews and final inclusion decisions.
  A keyword match is not a recommendation or a claim that a paper is missing.
- `citation-graph.json`: OpenAlex bibliographic nodes, directed indexed citation
  edges, seed/depth observations and remaining forward-citation cursors. These
  are discovery evidence; the reference text is not independently verified
  unless a later review explicitly records that check.
- `source-errors.json`: provider restrictions and failed discovery attempts.
- `arxiv-search.json`: exact abstract-aware arXiv queries, returned metadata
  pages, result totals and resumable `nextStart` offsets. These are candidate
  discoveries, not accepted conference papers or completed relevance reviews.
- `aaai-issues.json`: browser-discovered official issue entrances and individual
  issue-scan evidence. Entrance discovery alone does not constitute title coverage.
- `guide-batch-02-ui.json`: accepted normal-UI overview requests and rendered
  Chinese-body checks for newly discovered papers, separate from the original
  506-paper retry baseline.
- `guide-batch-03-ui.json` and `guide-batch-04-ui.json`: subsequent normal-UI
  generation observations. A submitted request is not a completed guide.
- `batch-03-review.json`: per-paper editorial decisions, conference-track
  distinctions and justified section memberships for the third published batch.
- `primary-html-review.json`: five primary-HTML inspections with document hashes,
  section/table counts and bibliography-title matches to indexed citation edges.
  A title match does not independently verify an author's identity or every edge.

At the third batch, 43 official conference/year title indexes contained 116,761
parsed titles. These produced a broad queue of 2,967 deduplicated candidates
across all discovery sources, most still awaiting semantic review. Separately,
25 actual AAAI 2026 issue pages were scanned (2,375 titles); 121 archive issue
entrances had been discovered across 2022–2026. Entrance discovery and partial
issue scans must not be presented as complete AAAI coverage.

The public 2026 ICML/NeurIPS Downloads pages and ECCV accepted-paper list were
followed from official navigation. Download-list entries retain individual-track
uncertainty until reviewed. Three arXiv queries have two saved result pages each;
their continuation offsets remain in `arxiv-search.json`. The withdrawn
ClimAgent preprint is held rather than treated as an unavailable overview.

The title index is deliberately broad. Medical cross-view papers, optimization
overhead, ordinary camera restoration and unrelated uses of "maps" can appear
as candidates. Abstract/method review and cross-source identity checks precede
inclusion. A title scan is not full semantic or citation coverage. Findings and
other ACL tracks must retain their distinction from main-conference papers.
NeurIPS main-track links are checked explicitly; a default creative-track page
must never be counted as the whole conference.

Public discovery utilities keep raw responses only in memory:

```sh
python scripts/discover_conference_papers.py --sources cvpr-2025,icml-2025 --limit 2
python scripts/expand_citation_frontier.py --seed <candidate-id> --openalex-id <verified-work-id>
python scripts/discover_arxiv_frontier.py --start 75 --max-results 75
```

Both utilities accept `--proxy`. The citation utility checks exact normalized
seed titles. Neither downloads PDFs or requests alphaXiv generation. A title
index should be supplemented with abstract/semantic search and recorded
backward/forward citation rounds, including continuation cursors where needed.
Existing and normally generated alphaXiv overviews follow the established full
English/Chinese import, attribution and checksum process. Temporary caches are
removed after validated installation. Only complete sourced batches are built
and published; failures remain pending.
