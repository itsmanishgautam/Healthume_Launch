#!/usr/bin/env python3
"""Publish one new Healthume blog article from a JSON spec.

Usage (from the site root):
    python3 scripts/publish_post.py --list            # existing titles/slugs (for duplicate checks)
    python3 scripts/publish_post.py spec.json         # build + register the article
    python3 scripts/publish_post.py spec.json --check # validate only, write nothing

The spec is a JSON object:
{
  "title": "Article title (50-65 chars ideal)",
  "slug": "lowercase-hyphen-slug",
  "category": "Mental Health | Nutrition & Diet | Physical Health | Skin & Beauty",
  "topic_label": "Short topic tag shown on cards, e.g. Sleep",
  "description": "Meta description, 120-160 characters",
  "keywords": "comma, separated, keywords",
  "dek": "One-sentence subtitle under the H1",
  "teaser": "1-2 sentence card teaser",
  "icon": "font awesome icon name without fa-, e.g. leaf",
  "image_alt": "Descriptive alt text for the featured image",
  "svg": "<svg ...>original illustration, viewBox 0 0 1200 675</svg>",
  "summary": "Quick summary paragraph (plain text)",
  "body_html": "<p>...</p><h2>...</h2>... (only p, h2, h3, ul, ol, li, strong, em, a, table, blockquote)",
  "takeaways": ["...", "..."],
  "faq": [{"q": "...", "a": "..."}],
  "sources": [{"title": "...", "url": "https://..."}],
  "related": ["existing-article-slug", "..."]
}

It writes blog/<slug>.html and media/blog_images/<slug>.svg (+ .jpg when ImageMagick
is available), registers the article in blog/index*.html, the category pages,
the home page "Latest in wellness" grid, js/search-db.js, sitemap.xml and robots.txt,
then runs scripts/apply_layout.py so the shared header/footer are applied.
"""
import datetime as dt
import html
import json
import pathlib
import re
import shutil
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
BLOG = ROOT / 'blog'
IMG = ROOT / 'media' / 'blog_images'
BASE = 'https://www.healthume.com/'
PER_PAGE = 10
HOME_LATEST = 8

CATEGORIES = {
    'Mental Health': 'category-mental-health',
    'Nutrition & Diet': 'category-nutrition-diet',
    'Physical Health': 'category-physical-health',
    'Skin & Beauty': 'category-skin-beauty',
}
ALLOWED_TAGS = {'p', 'h2', 'h3', 'ul', 'ol', 'li', 'strong', 'em', 'a', 'table', 'thead', 'tbody',
                'tr', 'th', 'td', 'blockquote', 'br', 'div', 'span', 'caption'}

esc = lambda s: html.escape(s, quote=True)


def die(msg):
    sys.exit('ERROR: ' + msg)


def load_db():
    s = (ROOT / 'js' / 'search-db.js').read_text(encoding='utf-8')
    return s, json.loads(s[s.index('{'):s.rindex('}') + 1])


def existing_articles():
    """slug -> title for every article page in blog/."""
    out = {}
    for f in sorted(BLOG.glob('*.html')):
        if f.stem.startswith(('index', 'category-')):
            continue
        m = re.search(r'<h1[^>]*>(.*?)</h1>', f.read_text(encoding='utf-8'), re.S)
        t = re.sub(r'<[^>]+>', '', m.group(1)).strip() if m else f.stem
        out[f.stem] = html.unescape(re.sub(r'\s+', ' ', t))
    return out


def words(s):
    return len(re.sub(r'<[^>]+>', ' ', s).split())


