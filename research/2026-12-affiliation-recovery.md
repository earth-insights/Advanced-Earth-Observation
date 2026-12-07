# Affiliation recovery — 7 December 2026

The first pass left 204 papers pending because extraction and follow-up were incomplete. Pending is not a statement that a paper has no institution.

| Initial cause | Initial papers | Recovered in this pass | Still pending |
| --- | ---: | ---: | ---: |
| Author/address/footer extraction needed review | 118 | 113 | 5 |
| Publisher sources had not been processed | 69 | 58 | 11 |
| arXiv HTML route returned 404 | 9 | 9 | 0 |
| Title/author identity needed review | 8 | 8 | 0 |

**Result: 188 additional papers verified; 832 / 848 papers have sourced affiliations; 16 remain unresolved.**

Sources were paper-time author-affiliation statements in arXiv HTML, official publisher metadata, publisher-deposited Crossref author affiliations, and paper PDF pages. PDF bytes were processed in memory; no PDFs were saved. Previously verified affiliation records, paper IDs, topic memberships, and existing guides were preserved.

The extractor now handles address blocks and page-one bottom matter, preserves wrapped addresses, checks title aliases and Turkish author names, and uses publication-specific publisher metadata when arXiv is unavailable. Unresolved entries are retried by default rather than silently skipped; audit totals are recomputed on save.

## Remaining source-specific work

The Wednesday/Saturday maintenance reads `affiliation-audit.json`. Every unresolved row now includes sources actually tried, a reason, a verification date, and a next action. Retry a source failure later; for missing metadata, move to the official paper/author-hosted accepted version instead of repeating an empty metadata response.

### Author blocks did not state affiliations (5)

- **Extending global-local view alignment for self-supervised learning with remote sensing imagery** (`arxiv-2303.06670`). Verify the official publication or an author-hosted copy of this exact paper; use a publication-specific affiliation statement, not a current author profile.
- **An LLM Agent for Automatic Geospatial Data Analysis** (`arxiv-2410.18792`). Verify the official publication or an author-hosted copy of this exact paper; use a publication-specific affiliation statement, not a current author profile.
- **ControlEarth: Controllable Ultra-High-Resolution Image Generation for Earth Observation** (`arxiv-2612.06315`). Verify the official publication or an author-hosted copy of this exact paper; use a publication-specific affiliation statement, not a current author profile.
- **HIR-ALIGN: Enhancing Hyperspectral Image Restoration via Diffusion-Based Data Generation** (`arxiv-2605.13581`). Verify the official publication or an author-hosted copy of this exact paper; use a publication-specific affiliation statement, not a current author profile.
- **Lightweight Adaptation of General-Purpose VLMs for Multispectral and SAR Image Understanding** (`arxiv-2609.02187`). Verify the official publication or an author-hosted copy of this exact paper; use a publication-specific affiliation statement, not a current author profile.

### Available publisher metadata omitted affiliations (4)

- **SARCLIP: a multimodal foundation framework for SAR imagery via contrastive language-image pre-training** (`doi-3db37dad425991`). Locate the author-hosted accepted paper or inspect the publisher author-affiliation panel; verify paper identity and retain the exact paper source.
- **Open-vocabulary generative vision-language models for creating a large-scale remote sensing change detection dataset** (`paper-d4013d3daa9890`). Locate the author-hosted accepted paper or inspect the publisher author-affiliation panel; verify paper identity and retain the exact paper source.
- **DreamCD: A change-label-free framework for change detection via a weakly conditional semantic diffusion model in optical VHR imagery** (`paper-a90ef273f1d59f`). Locate the author-hosted accepted paper or inspect the publisher author-affiliation panel; verify paper identity and retain the exact paper source.
- **RESTORE-DiT: Reliable satellite image time series reconstruction by multimodal sequential diffusion transformer** (`doi-d148988936f831`). Locate the author-hosted accepted paper or inspect the publisher author-affiliation panel; verify paper identity and retain the exact paper source.

### AAAI article/PDF routes returned HTTP 520 (7)

- **Data Augmentation Approaches for Satellite Imagery** (`paper-0708c4d175a22b`). Retry the official AAAI article and recorded PDF URLs in a later maintenance pass; inspect the author-affiliation block once the publisher route responds.
- **MaRS: A Multi-modality Very-high-resolution Remote Sensing Foundation Model with Cross-Granularity Meta-Modality Learning** (`paper-248010cb27a7e2`). Retry the official AAAI article and recorded PDF URLs in a later maintenance pass; inspect the author-affiliation block once the publisher route responds.
- **Efficient Representation Learning of Satellite Image Time Series and Their Fusion for Spatiotemporal Applications** (`paper-82e00814e55e73`). Retry the official AAAI article and recorded PDF URLs in a later maintenance pass; inspect the author-affiliation block once the publisher route responds.
- **LDS2AE: Local Diffusion Shared-Specific Autoencoder for Multimodal Remote Sensing Image Classification with Arbitrary Missing Modalities** (`paper-bee1a0ce7ff419`). Retry the official AAAI article and recorded PDF URLs in a later maintenance pass; inspect the author-affiliation block once the publisher route responds.
- **Style-Content Metric Learning for Multidomain Remote Sensing Object Recognition** (`paper-ebf9fa516eb13a`). Retry the official AAAI article and recorded PDF URLs in a later maintenance pass; inspect the author-affiliation block once the publisher route responds.
- **Point-to-Region Co-learning for Poverty Mapping at High Resolution Using Satellite Imagery** (`paper-222fb4675b57b4`). Retry the official AAAI article and recorded PDF URLs in a later maintenance pass; inspect the author-affiliation block once the publisher route responds.
- **Auto-CM: Unsupervised Deep Learning for Satellite Imagery Composition and Cloud Masking Using Spatio-Temporal Dynamics** (`paper-57eff68c5205c3`). Retry the official AAAI article and recorded PDF URLs in a later maintenance pass; inspect the author-affiliation block once the publisher route responds.
