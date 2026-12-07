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
from html import unescape
import json
from pathlib import Path
import re
import unicodedata

ROOT = Path(__file__).resolve().parents[1]
INSTITUTION = re.compile(r'(?i)universit|institut|academ|research|laborator|\blabs?\b|school|college|cent(?:er|re)|observatory|agency|department|division|\b(?:MIT|ETH|EPFL|INRIA|INRAE|CNRS|DLR|ESA|NASA|JPL|ATR|KAIST|KAUST|NTU|NUS|TUM|UCL|UCLA|USC|CSIC|CSIRO|CNR|NOAA|ECMWF|IBM|Google|Microsoft|Amazon|Meta|Huawei|Alibaba|Tencent|SenseTime|NVIDIA|BAAI|ByteDance|Apple|Mila|ServiceNow|Planet|EUMETSAT|Wageningen|Baidu|Zuse|MeteoSwiss|CICERO|CIMMYT)\b')
EXPLICIT_ORGANIZATION = re.compile(r'(?i)polytechni|politecnic|universit|école|\b(?:CINI|UCF|UNC|IMADA|SDU|UESTC|HKUST|BIFOLD|TU Berlin|UC San Diego|VITO|Cirad|TETIS|MITRE|TelePIX|DZYNE|Aspia Space|SI Analytics|Mosaix|InuTeq|ADNET|Deutsche Welle|Woven by Toyota|European Commission|Squirrel AI|China Telecom|Horizon Robotics|Univ)\b|\b(?:Inc\.?|Ltd\.?|LLC|Corporation)\b')


def normalize_identity(value):
    # Dotless Turkish i is not removed by NFKD; removing it loses author matches.
    value = value.translate(str.maketrans({'ı': 'i', 'ł': 'l', 'Ł': 'L'}))
    return re.sub(r'[^a-z0-9]', '', unicodedata.normalize('NFKD', value).encode('ascii', 'ignore').decode().lower())


def frontmatter_soup(html):
    """Keep author blocks and first-page bottom matter, never body/references."""
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(html, 'html.parser')
    article = soup.select_one('article') or soup
    parts = []
    for node in article.children:
        if getattr(node, 'name', None) == 'section':
            break
        if getattr(node, 'name', None):
            parts.append(str(node))
    front = BeautifulSoup(''.join(parts), 'html.parser')
    for node in front.select('.ltx_abstract, figure, .ltx_bibliography'):
        node.decompose()
    return front


