"""Resumable abstract-aware arXiv metadata discovery; never downloads PDFs.

Results remain unreviewed candidates. arXiv comments are not acceptance evidence.
Requires requests for maintenance only; parsing and website builds use stdlib.
"""
import argparse
import hashlib
import re
import time
from xml.etree import ElementTree as ET

from discover_conference_papers import AUDIT, ROOT, normalize, now, read, write

NS = {"a":"http://www.w3.org/2005/Atom", "x":"http://arxiv.org/schemas/atom", "o":"http://a9.com/-/spec/opensearch/1.1/"}
QUERIES = {
    "remote-sensing-frontier": '(ti:"remote sensing" OR abs:"remote sensing" OR ti:"Earth observation" OR abs:"Earth observation" OR ti:satellite) AND (all:"foundation model" OR all:"large language model" OR all:"vision language" OR all:agent OR all:"open vocabulary" OR all:diffusion OR all:embedding)',
    "geographic-reasoning": '(ti:geospatial OR ti:geographic OR ti:geolocation OR abs:"geospatial reasoning") AND (all:"large language" OR all:multimodal OR all:foundation OR all:generative OR all:representation OR all:agent)',
    "earth-systems": '(ti:weather OR ti:climate OR ti:"Earth system" OR ti:geoscience) AND (all:"foundation model" OR all:transformer OR all:diffusion OR all:"in-context" OR all:"neural operator")',
}


def parse_feed(source):
    root = ET.fromstring(source)
    result = []
    for e in root.findall("a:entry", NS):
        uri = e.findtext("a:id", "", NS)
        identifier = re.fullmatch(r"https?://arxiv\.org/abs/(\d{4}\.\d{4,5})(?:v\d+)?", uri)
        if not identifier:
            raise ValueError("arXiv entry has no valid paper identity; may be an API error")
        title = " ".join(e.findtext("a:title", "", NS).split())
        abstract = " ".join(e.findtext("a:summary", "", NS).split())
        published = e.findtext("a:published", "", NS)
        if not title or not abstract or not re.match(r"\d{4}-\d{2}-\d{2}T", published):
            raise ValueError("Incomplete arXiv bibliographic entry")
        result.append({"arxiv":identifier[1], "title":title, "abstract":abstract, "published":published,
                       "authors":[a.findtext("a:name", "", NS) for a in e.findall("a:author", NS)],
                       "doi":e.findtext("x:doi", None, NS)})
    return int(root.findtext("o:totalResults", "0", NS)), result


def main():
    import requests
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--queries", default=",".join(QUERIES))
    p.add_argument("--start", type=int, default=0)
    p.add_argument("--max-results", type=int, default=100)
    p.add_argument("--cutoff", default="2026-12-06")
    p.add_argument("--proxy")
    args = p.parse_args()
    selected = args.queries.split(",")
    if not set(selected) <= QUERIES.keys() or args.start < 0 or not 1 <= args.max_results <= 200:
        p.error("Unknown query, negative start, or max-results outside 1–200")
    ledger = read(AUDIT/"candidates.json", {"schemaVersion":1, "papers":{}})
    log = read(AUDIT/"arxiv-search.json", {"schemaVersion":1, "queries":QUERIES, "pages":[]})
    metadata = read(ROOT/"data/paper-metadata.json", {})["papers"]
    known_titles = {normalize(t):pid for pid,m in metadata.items() for t in [m["title"], *m.get("aliases", [])]}
    known_arxiv = {m["arxiv"]:pid for pid,m in metadata.items() if m.get("arxiv")}
    known_doi = {m["doi"].lower().removeprefix("https://doi.org/"):pid for pid,m in metadata.items() if m.get("doi")}
    by_arxiv = {v["arxiv"]:k for k,v in ledger["papers"].items() if v.get("arxiv")}
    s = requests.Session()
    if args.proxy:s.proxies.update({"http":args.proxy, "https":args.proxy})
    for name in selected:
        query = '('+QUERIES[name]+') AND submittedDate:[202201010000 TO '+args.cutoff.replace('-','')+'2359]'
        record = {"queryId":name,"query":query,"start":args.start,"requested":args.max_results,"checkedAt":now(),"coverageLevel":"One metadata result page; candidate screening remains pending"}
        restricted = False
        try:
            time.sleep(3.2)
            r = s.get("https://export.arxiv.org/api/query", params={"search_query":query,"start":args.start,"max_results":args.max_results,"sortBy":"submittedDate","sortOrder":"descending"}, timeout=45)
            record.update(url=r.url, httpStatus=r.status_code)
            restricted = r.status_code in (401,403,429)
            r.raise_for_status()
            total, papers = parse_feed(r.text)
            ids = []
            for paper in papers:
                if not "2022-01-01" <= paper["published"][:10] <= args.cutoff:continue
                title = normalize(paper["title"])
                key = by_arxiv.get(paper["arxiv"]) or "candidate-"+hashlib.sha256(title.encode()).hexdigest()[:16]
                existing = known_arxiv.get(paper["arxiv"]) or known_doi.get((paper.get("doi") or "").lower().removeprefix("https://doi.org/")) or known_titles.get(title)
                row = ledger["papers"].setdefault(key, {"title":paper["title"],"url":"https://arxiv.org/abs/"+paper["arxiv"],"year":int(paper["published"][:4]),"venue":"unverified","status":"already-in-library" if existing else "needs-abstract-review","existingPaperId":existing,"discoveredAt":record["checkedAt"],"discoveries":[],"keywordGroups":[]})
                row["arxiv"] = paper["arxiv"]
                row["arxivMetadata"] = {k:v for k,v in paper.items() if k != "abstract"}
                row["abstractEvidence"] = {"source":"arXiv metadata (CC0)","snippet":paper["abstract"][:600],"sha256":hashlib.sha256(paper["abstract"].encode()).hexdigest(),"checkedAt":record["checkedAt"]}
                discovery = {"source":"arXiv API","queryId":name,"start":args.start,"url":record["url"],"checkedAt":record["checkedAt"],"basis":"title/abstract-aware query; relevance not yet reviewed"}
                if not any(d.get("source")=="arXiv API" and d.get("queryId")==name and d.get("start")==args.start for d in row["discoveries"]):row["discoveries"].append(discovery)
                by_arxiv[paper["arxiv"]] = key
                ids.append(key)
            record.update(status="metadata-page-scanned", totalResults=total,returned=len(papers),candidateIds=ids,nextStart=args.start+len(papers) if papers and args.start+len(papers)<total else None)
        except Exception as error:
            record.update(status="source-review-needed",error=str(error)[:300])
        log["pages"].append(record)
        ledger["updatedAt"] = log["updatedAt"] = now()
        write(AUDIT/"candidates.json",ledger)
        write(AUDIT/"arxiv-search.json",log)
        print(__import__('json').dumps({k:v for k,v in record.items() if k in ('queryId','status','totalResults','returned','nextStart','error')}),flush=True)
        if restricted:break


if __name__ == "__main__":main()