def validate(spec):
    req = ['title', 'slug', 'category', 'topic_label', 'description', 'keywords', 'dek', 'teaser',
           'icon', 'image_alt', 'svg', 'summary', 'body_html', 'takeaways', 'faq', 'sources']
    for k in req:
        if not spec.get(k):
            die(f'missing field: {k}')
    if not re.fullmatch(r'[a-z0-9]+(-[a-z0-9]+)*', spec['slug']) or len(spec['slug']) > 70:
        die('slug must be lowercase-hyphenated, at most 70 chars')
    if spec['category'] not in CATEGORIES:
        die('category must be one of: ' + ', '.join(CATEGORIES))
    arts = existing_articles()
    if spec['slug'] in arts or (BLOG / f"{spec['slug']}.html").exists():
        die('slug already exists')
    norm = lambda t: re.sub(r'[^a-z0-9 ]', '', t.lower())
    if norm(spec['title']) in {norm(t) for t in arts.values()}:
        die('an article with this title already exists')
    if not 30 <= len(spec['title']) <= 70:
        die(f"title length {len(spec['title'])} (want 30-70)")
    if not 110 <= len(spec['description']) <= 165:
        die(f"description length {len(spec['description'])} (want 110-165)")
    body = spec['body_html']
    tags = {t.lower() for t in re.findall(r'</?\s*([a-zA-Z0-9]+)', body)}
    bad = tags - ALLOWED_TAGS
    if bad:
        die('body_html has disallowed tags: ' + ', '.join(sorted(bad)))
    if re.search(r'\son\w+\s*=|javascript:|<h1', body, re.I):
        die('body_html must not contain h1, event handlers or javascript: links')
    if body.count('<h2') < 4:
        die('body_html needs at least 4 <h2> sections')
    n = words(body)
    if n < 900:
        die(f'body_html has {n} words (want at least 900)')
    if len(spec['sources']) < 3:
        die('cite at least 3 sources')
    for s in spec['sources']:
        if not s.get('url', '').startswith('https://') or not s.get('title'):
            die('every source needs a title and an https url')
    if len(spec['faq']) < 3:
        die('include at least 3 FAQ entries')
    if len(spec['takeaways']) < 3:
        die('include at least 3 key takeaways')
    for r in spec.get('related', []):
        if r not in arts:
            die(f'related slug not found: {r}')
    svg = spec['svg'].strip()
    if not svg.startswith('<svg') or re.search(r'<script|\son\w+\s*=|href\s*=\s*["\']https?:|<image', svg, re.I):
        die('svg must be a self-contained <svg> with no scripts, event handlers, external refs or <image>')
    return arts, n


def write_image(spec):
    IMG.mkdir(parents=True, exist_ok=True)
    svg_path = IMG / f"{spec['slug']}.svg"
    svg_path.write_text(spec['svg'].strip() + '\n', encoding='utf-8')
    jpg_path = IMG / f"{spec['slug']}.jpg"
    conv = shutil.which('magick') or shutil.which('convert')
    if conv:
        try:
            subprocess.run([conv, '-density', '96', '-background', 'white', str(svg_path),
                            '-resize', '1200x675!', '-quality', '85', str(jpg_path)],
                           check=True, capture_output=True, timeout=120)
            if jpg_path.stat().st_size > 2000:
                return jpg_path.name
        except Exception as e:  # fall back to svg
            print('note: jpg conversion failed, using svg:', e)
    chrome = next((shutil.which(c) for c in ('google-chrome', 'chromium', 'chromium-browser') if shutil.which(c)), None)
    if chrome:
        png = IMG / f"{spec['slug']}.tmp.png"
        try:
            subprocess.run([chrome, '--headless=new', '--no-sandbox', '--disable-gpu', '--hide-scrollbars',
                            '--window-size=1200,675', f'--screenshot={png}', svg_path.as_uri()],
                           check=True, capture_output=True, timeout=120)
            from PIL import Image
            Image.open(png).convert('RGB').save(jpg_path, 'JPEG', quality=85, optimize=True)
            png.unlink()
            return jpg_path.name
        except Exception as e:
            print('note: chrome rasterising failed, using svg:', e)
            png.unlink(missing_ok=True)
    return svg_path.name


