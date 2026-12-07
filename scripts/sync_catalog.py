"""Build the public paper catalog from the maintained Markdown and sourced metadata.

No network access or third-party Python packages are needed. Missing metadata or
guides fail the build rather than publishing placeholders.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import unicodedata
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

from guide_content import content_hash, is_imported, is_rich, plain_text, summary

ROOT = Path(__file__).resolve().parents[1]


def normalize(value):
    return re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode().lower())


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def public_url(value):
    parsed = urlparse(value or "")
    return parsed.scheme in ("http", "https") and bool(parsed.hostname) and not parsed.username and not parsed.password


def chrono(paper):
    # Keep the repository's listed venue year authoritative. arXiv IDs order
    # first submissions within that year; papers known only by year come last.
    return (paper["year"], paper.get("arxiv") or "9999.99999", paper.get("sourceOrder", 0))


def load_highlights(paper_ids):
    """Validate an editorial selection against its recorded repository update."""
    path = ROOT / "data/highlights.json"
    if not path.exists():
        return None
    selection = read_json(path)
    if date.fromisoformat(selection["updatedAt"]) > datetime.now(timezone.utc).date():
        raise ValueError("Future highlights update date")
    if not isinstance(selection.get("batch"), str) or not selection["batch"].strip():
        raise ValueError("Missing highlights batch")
    added = selection.get("addedPaperIds", [])
    if not added or len(added) != len(set(added)) or not set(added) <= set(paper_ids):
        raise ValueError("Invalid highlights batch paper IDs")
    picks = selection.get("papers", [])
    ids = [pick["id"] for pick in picks]
    if not 1 <= len(ids) <= 8 or len(ids) != len(set(ids)) or not set(ids) <= set(added):
        raise ValueError("Highlights must select 1–8 unique papers from the update batch")
    for pick in picks:
        for value in [pick.get("label"), *(pick.get("reason", {}).get(lang) for lang in ("en", "zh"))]:
            if not isinstance(value, str) or not value.strip():
                raise ValueError("Missing bilingual highlights copy")
    return selection


def make_catalog(allow_incomplete=False):
    metadata_doc = read_json(ROOT / "data/paper-metadata.json")
    metadata = metadata_doc["papers"]
    topics = read_json(ROOT / "data/topics.json")
    affiliations_path = ROOT / "data/paper-affiliations.json"
    affiliations = read_json(affiliations_path).get("papers", {}) if affiliations_path.exists() else {}
    by_arxiv = {p["arxiv"]: key for key, p in metadata.items() if p.get("arxiv")}
    by_title = {normalize(p["title"]): key for key, p in metadata.items()}
    by_url = {url: key for key, p in metadata.items() for url in p.get("identityUrls", [])}
    papers, errors = {}, []
    row_count = 0
    for topic in topics:
        filename = topic["id"] + ".md"
        section, subsection, section_order = "General", "", 0
        for line_no, line in enumerate((ROOT / filename).read_text(encoding="utf-8").splitlines(), 1):
            if line.startswith("## "):
                section, section_order = line[3:].strip(), section_order + 1
                subsection = ""
            elif line.startswith("### "):
                subsection = line[4:].strip()
            if not line.startswith("- "):
                continue
            links = [{"label": label, "url": url} for label, url in re.findall(r"\[([^\[\]]+)\]\((https?://[^\s)]+)\)", line)]
            if not links:
                continue
            row_count += 1
            prefix = line[2:].split("[[")[0].strip()
            venue = re.search(r"(?P<venue>[^.!?]*?)['\u2019](?P<year>20\d{2}|\d{2})(?:\.[^.]*|\s+[^.]*)?$", prefix)
            title = prefix[:venue.start()].strip().rstrip(". ") if venue else re.sub(r"\.\s*20\d{2}\.?$", "", prefix).rstrip(". ")
            year = int(venue["year"]) if venue else None
            if year and year < 100:
                year += 2000
            ar = re.search(r"(?:alphaxiv|arxiv)\.org/(?:abs|pdf)/(\d{4}\.\d{4,5})(v\d+)?", line)
            arxiv = ar[1] if ar else None
            primary = next((x["url"] for x in links if x["label"].lower() == "paper"), links[0]["url"])
            key = by_arxiv.get(arxiv) or by_url.get(primary) or by_title.get(normalize(title))
            if not key:
                key = "arxiv-" + arxiv if arxiv else "paper-" + hashlib.sha256(normalize(title).encode()).hexdigest()[:14]
                errors.append(f"{filename}:{line_no}: missing sourced metadata for {key}: {title}")
            meta = metadata.get(key, {})
            year = year or meta.get("year") or (2000 + int(arxiv[:2]) if arxiv else None)
            membership = {"topic": topic["id"], "section": section, "sectionOrder": section_order,
                          "file": filename, "line": line_no, "year": year, "venue": venue["venue"].strip() if venue else ""}
            if subsection:
                membership["subsection"] = subsection
            if key not in papers:
                paper = {k: v for k, v in meta.items() if k not in ("identityUrls", "verifiedAt")}
                paper.update(id=key, title=title, year=year, venue=membership["venue"] or meta.get("venue") or "Research",
                             links=[], topics=[], memberships=[], sourceOrder=row_count)
                paper.setdefault("authors", [])
                paper.setdefault("abstract", "")
                guide_path = ROOT / f"data/guides/{key}.json"
                if guide_path.exists():
                    paper["guide"] = read_json(guide_path)
                else:
                    errors.append(f"Missing bilingual guide: {key}")
                papers[key] = paper
            paper = papers[key]
            if topic["id"] not in paper["topics"]:
                paper["topics"].append(topic["id"])
            paper["memberships"].append(membership)
            for link in links:
                if link not in paper["links"]:
                    paper["links"].append(link)
    today = datetime.now(timezone.utc).date()
    for pid in set(affiliations) - set(papers):
        errors.append(f"Affiliations for unknown paper: {pid}")
    for paper in papers.values():
        pid = paper["id"]
        if pid in affiliations:
            row = affiliations[pid]
            names, source = row.get("names", []), row.get("source", {})
            if not isinstance(names, list) or not names or any(not isinstance(n, str) or not n.strip() for n in names) or len(names) != len(set(n.casefold() for n in names)):
                errors.append(f"Invalid paper affiliations: {pid}")
            if not source.get("name") or not public_url(source.get("url")) or not source.get("method"):
                errors.append(f"Missing affiliation provenance: {pid}")
            try:
                if datetime.fromisoformat(source.get("checkedAt", "").replace("Z", "+00:00")).date() > today:
                    errors.append(f"Future affiliation verification: {pid}")
            except (TypeError, ValueError):
                errors.append(f"Invalid affiliation verification date: {pid}")
            paper["affiliations"] = names
            paper["affiliationSource"] = source
        if not paper.get("year") or not paper.get("abstract") or not paper.get("metadataSource"):
            errors.append(f"Incomplete year/abstract/provenance: {pid}")
        if paper.get("published") and date.fromisoformat(paper["published"][:10]) > today:
            errors.append(f"Future first-publication date: {pid}")
        for link in paper["links"] + [{"url": paper.get("metadataSource")}]:
            if not public_url(link["url"]):
                errors.append(f"Unsafe or missing URL: {pid}")
        for key in ("alphaXivUrl",):
            if paper.get(key) and not public_url(paper[key]):
                errors.append(f"Unsafe URL in {key}: {pid}")
        guide = paper.get("guide", {})
        if guide.get("id") != pid or guide.get("basis") not in ("abstract", "project-description", "paper", "alphaxiv-overview"):
            errors.append(f"Invalid guide identity or basis: {pid}")
        if is_imported(guide):
            source = guide.get("source", {})
            identifier = source.get("arxiv", "")
            if source.get("name") != "alphaXiv" or not re.fullmatch(r"\d{4}\.\d{4,5}(?:v\d+)?", identifier):
                errors.append(f"Invalid alphaXiv source identity: {pid}")
            if paper.get("arxiv") and re.sub(r"v\d+$", "", paper["arxiv"]) != re.sub(r"v\d+$", "", identifier):
                errors.append(f"Mismatched alphaXiv paper: {pid}")
            for lang in ("en", "zh"):
                body = guide.get(lang, {}).get("html", "")
                origin = source.get("languages", {}).get(lang, {})
                url = origin.get("url", "")
                parsed = urlparse(url)
                if not public_url(url) or parsed.hostname not in ("www.alphaxiv.org", "alphaxiv.org") or parsed.path != ("/zh" if lang == "zh" and origin.get("kind") != "translation" else "") + "/abs/" + identifier:
                    errors.append(f"Invalid {lang} alphaXiv source URL: {pid}")
                if not isinstance(body, str) or len(plain_text(body)) < 100 or not summary(guide, lang).strip():
                    errors.append(f"Missing {lang} alphaXiv overview: {pid}")
                elif origin.get("sha256") != content_hash(body):
                    errors.append(f"Changed {lang} alphaXiv overview checksum: {pid}")
                if not origin.get("checkedAt"):
                    errors.append(f"Missing {lang} alphaXiv verification: {pid}")
                else:
                    try:
                        checked = datetime.fromisoformat(origin["checkedAt"].replace("Z", "+00:00"))
                        if checked.date() > today:
                            errors.append(f"Future {lang} alphaXiv verification: {pid}")
                    except (TypeError, ValueError):
                        errors.append(f"Invalid {lang} alphaXiv verification date: {pid}")
        elif is_rich(guide):
            source = guide.get("source", {})
            if not source.get("name") or not public_url(source.get("url", "")) or source.get("name") == "alphaXiv":
                errors.append(f"Invalid independent longform source: {pid}")
            if not re.fullmatch(r"[0-9a-f]{64}", source.get("paperSha256", "")):
                errors.append(f"Missing independent paper checksum: {pid}")
            if not source.get("checkedAt"):
                errors.append(f"Missing independent source verification: {pid}")
            else:
                try:
                    checked = datetime.fromisoformat(source["checkedAt"].replace("Z", "+00:00"))
                    if checked.date() > today:
                        errors.append(f"Future independent source verification: {pid}")
                except (TypeError, ValueError):
                    errors.append(f"Invalid independent source verification date: {pid}")
            for lang in ("en", "zh"):
                body = guide.get(lang, {}).get("html", "")
                if not isinstance(body, str) or len(plain_text(body)) < 100 or not summary(guide, lang).strip():
                    errors.append(f"Missing {lang} independent longform overview: {pid}")
                elif source.get("languages", {}).get(lang, {}).get("sha256") != content_hash(body):
                    errors.append(f"Changed {lang} independent longform checksum: {pid}")
        else:
            if guide.get("format"):
                errors.append(f"Unsupported independent guide format: {pid}")
            for lang in ("en", "zh"):
                for field in ("question", "method", "contribution"):
                    text = guide.get(lang, {}).get(field)
                    if not isinstance(text, str) or not text.strip():
                        errors.append(f"Missing {lang}.{field}: {pid}")
        paper["tags"] = [label for label, pattern in [
            ("Agent", r"\bagents?\b"), ("VLM", r"\bVLMs?\b|vision.language"),
            ("LLM", r"\bLLMs?\b|large language"), ("CLIP", r"\bCLIP\b"),
            ("Open-vocabulary", r"open.vocabulary|open.world"),
            ("Foundation model", r"foundation model"), ("Diffusion", r"diffusion"),
            ("Embedding", r"embedding")]
            if re.search(pattern, paper["title"], re.I)]
    if errors and not allow_incomplete:
        raise ValueError("Catalog validation failed:\n" + "\n".join(errors[:45]))
    return {"schemaVersion": 1, "repository": "https://github.com/earth-insights/Advanced-Earth-Observation",
            "updatedAt": metadata_doc["updatedAt"], "entryCount": row_count, "topics": topics,
            "papers": sorted(papers.values(), key=chrono), "highlights": load_highlights(papers)}, errors


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default="_site/data/catalog.json")
    parser.add_argument("--allow-incomplete", action="store_true", help="Local preview only; never used in deployment")
    args = parser.parse_args()
    catalog, errors = make_catalog(args.allow_incomplete)
    output = ROOT / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(catalog, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    print(json.dumps({"papers": len(catalog["papers"]), "memberships": catalog["entryCount"], "warnings": len(errors)}))
