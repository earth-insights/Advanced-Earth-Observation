"""Generate a dependency-free GitHub Pages site with a static page for every paper."""
from __future__ import annotations

import argparse
import html
import json
import re
import shutil
from pathlib import Path
from xml.sax.saxutils import escape as xml_escape

from sync_catalog import ROOT, make_catalog, public_url
from guide_content import is_imported, is_rich, render_guide, summary

BASE_URL = "https://earth-insights.github.io/Advanced-Earth-Observation/"
REPO_URL = "https://github.com/earth-insights/Advanced-Earth-Observation"
LABELS = {
    "en": {"question": "The question", "method": "The approach", "contribution": "Why it matters"},
    "zh": {"question": "研究问题", "method": "核心方法", "contribution": "研究价值"},
}


def esc(value):
    return html.escape(str(value or ""), quote=True)


def abstract_text(value):
    # arXiv CC0 metadata can retain TeX prose formatting. Keep the source raw,
    # and unwrap only known text commands when displaying it.
    value = str(value or "")
    pattern = r"\\(?:textit|textbf|textrm|textsf|texttt|emph)\{([^{}]*)\}"
    while re.search(pattern, value):
        value = re.sub(pattern, r"\1", value)
    return value


def link(url, label, primary=False):
    if not public_url(url):
        raise ValueError(f"Invalid public URL for {label}")
    return f'<a class="detail-link{" primary" if primary else ""}" href="{esc(url)}" target="_blank" rel="noopener noreferrer">{esc(label)} ↗</a>'


def bibtex(p):
    clean = lambda s: str(s).replace("{", "").replace("}", "")
    fields = {"title": p["title"]}
    if p["authors"]:
        fields["author"] = " and ".join(p["authors"])
    fields["year"] = p["year"]
    if p.get("arxiv"):
        fields.update(eprint=p["arxiv"], archivePrefix="arXiv")
    if p.get("doi"):
        fields["doi"] = p["doi"]
    fields["url"] = next((x["url"] for x in p["links"] if x["label"].lower() == "paper"), p["metadataSource"])
    return "@" + ("misc" if p.get("arxiv") else "article") + "{" + clean(p["id"]).replace("-", "").replace(".", "") + ",\n" + ",\n".join(f"  {key} = {{{clean(value)}}}" for key, value in fields.items()) + "\n}"


def shell(title, description, content, base, canonical):
    return f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="description" content="{esc(description[:280])}"><meta name="theme-color" content="#080f1d">