def article_html(spec, img, arts, n_words, today):
    slug, title, cat = spec['slug'], spec['title'], spec['category']
    url = f'{BASE}blog/{slug}.html'
    img_url = f'{BASE}media/blog_images/{img}'
    cat_file = CATEGORIES[cat] + '.html'
    read_min = max(3, round(n_words / 220))
    pretty = today.strftime('%B %-d, %Y')
    iso = today.isoformat()
    ld = [
        {"@context": "https://schema.org", "@type": "Article", "headline": title,
         "description": spec['description'], "image": [img_url], "datePublished": iso, "dateModified": iso,
         "articleSection": cat, "keywords": spec['keywords'], "wordCount": n_words, "inLanguage": "en",
         "author": {"@type": "Organization", "name": "Healthume Editorial Team", "url": BASE},
         "publisher": {"@type": "Organization", "name": "Healthume",
                       "logo": {"@type": "ImageObject", "url": f"{BASE}media/logo.png"}},
         "mainEntityOfPage": {"@type": "WebPage", "@id": url},
         "citation": [s['url'] for s in spec['sources']]},
        {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": BASE},
            {"@type": "ListItem", "position": 2, "name": "Articles", "item": f"{BASE}blog/index.html"},
            {"@type": "ListItem", "position": 3, "name": cat, "item": f"{BASE}blog/{cat_file}"},
            {"@type": "ListItem", "position": 4, "name": title, "item": url}]},
        {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
            {"@type": "Question", "name": f['q'], "acceptedAnswer": {"@type": "Answer", "text": f['a']}}
            for f in spec['faq']]},
    ]
    ld_html = '\n'.join(
        '    <script type="application/ld+json">\n    ' + json.dumps(x, ensure_ascii=False).replace('</', '<\\/') + '\n    </script>'
        for x in ld)
    t_full = f'{title} | Healthume'
    takeaways = '\n'.join(f'                            <li>{esc(t)}</li>' for t in spec['takeaways'])
    faq = '\n'.join(
        f'                    <h3>{esc(f["q"])}</h3>\n                    <p>{esc(f["a"])}</p>' for f in spec['faq'])
    sources = '\n'.join(
        f'                        <li><a href="{esc(s["url"])}" target="_blank" rel="noopener">{esc(s["title"])}</a></li>'
        for s in spec['sources'])
    related = list(dict.fromkeys(spec.get('related', [])))[:4]
    rel_html = '\n'.join(f'                        <li><a href="{r}.html">{esc(arts[r])}</a></li>' for r in related)
    rel_block = f'''                    <h2>Related reading on Healthume</h2>
                    <ul>
{rel_html}
                        <li><a href="{cat_file}">More {esc(cat)} articles</a></li>
                    </ul>
''' if related else ''
    body = '\n'.join('                    ' + ln for ln in spec['body_html'].strip().splitlines())
    return f'''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="google-adsense-account" content="ca-pub-3582391366443366">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{esc(t_full)}</title>
    <meta name="description" content="{esc(spec['description'])}">
    <meta name="keywords" content="{esc(spec['keywords'])}">
    <meta name="author" content="Healthume Editorial Team">
    <meta name="robots" content="index,follow,max-image-preview:large,max-snippet:-1,max-video-preview:-1">
    <link rel="canonical" href="{url}">
    <meta property="og:type" content="article">
    <meta property="og:site_name" content="Healthume">
    <meta property="og:locale" content="en_US">
    <meta property="og:title" content="{esc(t_full)}">
    <meta property="og:description" content="{esc(spec['description'])}">
    <meta property="og:url" content="{url}">
    <meta property="og:image" content="{img_url}">
    <meta property="og:image:alt" content="{esc(spec['image_alt'])}">
    <meta property="article:published_time" content="{iso}">
    <meta property="article:modified_time" content="{iso}">
    <meta property="article:section" content="{esc(cat)}">
    <meta name="twitter:card" content="summary_large_image">
    <meta name="twitter:title" content="{esc(t_full)}">
    <meta name="twitter:description" content="{esc(spec['description'])}">
    <meta name="twitter:image" content="{img_url}">
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
    <link rel="stylesheet" href="../css/style.css">
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.0/css/all.min.css">
{ld_html}
    <script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-3582391366443366" crossorigin="anonymous"></script>
</head>
<body>
    <!-- ===== Healthume shared header ===== -->
    <!-- ===== /shared header ===== -->
    <span id="main-content" tabindex="-1"></span>
    <main class="py-5">
        <div class="container">
            <nav aria-label="breadcrumb" class="mb-4">
                <ol class="breadcrumb">
                    <li class="breadcrumb-item"><a href="../index.html">Home</a></li>
                    <li class="breadcrumb-item"><a href="index.html">Articles</a></li>
                    <li class="breadcrumb-item"><a href="{cat_file}">{esc(cat)}</a></li>
                    <li class="breadcrumb-item active" aria-current="page">{esc(spec['topic_label'])}</li>
                </ol>
            </nav>
            <article class="article-card p-4 p-lg-5">
                <header class="mb-4">
                    <span class="hero-kicker"><i class="fas fa-{esc(spec['icon'])}"></i> {esc(cat)}</span>
                    <h1 class="hero-title mt-3">{esc(title)}</h1>
                    <p class="hero-text">{esc(spec['dek'])}</p>
                    <p class="small text-muted">By Healthume Editorial Team · <time datetime="{iso}">{pretty}</time> · {read_min} min read</p>
                    <img src="../media/blog_images/{img}" class="img-fluid rounded-4 w-100" width="1200" height="675" alt="{esc(spec['image_alt'])}" fetchpriority="high">
                </header>
                <div class="tl-dr-box mb-4">
                    <strong>Quick summary</strong>
                    <p class="mb-0">{esc(spec['summary'])}</p>
                </div>
                <div class="content-body">
{body}
                    <div class="card sidebar-card p-4 my-4">
                        <h2 class="h5">Key takeaways</h2>
                        <ul class="mb-0">
{takeaways}
                        </ul>
                    </div>
                    <h2>Frequently asked questions</h2>
{faq}
{rel_block}                    <h2>Sources</h2>
                    <ul>
{sources}
                    </ul>
                    <p class="small text-muted"><strong>Health note:</strong> This article is for general education and does not diagnose, treat, or replace advice from a qualified healthcare professional. Individual needs vary; talk with your doctor or pharmacist before changing medicines, supplements, diet, or exercise, and seek urgent care for severe or sudden symptoms.</p>
                    <p class="small text-muted"><strong>How we wrote this:</strong> Healthume researched this topic using the sources listed above and drafted the article with AI assistance. It is written in our own words and reflects information available on {pretty}.</p>
                </div>
            </article>
        </div>
    </main>
    <!-- ===== Healthume shared footer ===== -->
    <!-- ===== /shared footer ===== -->
    <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/js/bootstrap.bundle.min.js"></script>
    <script src="../js/main.js"></script>
</body>
</html>
'''


