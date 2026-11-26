"""Small helpers for downloaders that read a museum's own web pages (HTML) rather than an API.

Additive to common.py: nothing here changes how other downloaders behave.

  page(d, url, name)     the page's text, cached on disk under cache/pages/<name>.html
  meta(page, prop)       an Open Graph / meta tag's content
  text(fragment)         plain text from an HTML fragment
  robots(url)            a urllib.robotparser for the site, read with our User-Agent
"""

import html
import os
import re
import urllib.parse
import urllib.robotparser

from common import USER_AGENT


def page(d, url, name=None, encoding="utf-8"):
    """A page's text, cached under cache/pages/. name defaults to a safe version of the URL path."""
    if name is None:
        parts = urllib.parse.urlsplit(url)
        name = (parts.path.strip("/") + ("?" + parts.query if parts.query else "")) or "index"
    name = re.sub(r"[^A-Za-z0-9._-]+", "_", name)[:180]
    path = os.path.join(d.cache, "pages", name + ".html")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return f.read()
    body = d.get(url, headers={"Accept": "text/html,*/*"}).decode(encoding, "replace")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".part", "w", encoding="utf-8") as f:
        f.write(body)
    os.replace(path + ".part", path)
    return body


def meta(page_text, prop):
    for pattern in (r'<meta[^>]+(?:property|name|itemprop)="%s"[^>]+content="([^"]*)"',
                    r'<meta[^>]+content="([^"]*)"[^>]+(?:property|name|itemprop)="%s"'):
        m = re.search(pattern % re.escape(prop), page_text)
        if m:
            return html.unescape(m.group(1)).strip() or None
    return None


def text(fragment):
    if not fragment:
        return None
    fragment = re.sub(r"<br\s*/?>|</p>|</div>|</li>", "\n", fragment, flags=re.I)
    fragment = html.unescape(re.sub(r"<[^>]+>", " ", fragment))
    fragment = re.sub(r"[ \t\xa0]+", " ", fragment)
    fragment = re.sub(r"\s*\n\s*", "\n", fragment).strip()
    return fragment or None


def robots(url):
    parts = urllib.parse.urlsplit(url)
    parser = urllib.robotparser.RobotFileParser(f"{parts.scheme}://{parts.netloc}/robots.txt")
    parser.read()
    return parser


def allowed(parser, url):
    return parser.can_fetch(USER_AGENT, url)
