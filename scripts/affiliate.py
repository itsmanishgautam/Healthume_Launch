#!/usr/bin/env python3
"""Affiliate links and disclosures for Healthume shop pages. Safe to run any number of times.

Usage:
    python3 scripts/affiliate.py                 # apply the tag saved in _content/affiliate.json
    python3 scripts/affiliate.py yourtag-20      # save your Amazon Associates tag, then apply it

For every HTML page it:
  * adds ?tag=<your tag> to amazon.com links (search and /dp/ links) that do not carry a tag yet
    (amzn.to short links are created in Amazon's dashboard and already carry your tag)
  * marks Amazon links rel="sponsored nofollow noopener" and opens them in a new tab
  * on shop pages, adds a clear affiliate disclosure under the page heading (FTC / Amazon requirement)
scripts/apply_layout.py runs this automatically, so new pages stay in sync.
"""
import json
import pathlib
import re
import sys
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

ROOT = pathlib.Path(__file__).resolve().parent.parent
CONF = ROOT / '_content' / 'affiliate.json'
DISCLOSURE = ('<p class="affiliate-disclosure mt-3 mb-0" data-healthume="affiliate-disclosure"><strong>Disclosure:</strong> '
              'Healthume may earn a commission when you buy through links on this page, at no extra cost to you. '
              'As an Amazon Associate we earn from qualifying purchases. Partners do not decide what we recommend; '
              'see <a href="{p}about.html#funding">how Healthume is funded</a>. Prices and availability change, so '
              'check the retailer before you buy.</p>')
AMZ = re.compile(r'<a\b([^>]*?)href="(https://(?:www\.)?(?:amazon\.[a-z.]+|amzn\.to)/[^"]*)"([^>]*)>')


def load_tag():
    if CONF.exists():
        return json.loads(CONF.read_text(encoding='utf-8')).get('amazon_tag', '').strip()
    return ''


def tagged(url, tag):
    if not tag or 'amzn.to/' in url:
        return url
    parts = urlsplit(url.replace('&amp;', '&'))
    q = [(k, v) for k, v in parse_qsl(parts.query, keep_blank_values=True) if k != 'tag']
    q.append(('tag', tag))
    return urlunsplit(parts._replace(query=urlencode(q))).replace('&', '&amp;')


def fix_link(m, tag):
    before, url, after = m.group(1), m.group(2), m.group(3)
    attrs = re.sub(r'\s(?:rel|target)="[^"]*"', '', before + ' ' + after).strip()
    return f'<a {attrs} href="{tagged(url, tag)}" target="_blank" rel="sponsored nofollow noopener">'.replace('  ', ' ')


def process(f, tag):
    s = f.read_text(encoding='utf-8')
    if 'name="healthume:redirect"' in s:
        return False
    o = s
    s = AMZ.sub(lambda m: fix_link(m, tag), s)
    rel = f.relative_to(ROOT)
    if rel.parts[0] == 'shop' and 'data-healthume="affiliate-disclosure"' not in s:
        p = '../' * (len(rel.parts) - 1)
        m = re.search(r'<h1\b.*?</h1>\s*(<p class="hero-text[^"]*">.*?</p>)?', s, re.S)
        if m:
            s = s[:m.end()] + '\n                        ' + DISCLOSURE.format(p=p) + s[m.end():]
    if s != o:
        f.write_text(s, encoding='utf-8')
        return True
    return False


def main():
    if len(sys.argv) > 1:
        tag = sys.argv[1].strip()
        if not re.fullmatch(r'[A-Za-z0-9_-]{3,40}', tag):
            sys.exit('ERROR: that does not look like an Amazon Associates tag (e.g. yourname-20)')
        CONF.parent.mkdir(exist_ok=True)
        CONF.write_text(json.dumps({'amazon_tag': tag}, indent=1) + '\n', encoding='utf-8')
    tag = load_tag()
    n = sum(process(f, tag) for f in sorted(ROOT.rglob('*.html')) if not f.relative_to(ROOT).parts[0].startswith(('_', '.', 'scripts')))
    print(f'affiliate.py: updated {n} page(s); amazon tag: {tag or "(none set yet)"}')


if __name__ == '__main__':
    main()