# ---------- listing pages (index + category chains with overflow pagination) ----------

def grid_bounds(s, fname):
    """Return (start, end) of the inner content of the first article grid."""
    if fname == 'index.html':
        a = s.index('<!-- Article Grid -->')
        m = re.compile(r'<div class="row g-4">').search(s, a)
    else:
        main = s.find('</h1>')
        m = re.compile(r'<div class="row">').search(s, main if main != -1 else 0)
    if not m:
        die(f'grid not found in {fname}')
    i = m.end()
    depth = 1
    for t in re.finditer(r'<div\b|</div>', s[i:]):
        depth += 1 if t.group(0) == '<div' else -1
        if depth == 0:
            return i, i + t.start()
    die(f'unbalanced grid in {fname}')


def split_cards(inner):
    cards, depth, start = [], 0, None
    for t in re.finditer(r'<div\b|</div>', inner):
        if t.group(0) == '<div':
            if depth == 0:
                start = t.start()
            depth += 1
        else:
            depth -= 1
            if depth == 0:
                cards.append(inner[start:t.end()])
    return cards


def card_html(spec, img, cat_file, prefix):
    return f'''<div class="col-md-6 col-lg-4">
                    <div class="card h-100">
                        <img src="{prefix}media/blog_images/{img}" class="card-img-top" alt="{esc(spec['image_alt'])}" loading="lazy" width="1200" height="675">
                        <div class="card-body">
                            <span class="featured-badge">New</span>
                            <h2 class="card-title">{esc(spec['title'])}</h2>
                            <p class="card-text">{esc(spec['teaser'])}</p>
                            <div class="mt-auto d-flex gap-2 flex-wrap">
                                <a href="{spec['slug']}.html" class="btn btn-primary btn-sm">Read More</a>
                                <a href="{cat_file}" class="btn btn-secondary btn-sm">{esc(spec['category'])}</a>
                            </div>
                        </div>
                    </div>
                </div>'''


def chain_files(stem):
    files = [BLOG / f'{stem}.html']
    k = 2
    while (BLOG / f'{stem}-page-{k}.html').exists():
        files.append(BLOG / f'{stem}-page-{k}.html')
        k += 1
    return files


def pagination(stem, n, cur):
    name = lambda k: f'{stem}.html' if k == 1 else f'{stem}-page-{k}.html'
    li = []
    li.append(f'<li class="page-item"><a class="page-link" href="{name(cur - 1)}">Previous</a></li>' if cur > 1
              else '<li class="page-item disabled"><span class="page-link">Previous</span></li>')
    for k in range(1, n + 1):
        li.append(f'<li class="page-item active"><span class="page-link">{k}</span></li>' if k == cur
                  else f'<li class="page-item"><a class="page-link" href="{name(k)}">{k}</a></li>')
    li.append(f'<li class="page-item"><a class="page-link" href="{name(cur + 1)}">Next</a></li>' if cur < n
              else '<li class="page-item disabled"><span class="page-link">Next</span></li>')
    return '<nav aria-label="Page navigation" class="mt-5"><ul class="pagination justify-content-center">' + ''.join(li) + '</ul></nav>'


NAV_RE = re.compile(r'<nav aria-label="(?:Article pages|Page navigation)"[^>]*>\s*<ul class="pagination.*?</nav>', re.S)