<meta name="app-base" content="{base}"><link rel="canonical" href="{esc(canonical)}">
<meta property="og:title" content="{esc(title)}"><meta property="og:description" content="{esc(description[:280])}">
<title>{esc(title)} · Earth Observation Research Atlas</title><link rel="icon" href="{base}assets/mark.svg" type="image/svg+xml">
<link rel="stylesheet" href="{base}assets/style.css"><script src="{base}assets/app.js" defer></script></head>
<body><a class="skip-link" href="#main">Skip to paper</a><header class="masthead">
<a class="brand" href="{base}"><img src="{base}assets/mark.svg" width="34" height="34" alt=""><span>ADVANCED<br><strong>EARTH OBSERVATION</strong></span></a>
<div class="header-actions"><button id="language-toggle" class="language-button" type="button">中文 ↔ EN</button><a class="repo-link" href="{REPO_URL}" target="_blank" rel="noopener noreferrer">GitHub ↗</a></div></header>
<main id="main">{content}</main><footer><a class="footer-brand" href="{base}">EARTH INSIGHTS ↗</a><p data-i18n="footer">Open knowledge, for a planet we share.</p></footer><div id="toast" class="toast" role="status" aria-live="polite"></div></body></html>'''


def paper_page(p, topics):
    primary = next((x["url"] for x in p["links"] if x["label"].lower() == "paper"), p["metadataSource"])
    links = [link(primary, "Read paper", True)]
    overview_url = p.get("alphaXivUrl") or p["guide"].get("source", {}).get("languages", {}).get("en", {}).get("url")
    if overview_url:
        links.append(link(overview_url + "#overview", "alphaXiv"))
    for item in p["links"]:
        if item["url"] != primary and item["url"] != p.get("alphaXivUrl"):
            links.append(link(item["url"], item["label"]))
    guide_sections = []
    for lang in ("en", "zh"):
        parts = render_guide(p["guide"], lang)
        guide_sections.append(f'<div data-guide-content="{lang}" lang="{lang}" {"hidden" if lang == "zh" else ""}>{parts}</div>')
    if is_imported(p["guide"]):
        sources = p["guide"]["source"]["languages"]
        source_attrs = " ".join(f'data-source-{lang}="{esc(sources[lang]["url"])}#overview"' for lang in ("en", "zh"))
        provenance = f'<p class="guide-provenance" data-guide-origin="alphaxiv" {source_attrs}><span data-i18n="alphaXivAttribution">Reproduced from</span> <a href="{esc(sources["en"]["url"])}#overview" target="_blank" rel="noopener noreferrer">alphaXiv</a></p>'
    else:
        source = p["guide"].get("source", {})
        provenance = f'<p class="guide-provenance"><span data-i18n="guideNote">AI-generated reading guide, independently based on the source below.</span><br>Source: <a href="{esc(source.get("url") or p.get("guideSource") or p["metadataSource"])}" target="_blank" rel="noopener noreferrer">{esc(source.get("name") or p["abstractSource"])}</a></p>'
    abstract_label = "Paper abstract" if p.get("abstractSource", "").startswith("arXiv") else "Research brief"
    topic_links = " / ".join(f'<a href="../../?topic={esc(t)}#library">{esc(topics[t]["name"])}</a>' for t in p["topics"])
    affiliations = ''
    if p.get('affiliations'):
        affiliations = f'<div class="paper-affiliations"><p class="affiliation-list">{esc(" · ".join(p["affiliations"]))}</p><a class="affiliation-source" href="{esc(p["affiliationSource"]["url"])}" target="_blank" rel="noopener noreferrer" data-i18n="affiliationSource">Affiliation source ↗</a></div>'
    content = f'''<article class="paper-detail standalone"><a class="back-link" href="../../#library" data-i18n="back">← Back to the collection</a>
