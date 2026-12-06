# Research Atlas maintenance

The atlas is a static, searchable, bilingual view of this repository. There is no
backend, paid API, analytics script, or build-time network dependency. The site
uses the existing Markdown topics as its editorial source of truth.

## Source files

- `*.md`: curated paper titles, publication years, sections, and links.
- `data/topics.json`: English and Chinese display names for the topic files.
- `data/paper-metadata.json`: stable paper IDs, author metadata, sourced
  abstracts or original briefs, provenance, and verified alphaXiv links.
- `data/guides/<paper-id>.json`: independent English and Chinese AI reading notes.
- `site/`: accessible, responsive HTML, CSS, JavaScript, and local SVG artwork.
- `scripts/sync_catalog.py`: parse topic entries, preserve all memberships,
  merge records, validate sources and bilingual coverage, and sort papers.
- `scripts/build_site.py`: generate the searchable catalog, permanent paper
  pages, a no-JavaScript index, structured metadata, sitemap, and 404 page.
- `.github/workflows/pages.yml`: validate, build, and deploy to GitHub Pages.

## Add or update a paper

1. Verify the paper's identity and relevance to the repository scope. Add it to
   the appropriate Markdown section in chronological order. Retain memberships
   in more than one topic when useful.
2. Add sourced metadata to `data/paper-metadata.json`. New arXiv records normally
   use `arxiv-<identifier>` as their ID. Keep an existing record's ID stable when
   adding a newly discovered arXiv version. `identityUrls` maps its original
   paper links back to that stable ID. Avoid a second record for the same paper.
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
6. Run the tests and strict build below, then review the changed pages. Push to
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
python -m unittest discover -s tests -v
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
- English and Chinese AI notes are independently written from the stated
  abstract, paper, or author project material. They are not alphaXiv summaries.
  Each detail page identifies its source; project-based notes retain that basis.
- alphaXiv is linked as an external reading destination. Its long AI overviews
  are not mirrored in this repository.
- The hero globe uses public-domain land geometry from
  [Natural Earth](https://www.naturalearthdata.com/about/terms-of-use/), projected
  and styled into a local SVG. The site loads no remote images or fonts.

## GitHub Pages

Repository Settings → Pages should use **GitHub Actions** as its source. The
workflow needs `contents: read`, `pages: write`, and `id-token: write` and deploys
only `_site/`. No GitHub token, research cache, downloaded PDFs, or private files
are part of the site artifact. The public address is:

`https://earth-insights.github.io/Advanced-Earth-Observation/`