def publisher_affiliations(paper, get):
    """Use publication-specific publisher deposits or explicit HTML metadata.

    The injected getter keeps network handling at the CLI boundary. Crossref's
    author affiliations are deposited for the publication, not current profiles.
    Search results are never accepted here as an identity match on authors alone.
    """
    from bs4 import BeautifulSoup
    candidates = []
    if paper.get('doi'):
        candidates.append(('crossref', 'https://api.crossref.org/works/'+paper['doi']))
    url = paper.get('venueSource') or paper.get('metadataSource')
    if url:
        candidates.append(('publisher-html', url))
    failures = []
    for kind, url in candidates:
        response = get(url)
        if response.status_code != 200:
            failures.append({'url': url, 'status': response.status_code})
            continue
        if kind == 'crossref':
            message = response.json()['message']
            title = ' '.join(message.get('title', []))
            creators = message.get('author', [])
            authors = [' '.join((a.get('given', ''), a.get('family', ''))).strip() for a in creators]
            values = [item.get('name', '') for a in creators for item in a.get('affiliation', [])]
        else:
            soup = BeautifulSoup(response.text, 'html.parser')
            node = soup.select_one('meta[name="citation_title"]')
            title = node.get('content', '') if node else (soup.title.get_text(' ', strip=True) if soup.title else '')
            authors = [n.get('content', '') for n in soup.select('meta[name="citation_author"]')]
            values = [n.get('content', '') for n in soup.select('meta[name="citation_author_institution"]')]
        expected_titles = [normalize_identity(t) for t in [paper['title']]+paper.get('aliases', [])]
        exact = normalize_identity(title) in expected_titles
        author_matches = len(set(map(normalize_identity, authors)) & set(map(normalize_identity, paper.get('authors', []))))
        # A publisher HTML title may include the site name after the paper title.
        html_title_match = kind == 'publisher-html' and any(t and t in normalize_identity(title) for t in expected_titles)
        if not (exact or html_title_match or (kind == 'crossref' and author_matches >= 2)):
            failures.append({'url': url, 'status': 'identity-review'})
            continue
        names = []
        for raw in values:
            for value in unescape(raw).split(';'):
                value = re.sub(r'\s+', ' ', value).strip()
                value = re.sub(r'\s+([,;])', r'\1', value)
                if 2 < len(value) < 400 and not re.search(r'https?://|@|[{}]', value) and value not in names:
                    names.append(value)
        if names:
            source = {'name': 'Publisher-deposited author affiliations (Crossref)' if kind == 'crossref' else 'Official publisher author-affiliation metadata',
                      'url': response.url, 'paperTitle': title, 'checkedAt': datetime.now(timezone.utc).isoformat(timespec='seconds'),
                      'method': 'publication-specific-author-affiliation-metadata', 'identity': 'title-match' if exact or html_title_match else 'doi-and-author-match', 'matchedAuthors': author_matches}
            return {'names': names, 'source': source}, {'status': 'verified-paper-frontmatter', 'url': response.url}
        failures.append({'url': url, 'status': 'affiliation-metadata-empty'})
    return None, {'status': 'needs-publisher-review', 'attemptedSources': failures}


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
    value = re.sub(r'\{[^{}]*\}@\S+', '', value)
    value = re.sub(r'https?://\S+|\S+@\S+', '', value).strip(' ,;:')
    value = value.replace('Φ \\Phi', 'Φ').replace('\\addr', '').replace('\\dagger','').strip(' †‡')
    value = re.sub(r'\[[\d.]+\s*(?:em|pt|ex|mm|cm|in)\]|\s+and is$', '', value).strip()
    # Keep only the actual affiliation, not appended project/contact prose.
    value = re.split(r'(?i)(?:project (?:page|website)|corresponding(?: and senior)? author|equal contribution|\b(?:e-?mail)\b)', value)[0].strip(' .;,')
    value = re.sub(r'\b(?:organization|city|postcode|country|addressline)\s*=\s*', '', value)
    value = value.rstrip(' (')
    return value if 2 < len(value) < 400 and (INSTITUTION.search(value) or EXPLICIT_ORGANIZATION.search(value)) and not re.search(r'[{}@]|\\(?:thanks|author|email)', value) else ''


def extract_affiliations(html, authors=()):
    from bs4 import BeautifulSoup
    soup = frontmatter_soup(html)
    front = soup.select_one('.ltx_authors')
    nodes = front.select('.ltx_role_affiliation, .ltx_affiliation, .ltx_address') if front else []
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
    if not names and authors and front:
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
    # AAAI/ACL templates put affiliations at the bottom of page one. Elsevier
    # uses ltx_role_address; standalone thanks may contain only an institution.
    extras = soup.select('.ltx_role_address, .ltx_logical-block.ltx_align_bottom .ltx_p, .ltx_authors .ltx_thanks_note .ltx_note_content')
    for node in extras:
        copy = BeautifulSoup(str(node), 'html.parser')
        for item in copy.select('.ltx_note_mark, .ltx_note_type, .ltx_tag_note, .ltx_contact_name, a, annotation, script, style'):
            item.decompose()
        # A line break inside one address is typesetting, not a new institution.
        for item in copy.select('br'):
            item.replace_with(' ')
        for item in copy.select('sup'):
            item.replace_with('\u241e')
        for fragment in re.sub(r'\s+', ' ', copy.get_text(' ', strip=True)).split('\u241e'):
            fragment = re.sub(r'^\s*(?:\d+[.)]?|[abc])\s+(?=[A-Z])', '', fragment)
            # Ordinary prose, funders, and internship acknowledgements are not
            # affiliation lines. Full IEEE "are with" statements were handled above.
            if re.search(r'(?i)\b(?:this work|supported|funded|grant|internship|manuscript|are with|is with|the authors|correspondence|equal contribution|the code)\b', fragment):
                continue
            value = clean_affiliation(fragment)
            if not value or any(normalize_identity(a) in normalize_identity(value) for a in authors if normalize_identity(a)):
                continue
            key = unicodedata.normalize('NFKC', value).casefold()
            if key not in seen:
                seen.add(key)
                names.append(value)
    return names, hashlib.sha256(str(soup).encode()).hexdigest()