def find_nav(s):
    for m in NAV_RE.finditer(s):
        if '?page=' not in m.group(0):
            return m
    return None


def insert_into_chain(stem, new_card):
    files = chain_files(stem)
    carry = new_card
    created = False
    k = 0
    while carry is not None:
        if k == len(files):  # need a new page: clone the last page with an empty grid
            src = files[-1].read_text(encoding='utf-8')
            a, b = grid_bounds(src, files[-1].name)
            newf = BLOG / f'{stem}-page-{k + 1}.html'
            s = src[:a] + '\n' + src[b:]
            s = s.replace(files[-1].name, newf.name) if files[-1].name != f'{stem}.html' else \
                re.sub(rf'(canonical" href="[^"]*?){stem}\.html', rf'\g<1>{newf.name}', s)
            s = re.sub(r'<title>(.*?)( - Page \d+)?</title>', rf'<title>\1 - Page {k + 1}</title>', s, count=1)
            newf.write_text(s, encoding='utf-8')
            files.append(newf)
            created = True
        f = files[k]
        s = f.read_text(encoding='utf-8')
        a, b = grid_bounds(s, f.name)
        cards = [carry] + split_cards(s[a:b])
        carry = cards.pop() if len(cards) > PER_PAGE else None
        indent = '\n                '
        s = s[:a] + indent + (indent + indent).join(c.strip() for c in cards) + '\n\n            ' + s[b:]
        f.write_text(s, encoding='utf-8')
        k += 1
    if created or len(files) > 1:
        n = len(files)
        for i, f in enumerate(files, 1):
            s = f.read_text(encoding='utf-8')
            nav = pagination(stem, n, i)
            m = find_nav(s)
            if m:
                s = s[:m.start()] + nav + s[m.end():]
            else:
                a, b = grid_bounds(s, f.name)
                s = s[:b] + '</div>\n            ' + nav + s[b + len('</div>'):]
            f.write_text(s, encoding='utf-8')


def fix_listing_meta(stem):
    """Give every page of a listing chain a unique title, a description and a self canonical."""
    names = {v: k for k, v in CATEGORIES.items()}
    label = 'All Articles' if stem == 'index' else f'{names[stem]} Articles'
    desc = ('Browse health and wellness articles on Healthume: nutrition, mental health, physical health, skincare and more.'
            if stem == 'index' else
            f'Browse {names.get(stem, "")} articles on Healthume: practical, evidence-informed health and wellness guides.')
    for k, f in enumerate(chain_files(stem), 1):
        s = f.read_text(encoding='utf-8')
        title = label + (f' - Page {k}' if k > 1 else '') + ' | Healthume'
        url = f'{BASE}blog/{f.name}'
        s = re.sub(r'<title>.*?</title>', lambda _m: f'<title>{esc(title)}</title>', s, count=1, flags=re.S)
        d = desc + (f' Page {k}.' if k > 1 else '')
        if re.search(r'<meta name="description"[^>]*>', s):
            s = re.sub(r'<meta name="description"[^>]*>', lambda _m: f'<meta name="description" content="{esc(d)}">', s, count=1)
        else:
            s = s.replace('</title>', f'</title>\n    <meta name="description" content="{esc(d)}">', 1)
        if re.search(r'<link rel="canonical"[^>]*>', s):
            s = re.sub(r'<link rel="canonical"[^>]*>', lambda _m: f'<link rel="canonical" href="{url}">', s, count=1)
        else:
            s = s.replace('</title>', f'</title>\n    <link rel="canonical" href="{url}">', 1)
        f.write_text(s, encoding='utf-8')


def update_home(spec, img):
    f = ROOT / 'index.html'
    s = f.read_text(encoding='utf-8')
    a = s.find('<h2>Latest in wellness</h2>')
    if a == -1:
        print('note: home "Latest in wellness" section not found; skipped')
        return
    m = re.compile(r'<div class="row g-4">').search(s, a)
    i = m.end()
    depth, end = 1, None
    for t in re.finditer(r'<div\b|</div>', s[i:]):
        depth += 1 if t.group(0) == '<div' else -1
        if depth == 0:
            end = i + t.start()
            break
    cards = split_cards(s[i:end])
    new = f'''<div class="col-sm-6 col-lg-3">
                        <a href="blog/{spec['slug']}.html" class="story-card">
                            <div class="story-media"><img src="media/blog_images/{img}" alt="{esc(spec['image_alt'])}" loading="lazy" width="1200" height="675"></div>
                            <span class="story-cat">{esc(spec['topic_label'])}</span>
                            <h3 class="story-title">{esc(spec['title'])}</h3>
                            <p class="story-dek">{esc(spec['teaser'])}</p>
                        </a>
                    </div>'''
    cards = ([new] + cards)[:HOME_LATEST]
    ind = '\n                    '
    s = s[:i] + ind + ind.join(c.strip() for c in cards) + '\n                ' + s[end:]
    f.write_text(s, encoding='utf-8')


