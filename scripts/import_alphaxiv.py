"""Import existing alphaXiv overviews and their existing Chinese versions.

Network-only maintenance utility: pip install requests beautifulsoup4.
Never requests generation of new overviews, signs in, or bypasses access checks.
Downloads are cached outside the repository; normal builds remain offline.
Generation uses the signed-in website separately; this utility imports the result.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from difflib import SequenceMatcher
import json
from pathlib import Path
import re
import threading
import time
import unicodedata
from urllib.parse import urlparse

from guide_content import content_hash, plain_text, sanitize_html

ROOT = Path(__file__).resolve().parents[1]
LOCK = threading.Lock()
NEXT_REQUEST = 0.0
ACCESS_RESTRICTED = threading.Event()


def extract_overview(source, identifier, language, url, *, version_identity=None):
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(source, "html.parser")
    canonical = soup.select_one('link[rel="canonical"]')
    canonical_path = urlparse(canonical.get("href", "")).path if canonical else ""
    base_identifier = re.sub(r"v\d+$", "", identifier)
    version_check = None
    if version_identity is not None:
        clean = lambda value: re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode().lower())
        title = soup.select_one('meta[name="citation_title"]')
        identity_title = title.get("content", "") if title else ""
        authors = [item.get("content", "") for item in soup.select('meta[name="citation_author"]')]
        identity_source = "citation-meta"
        # Localized pages omit citation meta tags but expose the same original
        # title and ordered authors in their public ScholarlyArticle JSON-LD.
        if not title and not authors:
            articles = []
            for item in soup.select('script[type="application/ld+json"]'):
                try:
                    value = json.loads(item.get_text())
                except (ValueError, TypeError):
                    continue
                if isinstance(value, dict) and value.get("@type") == "ScholarlyArticle":
                    articles.append(value)
            if len(articles) == 1:
                article = articles[0]
                identity_title = article.get("headline", "")
                author_rows = article.get("author", [])
                authors = [item.get("name", "") for item in author_rows if isinstance(item, dict)] if isinstance(author_rows, list) else []
                identity_source = "scholarly-article-jsonld"
        if (not re.fullmatch(r"\d{4}\.\d{4,5}v\d+", identifier)
                or version_identity.get("identifier") != identifier
                or not identity_title or clean(identity_title) != clean(version_identity.get("title", ""))
                or not authors or [clean(name) for name in authors] != [clean(name) for name in version_identity.get("authors", [])]):
            raise ValueError("Pinned version title or ordered author identity mismatch")
        version_check = {"identifier": identifier, "canonicalUrl": canonical.get("href", "") if canonical else "", "title": identity_title, "authors": authors, "identitySource": identity_source}
    canonical_matches = canonical_path.endswith("/abs/" + identifier)
    # A version-specific page may advertise its unversioned SEO canonical.
    # Accept that only with independently verified exact title/author binding.
    if not canonical_matches and not (version_check and canonical_path.endswith("/abs/" + base_identifier)):
        raise ValueError("Paper identity mismatch in canonical URL")
    citation_id = soup.select_one('meta[name="citation_arxiv_id"]')
    if citation_id and citation_id.get("content", "").removesuffix("v1") != identifier:
        if re.sub(r"v\d+$", "", citation_id.get("content", "")) != re.sub(r"v\d+$", "", identifier):
            raise ValueError("Paper identity mismatch in citation metadata")
    section = soup.select_one("#overview")
    body = section.select_one(".markdown-content.blog-post") if section else None
    if not body:
        absent = bool(section and any(text in section.get_text(" ", strip=True) for text in ("No overview yet", "暂无概述", "尚无概述", "还没有概述")))
        return {"status": "missing" if absent else "unavailable", "confirmedAbsent": absent, "url": url, "reason": "No overview yet" if absent else "Overview state could not be confirmed from the public page"}
    source_html_sha256 = content_hash(body.decode_contents())
    decoded_tokens = 0
    # Match the source site's ordinary rendered text. Cloudflare also wraps
    # scientific labels such as Acc@0.50 in its email-obfuscation markup.
    # Decode before sanitizing, which intentionally discards data-* attributes.
    for token in body.select('[data-cfemail]'):
        encoded = token.get('data-cfemail', '')
        if not re.fullmatch(r'(?:[0-9a-fA-F]{2}){2,}', encoded):
            raise ValueError('Invalid encoded source text')
        raw = bytes.fromhex(encoded)
        try:
            decoded = bytes(value ^ raw[0] for value in raw[1:]).decode('utf-8')
        except UnicodeDecodeError as error:
            raise ValueError('Invalid encoded source text') from error
        token.replace_with(decoded)
        decoded_tokens += 1
    for el in body.select("script,style,svg,.katex-html,[data-heading-control]"):
        el.decompose()
    for button in body.find_all("button"):
        if button.find("sup"):
            button.unwrap()
        else:
            button.decompose()
    html = sanitize_html(body.decode_contents(), url)
    text = plain_text(html)
    signature = lambda value: re.sub(r"\s+", "", value)
    if signature(body.get_text()) != signature(text):
        raise ValueError("Overview text changed during safe HTML conversion")
    if len(text) < 200:
        raise ValueError("Overview body is unexpectedly short")
    if language == "zh" and sum("\u4e00" <= c <= "\u9fff" for c in text) < 40:
        return {"status": "missing-translation", "url": url, "reason": "Chinese route has no Chinese overview"}
    paragraphs = (plain_text(sanitize_html(str(paragraph), url)) for paragraph in body.find_all("p"))
    excerpt = next((value for value in paragraphs if len(value) > 30), text[:600])
    normalizations = {"cloudflareTextTokensDecoded": decoded_tokens}
    if version_check:
        normalizations["versionIdentity"] = version_check
    return {"status": "available", "url": url, "html": html, "summary": excerpt, "sha256": content_hash(html), "textSha256": content_hash(text), "sourceTextSha256": content_hash(signature(body.get_text())), "sourceHtmlSha256": source_html_sha256, "sourceNormalizations": normalizations, "characters": len(text), "headings": len(body.find_all(["h2", "h3", "h4"])), "title": soup.title.get_text(strip=True) if soup.title else ""}


def fetch(identifier, language, args):
    import requests
    global NEXT_REQUEST
    version_identity = getattr(args, "version_identities", {}).get(identifier)
    cache = args.cache / (identifier.replace("/", "-") + "." + language + ".json")
    if cache.exists() and not args.recheck:
        data = json.loads(cache.read_text(encoding="utf-8"))
        identity_matches = not version_identity or data.get("sourceNormalizations", {}).get("versionIdentity", {}).get("identifier") == identifier and data.get("sourceNormalizations", {}).get("versionIdentity", {}).get("title") == version_identity.get("title") and data.get("sourceNormalizations", {}).get("versionIdentity", {}).get("authors") == version_identity.get("authors")
        if identity_matches and (data.get("status") in ("available", "missing-translation") or data.get("status") == "missing" and data.get("confirmedAbsent")):
            return data
    url = "https://www.alphaxiv.org/" + ("zh/" if language == "zh" else "") + "abs/" + identifier
    if ACCESS_RESTRICTED.is_set():
        return {"status": "unavailable", "url": url, "reason": "Requests stopped after an access or rate restriction"}
    session = requests.Session()
    if args.proxy:
        session.proxies.update({"http": args.proxy, "https": args.proxy})
    with LOCK:
        delay = max(0, NEXT_REQUEST - time.monotonic())
        NEXT_REQUEST = max(NEXT_REQUEST, time.monotonic()) + args.interval
    if delay:
        time.sleep(delay)
    try:
        if ACCESS_RESTRICTED.is_set():
            return {"status": "unavailable", "url": url, "reason": "Requests stopped after an access or rate restriction"}
        response = session.get(url, timeout=45)
        if response.status_code in (401, 403, 429):
            ACCESS_RESTRICTED.set()
            data = {"status": "unavailable", "url": url, "httpStatus": response.status_code, "reason": "Access or rate restriction; not bypassed"}
        elif response.status_code == 404:
            data = {"status": "not-found", "url": url, "httpStatus": 404}
        else:
            response.raise_for_status()
            data = extract_overview(response.text, identifier, language, url, version_identity=version_identity)
            data["httpStatus"] = response.status_code
    except (requests.RequestException, ValueError) as error:
        data = {"status": "unavailable", "url": url, "reason": str(error)[:240]}
    data.update(checkedAt=datetime.now(timezone.utc).isoformat(timespec="seconds"), identifier=identifier, language=language)
    cache.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return data


def run(args):
    args.cache.mkdir(parents=True, exist_ok=True)
    metadata = json.loads((ROOT / "data/paper-metadata.json").read_text(encoding="utf-8"))["papers"]
    matches_path = ROOT / "data/alphaxiv-matches.json"
    matches = json.loads(matches_path.read_text(encoding="utf-8")) if matches_path.exists() else {}
    jobs = [(pid, paper.get("overviewArxiv") or paper.get("arxiv") or matches.get(pid, {}).get("arxiv")) for pid, paper in metadata.items()]
    args.version_identities = {}
    for pid, identifier in jobs:
        if not identifier or not metadata[pid].get("overviewArxiv"):
            continue
        if (not re.fullmatch(r"\d{4}\.\d{4,5}v\d+", identifier)
                or re.sub(r"v\d+$", "", identifier) != metadata[pid].get("arxiv")):
            raise ValueError("Invalid pinned overview identifier: " + pid)
        args.version_identities[identifier] = {"identifier": identifier, "title": metadata[pid]["title"], "authors": metadata[pid]["authors"]}
    if args.ids:
        requested = set(args.ids.split(","))
        if not requested <= metadata.keys():
            raise ValueError("Unknown paper IDs: " + ", ".join(sorted(requested - metadata.keys())))
        jobs = [(pid, arxiv) for pid, arxiv in jobs if pid in requested]
    if args.pending_only:
        jobs = [(pid, arxiv) for pid, arxiv in jobs
                if json.loads((ROOT / "data/guides" / (pid + ".json")).read_text(encoding="utf-8")).get("basis") != "alphaxiv-overview"]
    jobs = [(pid, arxiv) for pid, arxiv in jobs if arxiv][:args.limit]
    results = {}

    def retrieve(item):
        pid, identifier = item
        en = fetch(identifier, "en", args)
        if en["status"] == "available":
            title = en.get("title", "").removesuffix(" | alphaXiv")
            clean = lambda text: re.sub(r"[^a-z0-9]", "", text.lower())
            candidates = [metadata[pid]["title"], *metadata[pid].get("aliases", [])]
            if max(SequenceMatcher(None, clean(title), clean(candidate)).ratio() for candidate in candidates) < 0.55:
                en = {**en, "status": "identity-review", "reason": "Paper title requires manual verification"}
        zh = fetch(identifier, "zh", args) if en["status"] == "available" else {"status": "not-checked", "reason": "English overview unavailable"}
        return pid, {"arxiv": identifier, "en": en, "zh": zh}

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = [pool.submit(retrieve, item) for item in jobs]
        for future in as_completed(futures):
            pid, result = future.result()
            results[pid] = result
            print(json.dumps({"checked": len(results), "total": len(jobs), "id": pid, "en": result["en"]["status"], "zh": result["zh"]["status"]}), flush=True)
            progress = args.cache.parent / "progress.json"
            temporary = progress.with_suffix(".tmp")
            temporary.write_text(json.dumps({k: {"arxiv": v["arxiv"], **{lang: {key: value for key, value in v[lang].items() if key not in ("html", "summary")} for lang in ("en", "zh")}} for k, v in results.items()}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            temporary.replace(progress)
    report = {"checkedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"), "papers": {k: {"arxiv": v["arxiv"], **{lang: {key: value for key, value in v[lang].items() if key not in ("html", "summary")} for lang in ("en", "zh")}} for k, v in sorted(results.items())}}
    (args.cache.parent / "audit.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    if args.apply:
        install(report, args.cache, metadata, matches)
        if args.clean_cache:
            print(json.dumps({"cacheCleanup": clean_cache(report, args.cache)}), flush=True)
    print(json.dumps({"complete": True, "checked": len(results), "bilingual": sum(v["en"]["status"] == v["zh"]["status"] == "available" for v in results.values()), "cache": str(args.cache)}), flush=True)


def install(report, cache, metadata, matches):
    audit_path = ROOT / "data/alphaxiv-status.json"
    previous = json.loads(audit_path.read_text(encoding="utf-8")) if audit_path.exists() else {"papers": {}}
    expected = {pid for pid, paper in metadata.items() if paper.get("arxiv") or matches.get(pid, {}).get("arxiv")}
    if not set(report["papers"]) <= metadata.keys():
        raise ValueError("Overview report contains unknown paper IDs")
    if set(report["papers"]) != expected and set(previous["papers"]) != set(metadata):
        raise ValueError("An incremental import requires an existing full-library audit")
    count = 0
    for pid, row in report["papers"].items():
        if row["en"]["status"] != "available" or row["zh"]["status"] != "available":
            continue
        source = {"name": "alphaXiv", "arxiv": row["arxiv"], "languages": {}}
        guide = {"id": pid, "basis": "alphaxiv-overview", "source": source}
        for language in ("en", "zh"):
            data = json.loads((cache / (row["arxiv"] + "." + language + ".json")).read_text(encoding="utf-8"))
            if data.get("identifier") != row["arxiv"] or data.get("language") != language or data.get("status") != "available":
                raise ValueError("Overview cache identity mismatch: " + pid + "/" + language)
            if data.get("sha256") != content_hash(data["html"]) or row[language].get("sha256") != data["sha256"]:
                raise ValueError("Overview cache checksum mismatch: " + pid + "/" + language)
            # mspace is an empty MathML element, not an HTML void element.
            body = re.sub(r'(<mspace\b[^>]*>)(?!</mspace>)', r'\1</mspace>', data["html"])
            body = sanitize_html(body, data["url"])
            terms = {}
            if language == "zh":
                en = guide["en"]["html"]
                if re.search(r"\bagents?\b", en, re.I):
                    terms["智能体"] = "Agent"
                if re.search(r"\btransformers?\b", en, re.I):
                    terms.update({"变换器": "Transformer", "变压器": "Transformer"})
                for original, replacement in terms.items():
                    body = body.replace(original, replacement)
            guide[language] = {"summary": data["summary"], "html": body}
            if not guide[language]["summary"].strip():
                from bs4 import BeautifulSoup
                paragraphs = (plain_text(str(p)) for p in BeautifulSoup(body, "html.parser").find_all("p"))
                guide[language]["summary"] = next((value for value in paragraphs if len(value) > 30), plain_text(body)[:600])
            for original, replacement in terms.items():
                guide[language]["summary"] = guide[language]["summary"].replace(original, replacement)
            source["languages"][language] = {"url": data["url"], "checkedAt": data["checkedAt"], "sha256": content_hash(body), "originalSha256": data["sha256"], "kind": "alphaxiv", "terminology": terms}
            for key in ("sourceHtmlSha256", "sourceNormalizations"):
                if key in data:
                    source["languages"][language][key] = data[key]
        path = ROOT / "data/guides" / (pid + ".json")
        path.write_text(json.dumps(guide, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        count += 1
    statuses = {}
    for pid, paper in metadata.items():
        if pid in report["papers"]:
            latest = report["papers"][pid]
            old = previous["papers"].get(pid, {})
            guide_path = ROOT / "data/guides" / (pid + ".json")
            installed = guide_path.exists() and json.loads(guide_path.read_text(encoding="utf-8")).get("basis") == "alphaxiv-overview"
            complete = latest["en"]["status"] == latest["zh"]["status"] == "available"
            if installed and not complete:
                if old.get("en", {}).get("status") != "available" or old.get("zh", {}).get("status") != "available":
                    raise ValueError("Cannot preserve installed overview without its provenance: " + pid)
                statuses[pid] = {**old, "lastCheck": latest}
            else:
                statuses[pid] = latest
        elif pid in previous["papers"]:
            statuses[pid] = previous["papers"][pid]
        else:
            statuses[pid] = {"status": "unmatched", "checkedAt": matches.get(pid, {}).get("checkedAt"), "reason": "No verified alphaXiv identifier; original sourced guide retained"}
    total = sum(row.get("en", {}).get("status") == row.get("zh", {}).get("status") == "available" for row in statuses.values())
    audit = {"checkedAt": report["checkedAt"], "imported": total, "papers": statuses}
    audit_path.write_text(json.dumps(audit, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"importedThisRun": count, "imported": total, "existingGuidesRetained": len(metadata) - total}), flush=True)


def clean_cache(report, cache):
    """Remove only this import's identified temporary response files after apply."""
    cache = cache.resolve()
    if cache.is_relative_to(ROOT.resolve()):
        raise ValueError("Temporary overview cache must be outside the repository")
    removed, size = 0, 0
    for row in report["papers"].values():
        identifier = row["arxiv"]
        if not re.fullmatch(r"\d{4}\.\d{4,5}(?:v\d+)?", identifier):
            raise ValueError("Invalid cache identifier")
        for language in ("en", "zh"):
            path = cache / (identifier + "." + language + ".json")
            if not path.is_file() or path.is_symlink() or not path.resolve().is_relative_to(cache):
                continue
            data = json.loads(path.read_text(encoding="utf-8"))
            if data.get("identifier") != identifier or data.get("language") != language:
                continue
            size += path.stat().st_size
            path.unlink()
            removed += 1
    return {"files": removed, "bytes": size}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=ROOT.parent / "alphaxiv-import/cache")
    parser.add_argument("--proxy", default="")
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--interval", type=float, default=0.5)
    parser.add_argument("--limit", type=int, default=10000)
    parser.add_argument("--ids", default="")
    parser.add_argument("--pending-only", action="store_true", help="Check only papers that have not yet imported an alphaXiv overview")
    parser.add_argument("--recheck", action="store_true")
    parser.add_argument("--apply", action="store_true", help="Merge verified bilingual overviews into the full-library audit; retain incomplete guides")
    parser.add_argument("--clean-cache", action="store_true", help="After successful apply, remove identified temporary response files outside the repository")
    run(parser.parse_args())