def main():
    import requests
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--proxy')
    parser.add_argument('--workers', type=int, default=3)
    parser.add_argument('--limit', type=int)
    parser.add_argument('--retry', action='store_true', help='Compatibility flag; unresolved records are now retried by default')
    parser.add_argument('--status', help='Only retry this audit status')
    args = parser.parse_args()
    path = ROOT / 'data/paper-affiliations.json'
    doc = json.loads(path.read_text(encoding='utf-8')) if path.exists() else {'schemaVersion': 1, 'papers': {}}
    metadata = json.loads((ROOT / 'data/paper-metadata.json').read_text(encoding='utf-8'))['papers']
    status_path = ROOT / 'research/affiliation-audit.json'
    audit = json.loads(status_path.read_text(encoding='utf-8')) if status_path.exists() else {'papers': {}}
    # Unresolved records are work to resume, not permanently skipped failures.
    pending = [(pid, p) for pid, p in metadata.items() if pid not in doc['papers'] and (not args.status or audit['papers'].get(pid,{}).get('status') == args.status)]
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
            proxies = {'http': args.proxy, 'https': args.proxy} if args.proxy else None
            try:
                row, state = publisher_affiliations(paper, lambda url: requests.get(url, timeout=40, proxies=proxies))
                return pid, row, state
            except (requests.RequestException, ValueError, KeyError) as e:
                return pid, None, {'status': 'needs-publisher-review', 'error': type(e).__name__}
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
            norm = normalize_identity
            title = re.sub(r'\\titlecap\s*', '', title)
            front = frontmatter_soup(r.text)
            if front:
                for node in front.select('.ltx_note, .ltx_pubnotes, sup'):
                    node.decompose()
            author_text = norm(front.get_text(' ',strip=True)) if front else ''
            author_matches = sum(bool(norm(a)) and norm(a) in author_text for a in paper.get('authors',[]))
            titles = [paper['title']] + paper.get('aliases', [])
            if norm(title) not in [norm(t) for t in titles] and author_matches < min(2,len(paper.get('authors',[])) or 2):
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
        audit.update(verified=len(doc['papers']), pending=len(metadata)-len(doc['papers']), total=len(metadata))
        for target, data in ((path,doc),(status_path,audit)):
            data['papers'] = dict(sorted(data['papers'].items()))
            temporary = target.with_suffix('.tmp')
            temporary.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
            temporary.replace(target)

    with ThreadPoolExecutor(max_workers=max(1, min(args.workers, 4))) as pool:
        for i, future in enumerate(as_completed([pool.submit(fetch, item) for item in pending]), 1):
            pid, row, state = future.result()
            previous = audit['papers'].get(pid, {})
            if not row:
                for key in ('reason', 'pendingReason', 'nextAction'):
                    if key in previous:
                        state.setdefault(key, previous[key])
                if 'attemptedSources' in previous:
                    state['attemptedSources'] = previous['attemptedSources'] + state.get('attemptedSources', [])
            state.update(checkedAt=datetime.now(timezone.utc).isoformat(timespec='seconds'), attempts=previous.get('attempts', 1)+1,
                         previousStatus=previous.get('previousStatus') or previous.get('status'))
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
