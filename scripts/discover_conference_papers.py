"""Build a resumable title-screening ledger from official conference indexes.

Network maintenance utility; requires requests and beautifulsoup4. Does not
download PDFs, generate reading guides, or equate a keyword hit with inclusion.
Raw HTTP bodies remain in memory only. Builds remain offline.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from difflib import SequenceMatcher
import hashlib
import json
from pathlib import Path
import re
import time
import unicodedata
from urllib.parse import urljoin

ROOT = Path(__file__).resolve().parents[1]
AUDIT = ROOT / "research/2026-12-conference-audit"
KEYWORDS = {
    "earth-observation": r"remote[ -]sens|earth[ -]observation|satellite|overhead|aerial|hyperspectral|multispectral|synthetic aperture radar|land[ -]cover|land[ -]use",
    "geographic-reasoning": r"geo[ -]?(?:spatial|graphic|graphy|locali[sz]|referenc|reason)|geoloc|cartograph|\bGIS\b|street[ -]view|cross[ -]view|global[ -]locali[sz]|visual[ -]place",
    "earth-systems": r"\bclimate\b|\bweather\b|\bgeoscien|\bmeteorolog|\batmospher|\bprecipitation\b|\bprecipitation\b|\bhydrolog|\bocean|\bearth system|\bflood|\bwildfire",
    "maps-and-cities": r"\burban\b|\bmaps?\b|\bmapping\b|\btopograph|\bterrain\b|\broad network|\bspatio[ -]?temporal",
}


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def read(path, default):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def normalize(text):
    return re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower())


def initial_coverage():
    rows = []
    for venue in ["CVPR", "ICCV", "ECCV", "NeurIPS", "ICML", "ICLR", "AAAI", "IJCAI", "ACL", "EMNLP", "NAACL"]:
        for year in range(2022, 2027):
            row = {"id": f"{venue.lower()}-{year}", "venue": venue, "year": year,
                   "status": "not-checked", "coverageLevel": "none",
                   "note": "Verify that this edition exists and its proceedings are available; this row is a coverage target, not a claim of an annual event."}
            if venue == "CVPR" or venue == "ICCV" and year in (2023, 2025):
                row.update(parser="cvf", url=f"https://openaccess.thecvf.com/{venue}{year}?day=all")
            elif venue == "ECCV" and year == 2026:
                row.update(parser="accepted-ecva", url="https://eccv.ecva.net/Conferences/2026/AcceptedPapers")
            elif venue == "ECCV" and year in (2022, 2024):
                row.update(parser="ecva", url="https://www.ecva.net/papers.php")
            elif venue == "ICLR":
                row.update(parser="iclr", url=f"https://iclr.cc/Downloads/{year}")
            elif venue == "IJCAI":
                row.update(parser="ijcai", url=f"https://ijcai.org/proceedings/{year}/")
            elif venue == "ICML" and year == 2026:
                row.update(parser="downloads", url="https://icml.cc/Downloads/2026")
            elif venue == "ICML" and year in (2022, 2023, 2024, 2025):
                volume = {2022: 162, 2023: 202, 2024: 235, 2025: 267}[year]
                row.update(parser="pmlr", url=f"https://proceedings.mlr.press/v{volume}/")
            elif venue in ("ACL", "EMNLP", "NAACL"):
                row.update(parser="acl", url=f"https://aclanthology.org/events/{venue.lower()}-{year}/")
            elif venue == "NeurIPS" and year == 2026:
                row.update(parser="downloads", url="https://neurips.cc/Downloads/2026")
            elif venue == "NeurIPS":
                row.update(parser="neurips", url=f"https://proceedings.neurips.cc/paper_files/paper/{year}")
            rows.append(row)
    # Datasets and Benchmarks is a separate proceedings track. Keep its
    # coverage separate from the main conference and creative/workshop tracks.
    for year in range(2022, 2026):
        rows.append({"id": f"neurips-datasets-{year}", "venue": "NeurIPS", "year": year,
                     "track": "Datasets and Benchmarks", "status": "not-checked", "coverageLevel": "none",
                     "parser": "neurips-datasets", "url": f"https://proceedings.neurips.cc/paper_files/paper/{year}",
                     "note": "Separate Datasets and Benchmarks title-index coverage; inclusion requires individual review."})
    return {"schemaVersion": 1, "createdAt": now(), "keywords": KEYWORDS, "cells": rows}


def parse_index(source, url, parser, venue, year):
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(source, "html.parser")
    title = soup.title.get_text(" ", strip=True) if soup.title else ""
    if str(year) not in soup.get_text(" ", strip=True):
        raise ValueError("Expected proceedings year is missing")
    records = []
    if parser == "cvf":
        if venue.lower() not in title.lower() or str(year) not in title:
            raise ValueError("CVF proceedings identity mismatch")
        for a in soup.select("dt.ptitle a[href]"):
            records.append({"title": a.get_text(" ", strip=True), "url": urljoin(url, a["href"])})
    elif parser == "pmlr":
        if "International Conference on Machine Learning" not in title:
            raise ValueError("PMLR conference identity mismatch")
        for paper in soup.select("div.paper"):
            t, a = paper.select_one("p.title"), paper.select_one('p.links a[href$=".html"]')
            if t and a:
                records.append({"title": t.get_text(" ", strip=True), "url": urljoin(url, a["href"])})
    elif parser == "acl":
        if "ACL Anthology" not in title:
            raise ValueError("ACL Anthology index identity mismatch")
        pattern = re.compile(r"/" + str(year) + r"\.(?:" + venue.lower() + r"|findings)-[a-z]+\.([1-9]\d*)/$")
        for a in soup.select("strong a.align-middle[href]"):
            if pattern.fullmatch(a["href"]):
                track = "Findings" if ".findings-" in a["href"] else "Main conference" if re.search(r"-(long|short|main)\.", a["href"]) else "Other conference track"
                records.append({"title": re.sub(r"\s+", " ", a.get_text()).strip(), "url": urljoin(url, a["href"]), "track": track})
    elif parser in ("neurips", "neurips-datasets"):
        suffix = r"-Abstract-Datasets_and_Benchmarks(?:_Track)?\.html$" if parser == "neurips-datasets" else r"-Abstract(?:-Conference)?\.html$"
        track = "Datasets and Benchmarks" if parser == "neurips-datasets" else "Main conference"
        for a in soup.select('a[href*="/hash/"]'):
            if re.search(suffix, a["href"]):
                records.append({"title": a.get_text(" ", strip=True), "url": urljoin(url, a["href"]), "track": track})
    elif parser == "iclr":
        heading = soup.get_text(" ", strip=True)
        if "Downloads " + str(year) not in heading:
            raise ValueError("ICLR download edition mismatch")
        for a in soup.select('a.Poster[href],a.Oral[href],a.Spotlight[href]'):
            if re.fullmatch(r"/virtual/" + str(year) + r"/(?:poster|oral|spotlight)/\d+", a["href"]):
                records.append({"title": a.get_text(" ", strip=True), "url": urljoin(url, a["href"]), "track": "Main conference"})
    elif parser == "accepted-ecva":
        from urllib.parse import urlparse
        if urlparse(url).hostname != "eccv.ecva.net" or f"ECCV {year} Accepted Papers:" not in soup.get_text(" ", strip=True):
            raise ValueError("ECCV accepted-list identity mismatch")
        for a in soup.select('a[href]'):
            if re.fullmatch(r"/virtual/" + str(year) + r"/(?:poster|oral|spotlight)/\d+", a["href"]):
                records.append({"title": a.get_text(" ", strip=True), "url": urljoin(url, a["href"]), "track": "Main conference accepted list"})
    elif parser == "downloads":
        from urllib.parse import urlparse
        host = {"ICML": "icml.cc", "NeurIPS": "neurips.cc"}.get(venue)
        if not host or urlparse(url).hostname != host or "Downloads " + str(year) not in soup.get_text(" ", strip=True):
            raise ValueError("Conference download edition or host mismatch")
        for a in soup.select('a.Poster[href],a.Oral[href],a.Spotlight[href]'):
            if re.fullmatch(r"/virtual/" + str(year) + r"/(?:poster|oral|spotlight)/\d+", a["href"]):
                records.append({"title": a.get_text(" ", strip=True), "url": urljoin(url, a["href"]),
                                "track": "Official conference downloads; individual track requires review"})
    elif parser == "ijcai":
        if "International Joint Conference on Artificial Intelligence" not in title:
            raise ValueError("IJCAI proceedings identity mismatch")
        for a in soup.select('a.title[href]'):
            if re.fullmatch(r"/proceedings/" + str(year) + r"/\d+/?", a["href"]):
                records.append({"title": a.get_text(" ", strip=True), "url": urljoin(url, a["href"]),
                                "track": "Proceedings; individual track requires review"})
    elif parser == "ecva":
        if "European Computer Vision Association" not in title:
            raise ValueError("ECVA proceedings identity mismatch")
        for a in soup.select('a[href]'):
            if re.search(r"(?:^|/)papers/eccv_" + str(year) + r"/papers_ECCV/html/[^/]+\.php$", a["href"]):
                records.append({"title": a.get_text(" ", strip=True), "url": urljoin(url, a["href"]), "track": "Main conference"})
    else:
        raise ValueError("Unsupported index parser")
    records = list({p["url"]: p for p in records}.values())
    if not records:
        raise ValueError("No paper records found; index layout or edition needs review")
    return title, records


def main():
    import requests
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--sources", help="Comma-separated coverage cell identifiers")
    ap.add_argument("--limit", type=int, default=4)
    ap.add_argument("--recheck", action="store_true")
    ap.add_argument("--proxy")
    ap.add_argument("--interval", type=float, default=2)
    args = ap.parse_args()
    coverage = read(AUDIT / "coverage.json", initial_coverage())
    # Upgrade an existing ledger without discarding checked cells.
    defaults = {c["id"]: c for c in initial_coverage()["cells"]}
    existing_cells = {c["id"] for c in coverage["cells"]}
    coverage["cells"].extend(c for identifier, c in defaults.items() if identifier not in existing_cells)
    for cell in coverage["cells"]:
        if defaults[cell["id"]].get("url") and (not cell.get("url") or cell["status"] == "not-checked"):
            cell.update({key:defaults[cell["id"]][key] for key in ("url", "parser")})
    ledger = read(AUDIT / "candidates.json", {"schemaVersion": 1, "papers": {}})
    metadata = read(ROOT / "data/paper-metadata.json", {})["papers"]
    known = {normalize(t): pid for pid, m in metadata.items() for t in [m["title"], *m.get("aliases", [])]}
    selected = set(args.sources.split(",")) if args.sources else None
    cells = [c for c in coverage["cells"] if c.get("url") and (selected is None or c["id"] in selected)
             and (args.recheck or c["status"] == "not-checked")][:args.limit]
    session = requests.Session()
    if args.proxy:
        session.proxies.update({"http": args.proxy, "https": args.proxy})
    for cell in cells:
        checked = now()
        try:
            response = session.get(cell["url"], timeout=45)
            response.raise_for_status()
            if cell["parser"] in ("neurips", "neurips-datasets"):
                from bs4 import BeautifulSoup
                navigation = BeautifulSoup(response.text, "html.parser")
                main_link = next((a for a in navigation.select('a[href]') if "Main Conference" in a.get_text(" ", strip=True) and "/hash/" not in a["href"]), None)
                if main_link:
                    time.sleep(args.interval)
                    response = session.get(urljoin(response.url, main_link["href"]), timeout=45)
                    response.raise_for_status()
            title, papers = parse_index(response.text, response.url, cell["parser"], cell["venue"], cell["year"])
            candidate_ids = []
            for paper in papers:
                groups = [key for key, pattern in KEYWORDS.items() if re.search(pattern, paper["title"], re.I)]
                if not groups:
                    continue
                normalized = normalize(paper["title"])
                key = "candidate-" + hashlib.sha256(normalized.encode()).hexdigest()[:16]
                exact = known.get(normalized)
                entry = ledger["papers"].setdefault(key, {
                    **paper, "venue": cell["venue"], "year": cell["year"],
                    "status": "already-in-library" if exact else "needs-abstract-review",
                    "existingPaperId": exact, "discoveredAt": checked, "discoveries": [],
                    "keywordGroups": groups,
                })
                if entry.get("venue") == "unverified":
                    entry.update(url=paper["url"], venue=cell["venue"], year=cell["year"])
                if paper.get("track"):
                    entry["track"] = paper["track"]
                # Inline fixed-case spans in ACL titles must not split names.
                entry["title"] = paper["title"]
                discovery = {"source": "official-proceedings", "index": response.url, "cell": cell["id"],
                             "paper": paper["url"], "checkedAt": checked, "basis": "title-screen"}
                if not any(d.get("paper") == paper["url"] and d.get("index") == response.url for d in entry["discoveries"]):
                    entry["discoveries"].append(discovery)
                if not exact and "possibleExistingMatches" not in entry:
                    near = [(pid, SequenceMatcher(None, normalized, t).ratio()) for t, pid in known.items()]
                    entry["possibleExistingMatches"] = [{"id": pid, "similarity": round(score, 3)}
                                                        for pid, score in sorted(near, key=lambda x: -x[1])[:3] if score >= .74]
                candidate_ids.append(key)
            cell.update(status="title-index-scanned", coverageLevel="titles-only", checkedAt=checked,
                        indexTitle=title, resolvedUrl=response.url, indexedPaperCount=len(papers),
                        candidateCount=len(candidate_ids), candidateIds=candidate_ids,
                        responseSha256=hashlib.sha256(response.content).hexdigest(),
                        note="All parsed titles screened against recorded broad terms. Abstracts, semantic query recall and citation expansion are separate pending tasks; this is not full conference coverage.")
            cell.pop("error", None)
            print(json.dumps({"source":cell["id"], "titles":len(papers), "candidates":len(candidate_ids)}, ensure_ascii=False), flush=True)
        except Exception as error:
            cell.update(status="source-review-needed", checkedAt=checked, error=str(error)[:300])
            print(json.dumps({"source":cell["id"], "error":str(error)[:300]}, ensure_ascii=False), flush=True)
        coverage["updatedAt"] = ledger["updatedAt"] = now()
        write(AUDIT / "coverage.json", coverage)
        write(AUDIT / "candidates.json", ledger)
        time.sleep(args.interval)
    print(json.dumps({"uniqueCandidates":len(ledger["papers"]), "existing":sum(p["status"] == "already-in-library" for p in ledger["papers"].values()),
                      "needsReview":sum(p["status"] == "needs-abstract-review" for p in ledger["papers"].values())}), flush=True)


if __name__ == "__main__":
    main()
