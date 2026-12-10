#!/usr/bin/env python3
"""Clean URLs for healthume.com (no ".html" anywhere).

GitHub Pages serves  blog/foo.html  at  /blog/foo  and  blog/index.html  at  /blog/ , so pages stay
as .html files on disk but every URL the site publishes is the clean one:

    index.html              -> /
    blog/index.html         -> /blog/
    blog/foo.html           -> /blog/foo
    blog/page-2.html        -> /blog/page-2
    tools/bmi-calculator.html -> /tools/bmi-calculator

This script is the last step of scripts/apply_layout.py (so it runs on every publish). It is
idempotent. For every page it:
  1. rewrites internal links (href, form action, meta refresh) to root-relative clean URLs,
  2. rewrites absolute https://www.healthume.com/... URLs (canonical, Open Graph, JSON-LD) to clean URLs,
  3. adds a tiny head script that turns an old ".html" address into the clean one in the address bar
     (the page also carries a clean canonical, so search engines consolidate on the clean URL),
and it cleans feed.xml, sitemap.xml and js/search-db.js, and writes redirect pages for URLs that moved
(ALIASES below), so every old link keeps working.

Rules for anyone writing content: link to pages as /blog/<slug>, /tools/bmi-calculator, /about#funding,
never with ".html".
"""
import pathlib
import posixpath
import re
import sys

ROOT = pathlib.Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else pathlib.Path(__file__).resolve().parent.parent
BASE = 'https://www.healthume.com'
REDIRECT_MARK = 'name="healthume:redirect"'

# Old file (path from site root, without .html) -> new file (same form). The old file becomes a redirect page.
ALIASES = {
    'tools/bmi_calculator': 'tools/bmi-calculator',
    'tools/calorie_calculator': 'tools/calorie-calculator',
}
for k in range(2, 30):
    ALIASES[f'blog/index-page-{k}'] = f'blog/page-{k}'

SKIP_DIRS = ('.', '_', 'scripts')
NOT_SCHEME = re.compile(r'^(?:[a-z][a-z0-9+.-]*:|//|#)', re.I)
ADDR_SCRIPT = ('<script id="clean-url">(function(){var p=location.pathname,c=p.replace(/\\/index\\.html$/,"/")'
               '.replace(/\\.html$/,"");if(c!==p)history.replaceState(null,"",c+location.search+location.hash)})();</script>')


def clean_path(path):
    """'/blog/foo.html' -> '/blog/foo', '/blog/index.html' -> '/blog/', aliases applied. Leaves non-.html alone."""
    if path.endswith('/index.html'):
        path = path[:-len('index.html')]
    elif path == 'index.html':
        path = '/'
    elif path.endswith('.html'):
        path = path[:-5]
        key = path.lstrip('/')
        if key in ALIASES:
            path = '/' + ALIASES[key]
    return path


def split_url(u):
    m = re.match(r'([^?#]*)(.*)', u, re.S)
    return m.group(1), m.group(2)


def page_url(rel):
    """URL path of a file at rel (posix path from root)."""
    return clean_path('/' + rel)


def rewrite_link(value, rel):
    """Rewrite one href/action value found in the file at rel. Returns the new value."""
    v = value.strip()
    if not v:
        return value
    m = re.match(r'https?://(?:www\.)?healthume\.com(/.*)?$', v, re.I)
    if m:
        path, rest = split_url(m.group(1) or '/')
        return BASE + clean_path(path) + rest
    if NOT_SCHEME.match(v):
        return value
    path, rest = split_url(v)
    if not path.endswith('.html') and not path.endswith('/'):
        return value  # assets, feeds, images, ...
    if not path.startswith('/'):
        base_dir = posixpath.dirname('/' + rel)
        path = posixpath.normpath(posixpath.join(base_dir, path))
        if v.split('?')[0].split('#')[0].endswith('/') and not path.endswith('/'):
            path += '/'
    return clean_path(path) + rest


ABS_RE = re.compile(r'https?://(?:www\.)?healthume\.com(/[^\s"\'<>\\)]*)?', re.I)


def clean_absolute(s):
    def rep(m):
        path, rest = split_url(m.group(1) or '/')
        return BASE + clean_path(path) + rest
    return ABS_RE.sub(rep, s)


ATTR_RE = re.compile(r'(\b(?:href|action)\s*=\s*)(["\'])(.*?)\2', re.S | re.I)
REFRESH_RE = re.compile(r'(<meta http-equiv="refresh" content="\d+;\s*url=)([^"]+)(")', re.I)


def redirect_page(target_path, title='Healthume'):
    url = BASE + target_path
    return f'''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta {REDIRECT_MARK} content="{target_path}">
    <meta name="robots" content="noindex,follow">
    <title>{title}</title>
    <link rel="canonical" href="{url}">
    <meta http-equiv="refresh" content="0; url={target_path}">
    <script>location.replace('{target_path}' + location.search + location.hash);</script>
</head>
<body>
    <p>This page has moved to <a href="{target_path}">{url}</a>.</p>
</body>
</html>
'''


def write_alias_redirects():
    n = 0
    for old, new in ALIASES.items():
        if not (ROOT / f'{new}.html').exists():
            continue
        f = ROOT / f'{old}.html'
        if f.exists() and REDIRECT_MARK not in f.read_text(encoding='utf-8'):
            continue  # a real page still lives there; never overwrite it
        out = redirect_page('/' + new)
        if not f.exists() or f.read_text(encoding='utf-8') != out:
            f.write_text(out, encoding='utf-8')
            n += 1
    return n


def process_html(f):
    rel = f.relative_to(ROOT).as_posix()
    s = f.read_text(encoding='utf-8')
    orig = s
    s = ATTR_RE.sub(lambda m: m.group(1) + m.group(2) + rewrite_link(m.group(3), rel) + m.group(2), s)
    s = REFRESH_RE.sub(lambda m: m.group(1) + rewrite_link(m.group(2), rel) + m.group(3), s)
    s = clean_absolute(s)
    # search page templates and other JS-built links
    s = re.sub(r'(["\'`])(?:\.\./)?(blog|shop)/\$\{([^}]+)\}\.html', r'\1/\2/${\3}', s)
    is_redirect = REDIRECT_MARK in s
    if not is_redirect and rel != '404.html' and '<head' in s:
        s = re.sub(r'[ \t]*<script id="clean-url">.*?</script>\n?', '', s)
        m = re.search(r'<meta charset=[^>]*>', s, re.I) or re.search(r'<head[^>]*>', s, re.I)
        if m:
            s = s[:m.end()] + '\n    ' + ADDR_SCRIPT + s[m.end():]
    if s != orig:
        f.write_text(s, encoding='utf-8')
        return True
    return False


def process_text(f):
    if not f.exists():
        return False
    s = f.read_text(encoding='utf-8')
    out = clean_absolute(s)
    if out != s:
        f.write_text(out, encoding='utf-8')
        return True
    return False


def main():
    n_alias = write_alias_redirects()
    n = 0
    for f in sorted(ROOT.rglob('*.html')):
        rel = f.relative_to(ROOT)
        if rel.parts[0].startswith(SKIP_DIRS):
            continue
        n += process_html(f)
    for name in ('sitemap.xml', 'feed.xml', 'js/search-db.js', 'robots.txt'):
        n += process_text(ROOT / name)
    print(f'clean_urls.py: {n} file(s) updated, {n_alias} redirect page(s) written')


if __name__ == '__main__':
    main()
