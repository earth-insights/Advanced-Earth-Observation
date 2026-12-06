"""Record an OpenAlex citation frontier for an identity-verified candidate.

Uses public bibliographic endpoints only. Indexed citation edges are discovery
evidence, not a claim that the reference text was independently checked.
Does not download PDFs or retain API response bodies.
"""
import argparse
import hashlib
import json
import re
import time

from discover_conference_papers import AUDIT, ROOT, KEYWORDS, normalize, now, read, write


def brief(work):
    return {"id":work["id"], "title":work.get("title") or work.get("display_name"),
            "doi":work.get("doi"), "year":work.get("publication_year"),
            "date":work.get("publication_date"), "ids":work.get("ids", {}),
            "authors":[a.get("author", {}).get("display_name") for a in work.get("authorships", [])],
            "landingPages":[p.get("landing_page_url") for p in work.get("locations", []) if p.get("landing_page_url")]}


def main():
    import requests
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--seed", required=True)
    p.add_argument("--openalex-id", required=True)
    p.add_argument("--depth", type=int, default=1)
    p.add_argument("--cited-by-cursor", default="*")
    p.add_argument("--proxy")
    args = p.parse_args()
    ledger = read(AUDIT / "candidates.json", {})
    seed = ledger["papers"][args.seed]
    graph = read(AUDIT / "citation-graph.json", {"schemaVersion":1, "nodes":{}, "edges":{}, "expansions":[], "sourceErrors":[]})
    metadata = read(ROOT / "data/paper-metadata.json", {})["papers"]
    known = {normalize(t): pid for pid,m in metadata.items() for t in [m["title"], *m.get("aliases", [])]}
    s = requests.Session()
    if args.proxy:
        s.proxies.update({"http":args.proxy, "https":args.proxy})
    requests_made = []
    def get(url, params=None):
        time.sleep(1)
        r = s.get(url, params=params, timeout=40)
        requests_made.append({"url":r.url, "checkedAt":now(), "httpStatus":r.status_code})
        r.raise_for_status()
        return r.json(), r.url
    try:
        work, source = get("https://api.openalex.org/works/" + args.openalex_id.rsplit("/",1)[-1])
        if normalize(work.get("title", "")) != normalize(seed["title"]):
            raise ValueError("OpenAlex seed title does not match the verified candidate")
        seed_id = work["id"]
        graph["nodes"][seed_id] = brief(work)
        reference_ids = work.get("referenced_works", [])
        references = []
        reference_queries = []
        for offset in range(0, len(reference_ids) if args.cited_by_cursor == '*' else 0, 40):
            identifiers = "|".join(w.rsplit("/",1)[-1] for w in reference_ids[offset:offset+40])
            data, url = get("https://api.openalex.org/works", {"filter":"openalex_id:"+identifiers, "per-page":100})
            references.extend(data.get("results", []))
            reference_queries.append(url)
        cited, cited_url = get("https://api.openalex.org/works", {
            "filter":"cites:"+seed_id.rsplit("/",1)[-1]+",from_publication_date:2022-01-01,to_publication_date:2026-12-06",
            "per-page":100, "sort":"publication_date:desc", "cursor":args.cited_by_cursor})
        checked = now()
        additions = 0
        for direction, works in [("references", references), ("cited-by", cited.get("results", []))]:
            for item in works:
                node = brief(item)
                graph["nodes"][node["id"]] = node
                citing, cited_work = (seed_id,node["id"]) if direction == "references" else (node["id"],seed_id)
                edge_id = citing.rsplit("/",1)[-1]+"->"+cited_work.rsplit("/",1)[-1]
                edge = graph["edges"].setdefault(edge_id, {"citing":citing, "cited":cited_work, "observations":[]})
                observation = {"seed":args.seed, "direction":direction, "depth":args.depth, "checkedAt":checked,
                               "evidence":"OpenAlex indexed citation; reference text not independently checked",
                               "source":source if direction == "references" else cited_url}
                edge["observations"].append(observation)
                groups = [key for key,pattern in KEYWORDS.items() if re.search(pattern,node["title"] or "",re.I)]
                if not groups or not node["year"] or not 2022 <= node["year"] <= 2026 or node["date"] and node["date"] > "2026-12-06":
                    continue
                key = "candidate-"+hashlib.sha256(normalize(node["title"]).encode()).hexdigest()[:16]
                if key not in ledger["papers"]:
                    additions += 1
                    exact = known.get(normalize(node["title"]))
                    ledger["papers"][key] = {"title":node["title"],"url":node["doi"] or node["id"],"year":node["year"],
                        "venue":"unverified", "status":"already-in-library" if exact else "needs-abstract-review",
                        "existingPaperId":exact, "discoveredAt":checked,"discoveries":[],"keywordGroups":groups}
                ledger["papers"][key]["discoveries"].append({"source":"OpenAlex citation graph", "seed":args.seed,
                    "direction":direction,"depth":args.depth,"edge":edge_id,"checkedAt":checked,"api":observation["source"]})
                ledger["papers"][key]["openalexId"] = node["id"]
        seed["openalexId"] = seed_id
        graph["expansions"].append({"seed":args.seed,"openalexId":seed_id,"checkedAt":checked,"depth":args.depth,
            "referenceIds":len(reference_ids),"referenceMetadataResolved":len(references),
            "referencesSkippedOnContinuation":args.cited_by_cursor != '*',
            "citedByResultsThisPage":len(cited.get("results",[])),"citedByTotalInRange":cited.get("meta",{}).get("count"),
            "nextCitedByCursor":cited.get("meta",{}).get("next_cursor"),
            "citedByCursor":args.cited_by_cursor,"newTitleCandidates":additions,"requests":requests_made})
        graph["updatedAt"] = ledger["updatedAt"] = checked
        write(AUDIT/"citation-graph.json",graph)
        write(AUDIT/"candidates.json",ledger)
        print(json.dumps({"seed":args.seed,"references":len(references),"citedBy":len(cited.get("results",[])),
                          "moreCitedBy":bool(cited.get("meta",{}).get("next_cursor")),"newCandidates":additions}),flush=True)
    except Exception as error:
        graph["sourceErrors"].append({"seed":args.seed,"checkedAt":now(),"error":str(error)[:350],"requests":requests_made})
        write(AUDIT/"citation-graph.json",graph)
        raise


if __name__ == "__main__":
    main()
