# Research Atlas maintenance

The atlas is a static, searchable, bilingual view of this repository. There is no
backend, paid API, or build-time network dependency. The site uses the existing
Markdown topics as its editorial source of truth. Visitor statistics are provided
separately by the site's MapMyVisitors widget.

## Visitor statistics

The visitor map sits between the title and copy in the homepage About section,
with no separate visitor heading or statistics link. On paper pages it is
centered above the footer. It uses the official MapMyVisitors script configured in
`prepareVisitorMap()` in `site/assets/app.js`. Its background, land, markers, and
text colors match the atlas palette. The linked statistics dashboard is
https://mapmyvisitors.com/web/1c9vz. The same widget runs on the homepage and
individual paper pages. Only the deployed site loads the tracking script;
local previews and browsers with Do Not Track enabled show the dashboard link
instead. A loading failure also leaves a direct statistics link available.
No account credentials are stored in the site.

## Source files

- `*.md`: curated paper titles, publication years, sections, and links.
- `data/topics.json`: English and Chinese display names for the topic files.
- `data/paper-affiliations.json`: verified paper-time institution names, paper
  source URLs, extraction method, and verification dates. Missing information is
  omitted in the UI. Institutions are searchable and appear on cards and both
  kinds of paper detail page. Do not substitute current profile affiliations.
- `data/paper-metadata.json`: stable paper IDs, author metadata, sourced
  abstracts or original briefs, provenance, and verified alphaXiv links.
- `data/guides/<paper-id>.json`: complete alphaXiv overviews and Chinese versions when available; sourced original notes for papers without an overview.
- `data/highlights.json`: the latest repository update, its complete added-paper ID
  snapshot, and up to eight representative papers with short source-grounded reasons.
- `site/`: accessible, responsive HTML, CSS, JavaScript, and local SVG artwork.
- `scripts/sync_catalog.py`: parse topic entries, preserve all memberships,
  merge records, validate sources and bilingual coverage, and sort papers.
- `scripts/build_site.py`: generate the searchable catalog, permanent paper
  pages, a no-JavaScript index, structured metadata, sitemap, and 404 page.
- `.github/workflows/pages.yml`: validate, build, and deploy to GitHub Pages.

## Add or update a paper

The resumable 2022–2026 conference/backward-and-forward-citation expansion is
tracked in [`research/2026-12-conference-audit/`](../research/2026-12-conference-audit/).
Its coverage matrix distinguishes title scanning from completed abstract and
citation review; candidate hits are not automatically added to the library.
The temporary expansion schedule is separate from weekly maintenance.

For each routine pass, read the actual paper cards in the alphaXiv topic feed
in latest-first order, continuing through the previous coverage checkpoint with
a recent overlap. An HTTP 200 landing-page shell without cards is a failed feed
check. Use the signed-in visible page when necessary. Save the reviewed date
range, boundary paper, identifiers, and per-paper include/already-present/exclude
decisions in `research/maintenance/`; record overview generation separately from
editorial selection. Report reviewed, added, excluded, and pending counts. Do not
stop at an arbitrary number of additions or silently drop relevant papers while
their overviews are queued. Preserve pending records for the next pass.

