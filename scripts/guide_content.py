"""Safe, dependency-free rendering for imported research overview HTML."""
from __future__ import annotations

import hashlib
import html
from html.parser import HTMLParser
import re
from urllib.parse import urljoin, urlparse

TAGS = frozenset("p h2 h3 h4 h5 h6 strong b em i u s del code pre blockquote ul ol li dl dt dd table caption thead tbody tfoot tr th td figure figcaption img a br hr sup sub span div video source math semantics annotation mrow mi mn mo mtext mspace msup msub msubsup mfrac msqrt mroot munder mover munderover mtable mtr mtd mfenced menclose mpadded mphantom mstyle".split())
VOID = frozenset(("img", "br", "hr", "source"))
DROP = frozenset(("script", "style", "iframe", "object", "embed", "svg", "form", "input", "textarea", "select"))
MATH_ATTRS = frozenset("display mathvariant stretchy separator fence accent accentunder columnalign rowalign columnspacing rowspacing lspace rspace width height depth notation encoding displaystyle scriptlevel rowspan columnspan".split())


def safe_url(value):
    try:
        p = urlparse(value)
        return p.scheme in ("https", "http") and bool(p.hostname) and not p.username and not p.password
    except (TypeError, ValueError):
        return False


class SafeHTML(HTMLParser):
    def __init__(self, base=""):
        super().__init__(convert_charrefs=True)
        self.base, self.output, self.text, self.stack = base, [], [], []
        self.dropped = 0

    def handle_starttag(self, tag, attrs):
        if self.dropped:
            if tag in DROP:
                self.dropped += 1
            return
        if tag in DROP:
            self.dropped = 1
            return
        if tag not in TAGS:
            return
        clean = {}
        for key, value in attrs:
            if value is None:
                continue
            if key in ("href", "src", "poster") and ((tag == "a" and key == "href") or (tag in ("img", "video", "source") and key in ("src", "poster"))):
                url = urljoin(self.base, value)
                if safe_url(url):
                    clean[key] = url
            elif key in ("alt", "title"):
                clean[key] = value
            elif key in ("colspan", "rowspan", "start", "value", "width", "height") and re.fullmatch(r"\d{1,5}", value):
                clean[key] = value
            elif key in MATH_ATTRS and tag in TAGS and (tag.startswith("m") or tag == "annotation"):
                clean[key] = value
            elif key == "xmlns" and tag == "math":
                clean[key] = "http://www.w3.org/1998/Math/MathML"
        if tag == "a":
            clean.update(target="_blank", rel="noopener noreferrer")
        if tag == "img":
            clean.update(loading="lazy", decoding="async")
        if tag == "video":
            clean.update(controls="", preload="none", playsinline="")
        if tag == "math":
            clean["xmlns"] = "http://www.w3.org/1998/Math/MathML"
        if tag in ("img", "source") and not clean.get("src"):
            return
        self.output.append("<" + tag + "".join(f' {k}="{html.escape(v, quote=True)}"' for k, v in clean.items()) + ">")
        if tag not in VOID:
            self.stack.append(tag)
        if tag in ("p", "li", "h2", "h3", "h4", "tr", "br"):
            self.text.append(" ")

    def handle_endtag(self, tag):
        if self.dropped:
            if tag in DROP:
                self.dropped -= 1
            return
        if tag in self.stack:
            while self.stack:
                current = self.stack.pop()
                self.output.append(f"</{current}>")
                if current == tag:
                    break
            self.text.append(" ")

    def handle_data(self, data):
        if not self.dropped:
            self.output.append(html.escape(data))
            self.text.append(data)

    def finish(self):
        for tag in reversed(self.stack):
            self.output.append(f"</{tag}>")
        return "".join(self.output), re.sub(r"\s+", " ", "".join(self.text)).strip()


def sanitize_html(value, base=""):
    parser = SafeHTML(base)
    parser.feed(value)
    parser.close()
    return parser.finish()[0]


def plain_text(value):
    parser = SafeHTML()
    parser.feed(value)
    parser.close()
    return parser.finish()[1]


def content_hash(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def is_imported(guide):
    return guide.get("basis") == "alphaxiv-overview"


def is_rich(guide):
    return is_imported(guide) or (guide.get("basis") == "paper" and guide.get("format") == "longform-v1")


def summary(guide, language="en"):
    part = guide.get(language, {})
    return part.get("summary") or part.get("method") or ""


def render_guide(guide, language):
    if is_rich(guide):
        source = guide.get("source", {}).get("languages", {}).get(language, {}).get("url") or guide.get("source", {}).get("url", "")
        return '<div class="overview-content" lang="' + ("zh-CN" if language == "zh" else "en") + '">' + sanitize_html(guide[language]["html"], source) + "</div>"
    labels = {"en": ("The question", "The approach", "Why it matters"), "zh": ("研究问题", "核心方法", "研究价值")}[language]
    return "<dl>" + "".join(f'<div class="guide-part"><dt>{label}</dt><dd>{html.escape(guide[language][key])}</dd></div>' for label, key in zip(labels, ("question", "method", "contribution"))) + "</dl>"
