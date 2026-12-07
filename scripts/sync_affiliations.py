"""Resumable extraction of paper-time affiliations from first-party HTML.

Only explicit author-affiliation elements are accepted. No PDF is downloaded,
and no current author-profile affiliation is substituted. Ambiguous front matter
is left for review. Run with requests and beautifulsoup4 installed.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import unicodedata

ROOT = Path(__file__).resolve().parents[1]
INSTITUTION = re.compile(r'(?i)universit|institut|academ|research|laborator|\blabs?\b|school|college|cent(?:er|re)|observatory|agency|department|division|\b(?:MIT|ETH|EPFL|INRIA|INRAE|CNRS|DLR|ESA|NASA|JPL|ATR|KAIST|KAUST|NTU|NUS|TUM|UCL|UCLA|USC|CSIC|CSIRO|CNR|NOAA|ECMWF|IBM|Google|Microsoft|Amazon|Meta|Huawei|Alibaba|Tencent|SenseTime|NVIDIA|BAAI|ByteDance|Apple|Mila|ServiceNow|Planet|EUMETSAT|Wageningen|Baidu|Zuse|MeteoSwiss|CICERO|CIMMYT)\b')


def clean_affiliation(node):
    from bs4 import BeautifulSoup
    if isinstance(node, str):
        value = node
    else:
        copy = BeautifulSoup(str(node), "html.parser")
        for item in copy.select('.ltx_contact_name, .ltx_note, sup, a, script, style, annotation'):
            item.decompose()
        value = copy.get_text(' ', strip=True)
    value = re.sub(r'\s+', ' ', value).strip(' ,;:†‡*')
    value = re.sub(r'https?://\S+|\S+@\S+', '', value).strip(' ,;:')
    value = value.replace('Φ \\Phi', 'Φ').replace('\\addr', '').replace('\\dagger','').strip(' †‡')
    value = re.sub(r'\[[\d.]+\s*(?:em|pt|ex|mm|cm|in)\]|\s+and is$', '', value).strip()
    # Keep only the actual affiliation, not appended project/contact prose.
    value = re.split(r'(?i)(?:project (?:page|website)|corresponding(?: and senior)? author|equal contribution|\b(?:e-?mail)\b)', value)[0].strip(' .;,')
    value = re.sub(r'\b(?:organization|city|postcode|country|addressline)\s*=\s*', '', value)
    return value if 2 < len(value) < 400 and INSTITUTION.search(value) and not re.search(r'[{}@]|\\(?:thanks|author|email)', value) else ''


def extract_affiliations(html, authors=()):
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(html, 'html.parser')
    front = soup.select_one('.ltx_authors')
    if not front:
        return [], ''
    nodes = front.select('.ltx_role_affiliation, .ltx_affiliation, .ltx_address')
    names, seen = [], set()
    for node in nodes:
        value = clean_affiliation(node)
        key = unicodedata.normalize('NFKC', value).casefold()
        if value and key not in seen:
            seen.add(key)
            names.append(value)
    # IEEE-style papers often put the affiliations in front-matter thanks.
    note_nodes = soup.select('.ltx_authors .ltx_note_content, .ltx_title_document .ltx_note_content, .ltx_authors .ltx_pubnote, .ltx_title_document .ltx_pubnote')
    for node in note_nodes:
        note = re.sub(r'\s+', ' ', node.get_text(' ', strip=True))
        for sentence in re.split(r'(?<=\.)\s+(?=[A-Z])|;\s*|,\s*(?=[A-Z][A-Za-z .~-]{2,80}\s(?:is|are)\s+(?:also\s+)?with\b)', note):
            match = re.search(r'\b(?:is|are)\s+(?:also\s+)?with\s+(?:the\s+)?(.+)', sentence)
            if not match:
                continue
            value = re.split(r'(?i)\(?\s*(?:e-?mail|corresponding author|this work was)', match[1])[0].strip(' ().,;')
            for part in re.split(r',?\s+and\s+(?:is\s+)?also\s+with\s+(?:the\s+)?|,?\s+also\s+with\s+(?:the\s+)?', value):
                value = clean_affiliation(part)
                key = unicodedata.normalize('NFKC', value).casefold()
                if value and key not in seen:
                    seen.add(key)
                    names.append(value)
    if not names and authors:
        # Some conference templates place numbered institution rows inside the
        # person-name container. Keep only separated institution fragments and
        # reject any fragment that still contains a listed author's name.
        norm = lambda s: re.sub(r'[^a-z0-9]', '', unicodedata.normalize('NFKD', s).encode('ascii','ignore').decode().lower())
        for node in front.select('.ltx_personname'):
            copy = BeautifulSoup(str(node), 'html.parser')
            for item in copy.select('.ltx_note, .ltx_pubnotes, a, annotation'):
                item.decompose()
            for item in copy.select('br, sup'):
                item.replace_with('\n')
            for fragment in copy.get_text(' ').splitlines():
                value = clean_affiliation(fragment)
                if not value or any(norm(a) in norm(value) for a in authors if norm(a)):
                    continue
                key = unicodedata.normalize('NFKC',value).casefold()
                if key not in seen:
                    seen.add(key)
                    names.append(value)
    return names, hashlib.sha256((str(front)+''.join(str(n) for n in note_nodes)).encode()).hexdigest()


def main():
    import requests
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--proxy')
    parser.add_argument('--workers', type=int, default=3)
    parser.add_argument('--limit', type=int)
    parser.add_argument('--retry', action='store_true')
    parser.add_argument('--status', help='Only retry this audit status')
    args = parser.parse_args()
    path = ROOT / 'data/paper-affiliations.json'
    doc = json.loads(path.read_text(encoding='utf-8')) if path.exists() else {'schemaVersion': 1, 'papers': {}}
    metadata = json.loads((ROOT / 'data/paper-metadata.json').read_text(encoding='utf-8'))['papers']
    status_path = ROOT / 'research/affiliation-audit.json'
    audit = json.loads(status_path.read_text(encoding='utf-8')) if status_path.exists() else {'papers': {}}
    pending = [(pid, p) for pid, p in metadata.items() if pid not in doc['papers'] and (args.retry or pid not in audit['papers']) and (not args.status or audit['papers'].get(pid,{}).get('status') == args.status)]
    if args.limit:
        pending = pending[:args.limit]

    def fetch(item):
        pid, paper = item
        aid = paper.get('arxiv')
        if not aid:
            guide_path = ROOT / 'data/guides' / (pid+'.json')
            if guide_path.exists():
                guide = json.loads(guide_path.read_text(encoding='utf-8'))
                if guide.get('basis') == 'alphaxiv-overview':
                    aid = guide.get('source',{}).get('arxiv')
        if not aid:
            return pid, None, {'status': 'needs-publisher-review'}
        url = 'https://arxiv.org/html/' + aid
        try:
            proxies = {'http': args.proxy, 'https': args.proxy} if args.proxy else None
            r = requests.get(url, timeout=40, proxies=proxies)
            if r.status_code != 200:
                return pid, None, {'status': 'http-' + str(r.status_code), 'url': url}
            from bs4 import BeautifulSoup
            soup = BeautifulSoup(r.text, 'html.parser')
            title_node = soup.select_one('.ltx_title_document')
            if title_node:
                for node in title_node.select('.ltx_note, .ltx_pubnotes'):
                    node.decompose()
            title = title_node.get_text(' ', strip=True) if title_node else ''
            norm = lambda s: re.sub(r'[^a-z0-9]', '', unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower())
            front = soup.select_one('.ltx_authors')
            if front:
                for node in front.select('.ltx_note, .ltx_pubnotes, sup'):
                    node.decompose()
            author_text = norm(front.get_text(' ',strip=True)) if front else ''
            author_matches = sum(bool(norm(a)) and norm(a) in author_text for a in paper.get('authors',[]))
            if norm(title) != norm(paper['title']) and author_matches < min(2,len(paper.get('authors',[])) or 2):
                return pid, None, {'status': 'needs-title-review', 'url': r.url, 'htmlTitle': title}
            names, digest = extract_affiliations(r.text, paper.get('authors',[]))
            if not names:
                return pid, None, {'status': 'needs-frontmatter-review', 'url': r.url}
            row = {'names': names, 'source': {'name': 'arXiv paper HTML', 'url': r.url, 'paperTitle': title, 'identity': 'title-match' if norm(title)==norm(paper['title']) else 'arxiv-id-and-author-match', 'matchedAuthors': author_matches, 'checkedAt': datetime.now(timezone.utc).isoformat(timespec='seconds'), 'method': 'author-affiliation-elements-and-frontmatter-notes', 'frontMatterSha256': digest}}
            return pid, row, {'status': 'verified-paper-frontmatter', 'url': r.url}
        except requests.RequestException as e:
            return pid, None, {'status': 'network-error', 'url': url, 'error': type(e).__name__}

    def save():
        doc['updatedAt'] = datetime.now(timezone.utc).date().isoformat()
        for target, data in ((path,doc),(status_path,audit)):
            data['papers'] = dict(sorted(data['papers'].items()))
            temporary = target.with_suffix('.tmp')
            temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
            temporary.replace(target)

    with ThreadPoolExecutor(max_workers=max(1, min(args.workers, 4))) as pool:
        for i, future in enumerate(as_completed([pool.submit(fetch, item) for item in pending]), 1):
            pid, row, state = future.result()
            audit['papers'][pid] = state
            if row:
                doc['papers'][pid] = row
            if i % 25 == 0:
                save()
                print(f'{i}/{len(pending)} checked; {len(doc["papers"])} sourced affiliations', flush=True)
    save()
    print(json.dumps({'checked': len(pending), 'verified': len(doc['papers']), 'total': len(metadata)}))


if __name__ == '__main__':
    main()
