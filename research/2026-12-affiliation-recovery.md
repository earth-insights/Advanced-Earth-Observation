# Affiliation recovery — 7 December 2026

The first pass left 204 papers pending because extraction and follow-up were incomplete. Pending is not a statement that a paper has no institution.

| Initial cause | Initial papers | First recovery | Alternative-source follow-up | User confirmation | Still pending |
| --- | ---: | ---: | ---: | ---: | ---: |
| Author/address/footer extraction needed review | 118 | 113 | 4 | 1 | 0 |
| Publisher sources had not been processed | 69 | 58 | 11 | 0 | 0 |
| arXiv HTML route returned 404 | 9 | 9 | 0 | 0 | 0 |
| Title/author identity needed review | 8 | 8 | 0 | 0 | 0 |

**Current result: 848 / 848 papers have institution information; no empty institution records remain.** Of these, 847 records have public-source evidence and one (ControlEarth) was explicitly confirmed by the user. Among the original 204 gaps, 203 were recovered from public sources and the final one was supplied by the user. The first recovery added 188 records (644 → 832); the alternative-source follow-up added another 15 (832 → 847); user confirmation completed the last record (847 → 848). All original 832 affiliation records were preserved exactly during the follow-up.

Sources were paper-time author-affiliation statements in arXiv HTML, official publisher metadata, publisher-deposited Crossref author affiliations, and paper PDF pages. PDF bytes were processed in memory; no PDFs were saved. Previously verified affiliation records, paper IDs, topic memberships, and existing guides were preserved.

The extractor now handles address blocks and page-one bottom matter, preserves wrapped addresses, checks title aliases and Turkish author names, and uses publication-specific publisher metadata when arXiv is unavailable. Unresolved entries are retried by default rather than silently skipped; audit totals are recomputed on save.

## Alternative-source follow-up

The follow-up checked publisher author lists via a public text renderer, author-hosted papers, institutional repositories and publication records, publisher-supplied DOAJ metadata, arXiv version history and original author-submitted sources. The retained provenance distinguishes PDF front matter, publisher metadata, institutional publication associations and secondary bibliographic raw strings. It does not present every source as a paper PDF.

| Paper | Verified institutions / source | Provenance qualification |
| --- | --- | --- |
| Data Augmentation Approaches for Satellite Imagery | Oregon State University; Arizona State University; author-hosted AAAI PDF | Three explicit department-level affiliations on page one retained. |
| Point-to-Region Co-learning for Poverty Mapping at High Resolution Using Satellite Imagery | University of Maryland; University of Pittsburgh; The Aquaya Institute | Official AAAI author list retrieved through public text rendering after direct requests failed. |
| MaRS | Wuhan University | Official AAAI author list, also consistent with the author repository byline. |
| Auto-CM | University of Maryland; University of Iowa; University of Pittsburgh; North Carolina State University | Official AAAI author list via public text rendering. |
| Efficient Representation Learning of Satellite Image Time Series and Their Fusion for Spatiotemporal Applications | BITS Pilani | Official AAAI author list. The publisher names Arvind Ram; an erroneous OpenAlex author disambiguation was not copied. |
| LDS2AE | State Key Laboratory of Integrated Service Network, Xidian University | Official AAAI author list via public text rendering. |
| Style-Content Metric Learning for Multidomain Remote Sensing Object Recognition | Dalian University of Technology; Tsinghua University | Official AAAI author list via public text rendering. |
| RESTORE-DiT | Department of Land Surveying and Geo-Informatics, The Hong Kong Polytechnic University | Version of record PDF in the PolyU institutional repository. |
| SARCLIP | CUHK Institute of Space and Earth Information Science; Aerospace Information Research Institute, CAS; International Research Center of Big Data for Sustainable Development Goals; University of Chinese Academy of Sciences | Exact-title, author and DOI-matched CUHK institutional publication record, not a current author profile. |
| DreamCD | Beijing Normal University; Stanford University; The University of Tokyo | Department-level names retained from publication-specific DOAJ author metadata. A previous audit entry incorrectly called an identical Crossref title a different paper; its result is corrected, with the old result preserved in the audit history. |
| HIR-ALIGN | Xi’an Jiaotong University departments and MOE laboratory; Pazhou Laboratory (Huangpu) | Explicit author footnotes in arXiv v1, 13 May 2026. The later version omits affiliations. |
| Lightweight Adaptation of General-Purpose VLMs for Multispectral and SAR Image Understanding | Zhejiang University; Zhejiang Lab | Explicit eight-author v1 byline, 2 September 2026. The ten-author v2 omits affiliations. This does not assign institutions to the two authors added in v2. |
| Extending global-local view alignment for self-supervised learning with remote sensing imagery (DINO-MC) | The University of Melbourne | Exact DOI-matched university publication record associates Sachith Seneviratne and Michael Kirley with the institution. This is a publication-specific institutional association, not a PDF-printed affiliation or exhaustive author mapping. Commented LaTeX declarations were checked but were not used as rendered-paper evidence. |
| An LLM Agent for Automatic Geospatial Data Analysis (GeoAgent) | Université Paris Cité; Università degli Studi di Trento | Official ECML PKDD 2025 accepted version, retitled *Automating Geospatial Vision Tasks with a Large Language Model Agent*. Same four authors, method, benchmark and exact official project repository; publisher author-information section corroborates the affiliations. Last-two-author order differs between versions; existing repository author metadata was preserved. |
| Open-vocabulary generative vision-language models for creating a large-scale remote sensing change detection dataset (WHU-GCD) | School of Remote Sensing and Information Engineering, Wuhan University | Explicit publication-specific OpenAlex raw affiliation strings for all four authors, exact DOI/title match. This is a secondary bibliographic source; neither the publisher core-metadata response nor the official dataset page exposed affiliations, and the PDF was not obtained. Disambiguated current-author institutions were not used. |

Every added record retains its actual source URL, retrieval method, verification date and response/PDF hash. Renderer hashes are identified as response hashes, never PDF hashes. Downloaded PDFs and source archives were processed in memory; temporary response bodies and extracted text were removed after verification. Necessary provenance and source-check outcomes remain in `affiliation-audit.json` and `paper-affiliations.json`.

## User-confirmed completion

On 7 December 2026, the user explicitly confirmed **Shanghai Innovation Institute** for **ControlEarth: Controllable Ultra-High-Resolution Image Generation for Earth Observation** (`arxiv-2612.06315`). The website now displays that institution. Provenance is `explicit-user-confirmation`, with audit status `confirmed-by-user`; it is not labeled as independently verified publisher front matter or an affiliation map covering all 18 authors.

Earlier checks found only arXiv v1. Its PDF, author-submitted source, official project page and README listed the authors without an explicit author-to-institution mapping. The paper's data/computing-resource acknowledgement alone was not treated as affiliation evidence. Those source-check results remain in the audit history; the later explicit user confirmation resolves the empty display record. Future source verification may supplement this provenance without silently recasting the current confirmation as published evidence.