<div class="detail-meta"><span class="year-badge">{p["year"]}</span><span>{esc(p["venue"])}</span><span>·</span>{topic_links}</div>
<h1>{esc(p["title"])}</h1><p class="author-list">{esc(" · ".join(p["authors"]))}</p>{affiliations}<div class="detail-links">{"".join(links)}</div>
<section class="detail-section"><h2>{abstract_label}</h2><p class="abstract-text">{esc(abstract_text(p["abstract"]))}</p></section>
<section class="detail-section"><div class="detail-section-header"><h2 data-i18n="guide">AI field notes</h2><div class="guide-languages" aria-label="Guide language"><button type="button" data-guide-lang="en" aria-pressed="true">EN</button><button type="button" data-guide-lang="zh" aria-pressed="false">中文</button></div></div>
{"".join(guide_sections)}{provenance}</section>
<section class="detail-section"><h2>Cite this paper</h2><pre id="citation-text" class="citation-text">{esc(bibtex(p))}</pre><div class="detail-bottom"><button type="button" data-copy="{esc(p["id"])}" data-i18n="copyCitation">Copy BibTeX</button><button type="button" data-save="{esc(p["id"])}" data-i18n="save">Save to reading list</button></div></section></article>'''
    page = shell(p["title"], summary(p["guide"]), content, "../../", BASE_URL + "papers/" + p["id"] + "/")
    structured = {"@context": "https://schema.org", "@type": "ScholarlyArticle", "headline": p["title"], "url": BASE_URL + "papers/" + p["id"] + "/",
                  "author": [{"@type": "Person", "name": a} for a in p["authors"]], "datePublished": str(p["published"] or p["year"])[:10], "abstract": p["abstract"]}
    return page.replace("</head>", '<script type="application/ld+json">' + json.dumps(structured, ensure_ascii=False).replace("<", "\\u003c") + "</script></head>")


def build(output, allow_incomplete=False):
    catalog, warnings = make_catalog(allow_incomplete)
    output.mkdir(parents=True, exist_ok=True)
    shutil.copytree(ROOT / "site", output, dirs_exist_ok=True)
    (output / "data").mkdir(exist_ok=True)
    # Overview bodies are loaded only when a reader opens a paper; the index
    # retains bilingual excerpts and attribution, not hundreds of long essays.
    index = {**catalog, "papers": []}
    guide_dir = output / "data/guides"
    guide_dir.mkdir(exist_ok=True)
    for paper in catalog["papers"]:
        item = {**paper}
        if is_rich(paper["guide"]):
            guide = paper["guide"]
            item["guide"] = {"id": guide["id"], "basis": guide["basis"], "source": guide["source"], **{lang: {"summary": summary(guide, lang)} for lang in ("en", "zh")}}
            if guide.get("format"):
                item["guide"]["format"] = guide["format"]
            item["guideUrl"] = "data/guides/" + paper["id"] + ".json"
            (guide_dir / (paper["id"] + ".json")).write_text(json.dumps(guide, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
        index["papers"].append(item)
    (output / "data/catalog.json").write_text(json.dumps(index, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    (output / ".nojekyll").touch()
    topics = {t["id"]: t for t in catalog["topics"]}
    for paper in catalog["papers"]:
        folder = output / "papers" / paper["id"]
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "index.html").write_text(paper_page(paper, topics), encoding="utf-8")
    # A complete index works without JavaScript and makes every paper discoverable.
    sections = []
    for topic in catalog["topics"]:
        subset = [p for p in catalog["papers"] if topic["id"] in p["topics"]]
        resource_ids = {p['id'] for p in subset if any(m['topic'] == topic['id'] and m['section'] == 'Datasets & Benchmarks' for m in p['memberships'])}
        row = lambda p: f'<li><span class="year-badge">{p["year"]}</span> <a href="{esc(p["id"])}/">{esc(p["title"])}</a></li>'
        items = ''.join(row(p) for p in subset if p['id'] not in resource_ids)
        resources = ''.join(row(p) for p in subset if p['id'] in resource_ids)
        resource_section = '<h3>Datasets &amp; Benchmarks / 数据集与基准</h3><ol>' + resources + '</ol>' if resources else ''
        sections.append(f'<section><h2 id="{esc(topic["id"])}">{esc(topic["name"])} / {esc(topic["nameZh"])}</h2><ol>{items}</ol>{resource_section}</section>')
    content = '<div class="paper-index"><a class="back-link" href="../#library">← Search and filter</a><h1>The complete research index</h1><p>' + str(len(catalog["papers"])) + ' papers · ' + str(len(catalog["topics"])) + ' research themes · oldest first</p>' + "".join(sections) + '</div>'
    (output / "papers/index.html").write_text(shell("The complete research index", "Browse all papers by topic and year.", content, "../", BASE_URL + "papers/"), encoding="utf-8")
    urls = [BASE_URL, BASE_URL + "papers/"] + [BASE_URL + "papers/" + p["id"] + "/" for p in catalog["papers"]]
    sitemap = '<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + "".join(f'<url><loc>{xml_escape(url)}</loc></url>' for url in urls) + '</urlset>'
    (output / "sitemap.xml").write_text(sitemap, encoding="utf-8")
    (output / "robots.txt").write_text("User-agent: *\nAllow: /\nSitemap: " + BASE_URL + "sitemap.xml\n", encoding="utf-8")
    (output / "404.html").write_text(shell("Page not found", "Return to the research atlas.", '<div class="paper-index"><h1>That page has moved.</h1><p><a href="/Advanced-Earth-Observation/">Return to the research collection →</a></p></div>', "/Advanced-Earth-Observation/", BASE_URL), encoding="utf-8")
    print(json.dumps({"papers": len(catalog["papers"]), "memberships": catalog["entryCount"], "topics": len(topics), "warnings": len(warnings), "output": str(output)}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default="_site")
    parser.add_argument("--allow-incomplete", action="store_true")
    args = parser.parse_args()
    build(ROOT / args.output, args.allow_incomplete)