def update_search_db(spec, img, n_words):
    s, _ = load_db()
    preview = re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', spec['body_html'])).strip()[:200] + '...'
    entry = {
        "title": spec['title'], "slug": spec['slug'], "image": f"blog_images/{img}",
        "category_name": spec['category'], "content_preview": preview,
        "content": '<div class="container">' + spec['body_html'].strip() + '</div>',
    }
    block = json.dumps(entry, ensure_ascii=False, indent=2)
    block = '\n'.join('    ' + ln for ln in block.splitlines())
    s2, k = re.subn(r'"posts"\s*:\s*\[', lambda _m: '"posts": [\n' + block + ',', s, count=1)
    if k != 1:
        die('could not find posts array in js/search-db.js')
    json.loads(s2[s2.index('{'):s2.rindex('}') + 1])  # still valid
    (ROOT / 'js' / 'search-db.js').write_text(s2, encoding='utf-8')


def update_sitemap(new_url, today):
    f = ROOT / 'sitemap.xml'
    known = {}
    if f.exists():
        for loc, lm in re.findall(r'<loc>(.*?)</loc>\s*<lastmod>(.*?)</lastmod>', f.read_text(encoding='utf-8')):
            known[loc] = lm
    urls = []
    for p in sorted(ROOT.rglob('*.html')):
        rel = p.relative_to(ROOT).as_posix()
        if rel.startswith(('.', 'scripts/')) or rel in ('404.html', 'search.html'):
            continue
        if 'noindex' in p.read_text(encoding='utf-8')[:3000]:
            continue
        loc = BASE if rel == 'index.html' else BASE + rel
        urls.append((loc, known.get(loc, today.isoformat())))
    urls = [(u, today.isoformat() if u in new_url else lm) for u, lm in urls]
    body = '\n'.join(f'  <url>\n    <loc>{esc(u)}</loc>\n    <lastmod>{lm}</lastmod>\n  </url>' for u, lm in urls)
    f.write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                 + body + '\n</urlset>\n', encoding='utf-8')
    r = ROOT / 'robots.txt'
    if not r.exists():
        r.write_text(f'User-agent: *\nAllow: /\n\nSitemap: {BASE}sitemap.xml\n', encoding='utf-8')


def main():
    args = sys.argv[1:]
    if args[:1] == ['--list']:
        arts = existing_articles()
        for slug, t in arts.items():
            print(f'{slug}\t{t}')
        return
    if not args:
        die(__doc__)
    spec = json.loads(pathlib.Path(args[0]).read_text(encoding='utf-8'))
    arts, n_words = validate(spec)
    if '--check' in args:
        print(f'OK: {n_words} words, {len(spec["sources"])} sources')
        return
    today = dt.datetime.now(dt.timezone(dt.timedelta(hours=-6))).date()  # site runs on US Central time
    if len(args) > 2 and args[1] == '--date':
        today = dt.date.fromisoformat(args[2])
    img = write_image(spec)
    (BLOG / f"{spec['slug']}.html").write_text(article_html(spec, img, arts, n_words, today), encoding='utf-8')
    cat_stem = CATEGORIES[spec['category']]
    insert_into_chain('index', card_html(spec, img, f'{cat_stem}.html', '../'))
    insert_into_chain(cat_stem, card_html(spec, img, f'{cat_stem}.html', '../'))
    fix_listing_meta('index')
    fix_listing_meta(cat_stem)
    update_home(spec, img)
    update_search_db(spec, img, n_words)
    changed = {f"{BASE}blog/{spec['slug']}.html", BASE, f'{BASE}blog/index.html', f'{BASE}blog/{cat_stem}.html'}
    subprocess.run([sys.executable, str(ROOT / 'scripts' / 'apply_layout.py'), str(ROOT)], check=True,
                   capture_output=True)
    update_sitemap(changed, today)
    print(f"Published blog/{spec['slug']}.html ({n_words} words, image {img})")


if __name__ == '__main__':
    main()