RSDL (<https://rsdl.info/papers>) supplies paper-name discovery leads. For each
potentially relevant title, search alphaXiv first using the paper name, acronym
and title aliases, and verify the matching paper's identity. When found, use its
paper metadata and complete overview directly; import the English original and
Chinese version, or request a missing overview through the normal visible
Generate overview control. A missing overview is not a missing paper. Only when
no matching alphaXiv paper can be found should discovery fall back to arXiv,
publishers, author projects or other reliable sources. Access to the RSDL-linked
WeChat article or a publisher page is not a prerequisite for an alphaXiv match.
The archive also contains news, tutorials, recruitment, calls and roundups;
these are not individual paper entries. Do not use the article date, venue or a
frontier tag as a substitute for evaluating the paper. Deduplicate by verified
identifier, DOI and title, including renamed preprints. Record inventory coverage
separately from completed paper review, and retain unresolved leads. The initial
RSDL recovery is tracked in `research/maintenance/2026-12-09-rsdl.json`.

Datasets and benchmarks belong under `## Datasets & Benchmarks` in the relevant
research topic, without finer groupings or `###` headings inside this section.
Merge its paper entries in chronological order. Treat this as an ordinary
subtopic, using the same subtopic selector as other sections, and keep the label
`Datasets & Benchmarks` in English in both language modes.
Do not add a dedicated sidebar entry, a global dataset-only filter or a separate
dataset block in the complete paper index. `benchmarks.md` and `large_dataset.md`
are compatibility indexes, not independent research topics. Their former website
topic query links fall back to all research. Keep stable paper IDs and guide hashes unchanged
when reorganizing memberships.

To populate institution names without retaining PDFs or paper bodies, run
`python scripts/sync_affiliations.py`. This resumable network task needs
`requests` and `beautifulsoup4`; the ordinary build remains offline. It accepts
explicit affiliation elements, author-address blocks, first-page bottom matter,
and affiliation statements in author footnotes. It checks paper identity using
the title/recorded aliases or the arXiv identifier and author names. For papers
without an arXiv identifier, it also checks publication-specific publisher
deposits in Crossref and explicit publisher HTML affiliation metadata.
Unresolved records in `research/affiliation-audit.json` are retried by default;
`--status` restricts the batch and `--limit` bounds it. `--retry` remains a
compatibility flag. Audit totals are recomputed whenever results are saved.

Review extracted names before publication. A pending record means verification
is incomplete, not that the paper has no institution. Inspect its `reason`,
`attemptedSources`, and `nextAction`, then use the official paper/publisher
front matter, a publication-specific metadata deposit, or an author-hosted copy
of the same paper. If HTML omits an affiliation present in the PDF, read only
the pages needed, retain provenance rather than the PDF, and delete any
temporary download after checking it. Do not infer institutions from email
domains, funder acknowledgements, or the authors' current profiles. A failed
HTML route is not evidence that the PDF or publisher version is unavailable.
Alternative sources include author-hosted accepted papers, institutional
repositories, exact-publication institutional records, publisher-supplied DOAJ
metadata and earlier arXiv versions. Record the actual version and any author-list
changes. If a public text renderer is used, retain its retrieval URL and mark its
hash as a response hash. Publication-specific raw affiliation strings from a
secondary bibliographic source must be labeled as such; do not substitute its
disambiguated author-profile institutions. Distinguish an institutional
publication association from an exhaustive author-affiliation map. Acknowledged
resource providers and commented template institutions are not affiliations.
The December recovery and remaining source-specific tasks are documented in
[`research/2026-12-affiliation-recovery.md`](../research/2026-12-affiliation-recovery.md).

1. Verify the paper's identity and relevance to the repository scope. Add it to
   the appropriate Markdown section in chronological order. Retain memberships
   in more than one topic when useful.
2. Add sourced metadata to `data/paper-metadata.json`. New arXiv records normally
   use `arxiv-<identifier>` as their ID. Keep an existing record's ID stable when
   adding a newly discovered arXiv version. `identityUrls` maps its original
   paper links back to that stable ID. Avoid a second record for the same paper.
   Add verified paper-time institutions to `data/paper-affiliations.json`, with
   their paper source and verification date. Resume unresolved institution
   records from `research/affiliation-audit.json` when maintaining existing papers.
3. Obtain an abstract from a source with redistribution rights, or write a
   short original research brief from the paper or first-party author material.
   Record `abstractSource` and `metadataSource`. Use `published` only for a known
   exact date; `publicationDate` may retain a year or month without inventing a
   day. The year listed in the topic Markdown controls the website's year.
4. Write `data/guides/<paper-id>.json` with `id`, `basis`, `en`, and `zh`.
   Both languages need `question`, `method`, and `contribution`. Supported basis
   values are `abstract`, `paper`, and `project-description`. Use specific,
   source-grounded statements; do not infer experimental results from a title.
   Preserve technical terms such as Transformer, Agent, VLM, LLM, and Embedding.
5. When adding `alphaXivUrl`, verify that the `/abs/<identifier>` page returns
   matching paper metadata, not merely an HTTP 200 error shell. Record
   `alphaXivVerifiedAt`. Keep the original paper link when the page cannot be
   confirmed. An abstract page is not evidence that an AI overview exists.
6. After an update that adds papers, refresh `data/highlights.json`: set the
   repository update date and a stable batch label, record all new stable IDs in
   `addedPaperIds`, and choose up to eight of these as `papers` (normally 4–6;
   select fewer when the batch is small). Give each pick a short
   `label` and specific `reason.en` / `reason.zh` based on its source. Cover
   distinct methods, tasks, or evaluation questions. These are representative
   additions, not a ranking by publication date. Do not turn example keywords
   from a search request into fixed homepage priorities. Keep the previous
   selection when a maintenance pass adds no papers. The strict build rejects
   unknown IDs, duplicates, out-of-batch picks, future dates, and missing copy.
7. Run the tests and strict build below, then review the changed pages. Push to
   `main` to publish. A missing guide or source fails the build visibly.

```json
{
  "id": "arxiv-2507.22291",
  "basis": "abstract",
  "en": {
    "question": "A source-grounded description of the research question.",
    "method": "A specific description of the method.",
    "contribution": "The contribution supported by the source."
  },
  "zh": {
    "question": "基于来源的研究问题。",
    "method": "具体方法，保留技术术语。",
    "contribution": "来源能够支持的贡献。"
  }
}
```

Papers are deduplicated for display while preserving every topic and section
membership. Default order follows the repository: listed year, then first arXiv
submission order; records with only a year come last within that year. The
user may select newest-first or title order in the browser.

## Preview and validate

Python 3.10 or later is sufficient; the build and tests use the standard library.

```sh
python -m pip install "beautifulsoup4>=4.12,<5"  # HTML-parser regression tests only
python -m unittest discover -s tests -v
node --test tests/test_browser_helpers.cjs
python scripts/build_site.py
python -m http.server 8000 --directory _site
```

Open `http://localhost:8000`. Check search, theme/year/code filters, chronological
ordering, both guide languages, saved papers, citation copy, and a permanent
paper page at desktop and mobile widths. Reading lists and language preferences
stay in the visitor's local browser storage.

For a local work-in-progress preview only, `--allow-incomplete` bypasses metadata
coverage errors. Deployment always uses strict validation. `_site/` is generated
output and is not committed. Use a fresh output directory to discard old preview
pages after removing a paper; GitHub Actions always builds in a clean checkout.

## Sources and attribution

- Paper titles, authors, and abstracts marked `arXiv metadata (CC0)` come from
  the [official arXiv API](https://info.arxiv.org/help/api/tou.html), whose
  descriptive metadata is made available under CC0. This does not imply that
  full paper PDFs or figures are CC0.
- Other entries use an original research brief with a first-party or publisher
  source. Complete publisher abstracts used during research are not included
  unless a reusable source is established.
- Existing alphaXiv AI Overviews are imported in full, with their existing
  Chinese versions when available. Each imported guide is attributed to alphaXiv
  and links to the matching source-language overview. The source URL, verification
  timestamp, original checksum, and published checksum are recorded per language.
  Technical terms such as Agent and Transformer are retained in Chinese text.
- When alphaXiv has no existing overview, retain the original notes based on the
  stated source while requesting generation through the signed-in paper page's
  normal **Generate overview** control. Confirm that the request is accepted;
  a queued request is not a completed overview. Check back for the finished
  English body and its Chinese version, then import both. Do not submit a second
  request for an already queued paper. Login, quota, and generation failures
  remain pending work, not evidence that the paper is absent from alphaXiv.
  Write an independent guide only after checking that alphaXiv has no matching
  paper, using its identifier, DOI, title, and aliases where available. Never
  label an independent guide as an alphaXiv original.
- `data/alphaxiv-status.json` records the checked overview state for every paper;
  `data/alphaxiv-matches.json` records verified identifiers for publisher-linked
  entries without changing stable paper IDs or repository chronology.
- Fetch existing overviews with `python scripts/import_alphaxiv.py --apply`
  (`requests` and `beautifulsoup4` are needed only for this network utility).
  Use `--proxy URL` when the local environment requires a proxy. The importer
  uses a small concurrency limit and a request interval, caches outside the
  repository, and does not request new overview generation. Check unresolved
  states and translate any missing Chinese version before applying. Normal
  builds remain offline and require only Python standard-library modules.
- A `/zh/abs/` URL can still display an English overview. When this happens,
  use the paper's language menu and select **中文** to request the normal
  alphaXiv translation, then verify the Chinese body before importing it.
  Do not treat a Chinese URL alone as a completed Chinese translation.
- `data/alphaxiv-generation.json` records the existing-library generation pass.
  Its queued observations are historical request receipts, not assertions that
  generation completed or remains active. Read `data/alphaxiv-status.json` for
  the latest checked body, translation, and import state. Recheck existing
  requests before deciding whether a new generation request is needed. Keep
  a generating paper tab open until it completes or reports an error; do not
  assume that the initial queued animation establishes a durable background
  job after navigation. Use small batches and respect rate-limit messages.
  After a generation-frequency warning, pause all new generation submissions,
  retry one paper after the cooldown, and extend the wait if the warning recurs.
  Space subsequent individual requests rather than restarting a burst. Prepare
  the next paper page during the pacing interval and let it finish loading
  before using the generation control. Verify the matching paper URL and the
  service receipt after submission; an unexpected author-page navigation or
  missing receipt is not an accepted request and requires a later recheck. Record
  the actual warning, check time, and next retry time in the generation audit;
  connection resets and a return to the missing screen are separate observations,
  not proof of a frequency limit. A temporary retry task may continue the backlog
  without changing the Wednesday/Saturday maintenance schedule; remove that task
  only after the verified-identifier backlog is imported and deployed.
- For an existing library, use
  `python scripts/import_alphaxiv.py --pending-only --recheck --apply --clean-cache`
  to check unfinished papers and merge complete bilingual results without
  rewriting the previously imported guides. `--ids <stable-id>,...` can restrict
  a batch. An incremental apply requires the existing full-library audit.
  Missing translations stay pending and keep the previous guide. Failed
  rechecks preserve a previously published overview and its provenance.
- Do not download a paper PDF when an alphaXiv overview exists or is being
  generated. Prefer online first-party material for independent guides. If a
  public paper must be downloaded, use temporary task storage and remove the
  downloaded body and extracted full text after reading and verification.
  Do not retain PDF archives or extra copies. Keep the published guides,
  metadata, source URLs, and checksums. `--clean-cache` removes only identified
  response files outside the repository after a successful import; it never
  deletes the committed guide data.
- The catalog contains brief bilingual excerpts. Full overviews are loaded
  per paper in the dialog; both complete languages are also rendered into each
  static paper page. Headings, tables, figures, links, and native MathML are
  preserved while scripts, event handlers, and source-site controls are removed.
- The hero globe uses public-domain land geometry from
  [Natural Earth](https://www.naturalearthdata.com/about/terms-of-use/), projected
  and styled on Canvas. Imported overviews can reference original alphaXiv
  figures or videos; these load on demand. The site loads no external fonts.

## GitHub Pages

Repository Settings → Pages should use **GitHub Actions** as its source. The
workflow needs `contents: read`, `pages: write`, and `id-token: write` and deploys
only `_site/`. No GitHub token, research cache, downloaded PDFs, or private files
are part of the site artifact. The public address is:

`https://earth-insights.github.io/Advanced-Earth-Observation/`

## Observatory interface

The homepage uses a dark navy and cyan palette. The complete topic navigation
represents the full collection; the hero does not privilege individual research
keywords. Highlights have an explicit repository-update date, separate from each
paper's publication year. Their click targets use the same notes and permanent
paper pages as the main library.

`site/assets/globe.js` projects Natural Earth land geometry onto a rotating
orthographic globe with Canvas 2D, without a third-party graphics library.
`site/assets/land.json` is a rounded-coordinate derivative of the public-domain
Natural Earth 1:110m land data. The globe supports pointer dragging and arrow keys. It starts still for reduced-motion users,
suspends rendering offscreen and in background tabs, caps the pixel ratio at two,
and draws at approximately 24 fps. Geometry fetch failure leaves a usable globe
grid and does not affect the library. All animations respect reduced motion.

When reviewing interface changes, also check highlight links and translations,
real continent movement, dragging, offscreen suspension,
reduced-motion behavior, keyboard focus, hover feedback, and small-screen cards.
