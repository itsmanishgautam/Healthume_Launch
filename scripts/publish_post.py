#!/usr/bin/env python3
"""Publish and maintain Healthume blog articles from JSON specs.

Every article is generated from a spec stored in _content/articles/<slug>.json (Jekyll does not
serve folders that start with "_"). The HTML pages, listing pages, home "Latest" grid, search
index, RSS feed and sitemap are all rebuilt from those specs, so they never drift apart.

Usage (from the site root):
    python3 scripts/publish_post.py --list                    # existing titles/slugs (duplicate checks)
    python3 scripts/publish_post.py spec.json --check         # validate only, write nothing
    python3 scripts/publish_post.py spec.json                 # publish a NEW article (dated today)
    python3 scripts/publish_post.py spec.json --update        # rewrite an existing article; keeps its
                                                              #   publish date and sets "Updated" to today
    python3 scripts/publish_post.py --retire OLD --to NEW     # replace an article with a redirect to NEW
    python3 scripts/publish_post.py --rebuild                 # re-render every article + listings from specs
Add --date YYYY-MM-DD to any publish/update to override "today".

The spec is a JSON object:
{
  "title": "Article title (40-65 chars ideal)",
  "slug": "lowercase-hyphen-slug",
  "category": "Mental Health | Nutrition & Diet | Physical Health | Skin & Beauty",
  "topic_label": "Short topic tag shown on cards, e.g. Sleep",
  "description": "Meta description, 120-160 characters",
  "focus_keyword": "exact phrase people search",
  "keywords": "comma, separated, keywords",
  "dek": "One-sentence subtitle under the H1",
  "teaser": "1-2 sentence card teaser",
  "icon": "font awesome icon name without fa-, e.g. leaf",
  "image_alt": "Descriptive alt text for the featured image",
  "svg": "<svg ...>original illustration, viewBox 0 0 1200 675</svg>",   (optional with --update)
  "summary": "Quick summary paragraph (plain text)",
  "body_html": "<p>...</p><h2>...</h2>... (only p, h2, h3, ul, ol, li, strong, em, a, table, blockquote)",
  "takeaways": ["...", "..."],
  "faq": [{"q": "...", "a": "..."}],
  "sources": [{"title": "...", "url": "https://..."}],
  "related": ["existing-article-slug", "..."],
  "hub": "weight"            (optional: shows the hub banner; see HUBS)
}
"""
import datetime as dt
import html
import json
import math
import pathlib
import re
import shutil
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import citations  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
BLOG = ROOT / 'blog'
IMG = ROOT / 'media' / 'blog_images'
SPECS = ROOT / '_content' / 'articles'
RETIRED = ROOT / '_content' / 'retired.json'
BASE = 'https://www.healthume.com/'
PER_PAGE = 10
HOME_LATEST = 8
REDIRECT_MARK = '<meta name="healthume:redirect"'


def clean_rel(rel):
    """'index.html' -> '', 'blog/index.html' -> 'blog/', 'blog/foo.html' -> 'blog/foo' (site URLs never end in .html)."""
    if rel == 'index.html':
        return ''
    if rel.endswith('/index.html'):
        return rel[:-len('index.html')]
    return rel[:-5] if rel.endswith('.html') else rel

CATEGORIES = {
    'Mental Health': 'category-mental-health',
    'Nutrition & Diet': 'category-nutrition-diet',
    'Physical Health': 'category-physical-health',
    'Skin & Beauty': 'category-skin-beauty',
}
CAT_ICONS = {'Mental Health': 'brain', 'Nutrition & Diet': 'apple-alt', 'Physical Health': 'running',
             'Skin & Beauty': 'spa'}
HUBS = {
    'weight': ('Weight & Metabolic Health hub', '/weight-loss/',
               'Evidence-based guides on weight, calories, appetite, blood pressure and heart health, plus free calculators.'),
}
ALLOWED_TAGS = {'p', 'h2', 'h3', 'ul', 'ol', 'li', 'strong', 'em', 'a', 'table', 'thead', 'tbody',
                'tr', 'th', 'td', 'blockquote', 'br', 'div', 'span', 'caption', 'figure', 'figcaption', 'img'}
# Domains we count as authoritative for health claims (at least 2 sources must come from here).
AUTHORITATIVE = ('cdc.gov', 'nih.gov', 'medlineplus.gov', 'who.int', 'nhs.uk', 'mayoclinic.org',
                 'clevelandclinic.org', 'fda.gov', 'heart.org', 'aad.org', 'aao.org', 'diabetes.org',
                 'eatright.org', 'health.harvard.edu', 'hsph.harvard.edu', 'nice.org.uk', 'cochrane.org',
                 'cochranelibrary.com', 'acog.org', 'aap.org', 'healthychildren.org', 'hopkinsmedicine.org',
                 'nami.org', 'samhsa.gov', 'sleepfoundation.org', 'aasm.org', 'arthritis.org',
                 'crohnscolitisfoundation.org', 'hhs.gov', 'usda.gov', 'myplate.gov', 'dietaryguidelines.gov',
                 'efsa.europa.eu', 'nature.com', 'thelancet.com', 'bmj.com', 'jamanetwork.com', 'nejm.org',
                 'acc.org', 'nationalacademies.org', 'odphp.health.gov', 'health.gov', 'aafp.org',
                 'kidshealth.org', 'nimh.nih.gov', 'bhf.org.uk', 'hepatitis.va.gov', 'aasld.org',
                 'rheumatology.org', 'versusarthritis.org', 'eyes.org', 'nei.nih.gov', 'gastro.org')
BANNED_CLAIMS = re.compile(r'\b(miracle (?:cure|pill|food)|(?:proven|guaranteed) cure|detox(?:ify|ifies)? (?:your|the) body|'
                           r'guaranteed (?:weight|results)|melts? (?:belly )?fat|doctors hate)\b', re.I)

esc = lambda s: html.escape(s, quote=True)


def die(msg):
    sys.exit('ERROR: ' + msg)


def today_central():
    return dt.datetime.now(dt.timezone(dt.timedelta(hours=-6))).date()


def words(s):
    return len(re.sub(r'<[^>]+>', ' ', s).split())


def pretty(d):
    d = dt.date.fromisoformat(d) if isinstance(d, str) else d
    return d.strftime('%B %-d, %Y')


# ---------- spec store ----------

def load_specs():
    out = {}
    for f in sorted(SPECS.glob('*.json')):
        sp = json.loads(f.read_text(encoding='utf-8'))
        out[sp['slug']] = sp
    return out


def save_spec(sp):
    SPECS.mkdir(parents=True, exist_ok=True)
    keep = {k: v for k, v in sp.items() if k != 'svg'}
    (SPECS / f"{sp['slug']}.json").write_text(json.dumps(keep, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')


def retired():
    return json.loads(RETIRED.read_text(encoding='utf-8')) if RETIRED.exists() else {}


def existing_articles():
    """slug -> title for every live article page in blog/."""
    out = {}
    for f in sorted(BLOG.glob('*.html')):
        if f.stem.startswith(('index', 'category-', 'page-')):
            continue
        s = f.read_text(encoding='utf-8')
        if REDIRECT_MARK in s:
            continue
        m = re.search(r'<h1[^>]*>(.*?)</h1>', s, re.S)
        t = re.sub(r'<[^>]+>', '', m.group(1)).strip() if m else f.stem
        out[f.stem] = html.unescape(re.sub(r'\s+', ' ', t))
    return out


def legacy_published(slug):
    """Publish date of an article page that predates the spec store."""
    f = BLOG / f'{slug}.html'
    if not f.exists():
        return None
    s = f.read_text(encoding='utf-8')
    m = re.search(r'"datePublished":\s*"(\d{4}-\d{2}-\d{2})', s) or \
        re.search(r'article:published_time" content="(\d{4}-\d{2}-\d{2})', s)
    if m:
        return m.group(1)
    m = re.search(r'Published on\s+([A-Z][a-z]+\.? \d{1,2}, \d{4})', s)
    if m:
        for fmt in ('%B %d, %Y', '%b. %d, %Y', '%b %d, %Y'):
            try:
                return dt.datetime.strptime(m.group(1), fmt).date().isoformat()
            except ValueError:
                pass
    return None


# ---------- validation ----------

def validate(spec, update=False):
    req = ['title', 'slug', 'category', 'topic_label', 'description', 'keywords', 'dek', 'teaser',
           'icon', 'image_alt', 'summary', 'body_html', 'takeaways', 'faq', 'sources']
    if not update:
        req.append('svg')
    for k in req:
        if not spec.get(k):
            die(f'missing field: {k}')
    legacy_slug = update and (BLOG / f"{spec['slug']}.html").exists()
    if not legacy_slug and (not re.fullmatch(r'[a-z0-9]+(-[a-z0-9]+)*', spec['slug']) or len(spec['slug']) > 70):
        die('slug must be lowercase-hyphenated, at most 70 chars')
    if spec['category'] not in CATEGORIES:
        die('category must be one of: ' + ', '.join(CATEGORIES))
    arts = existing_articles()
    exists = spec['slug'] in arts or (BLOG / f"{spec['slug']}.html").exists()
    if update and not exists and spec['slug'] not in load_specs():
        die('--update: no existing article with this slug')
    if not update:
        if exists:
            die('slug already exists (use --update to rewrite an existing article)')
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
    for src in re.findall(r'<img[^>]*src="([^"]*)"', body):
        if not src.startswith('../media/'):
            die('body images must be local files under ../media/')
    if body.count('<h2') < 4:
        die('body_html needs at least 4 <h2> sections')
    n = words(body)
    total = n + words(' '.join([spec['summary']] + spec['takeaways'] + [f['q'] + ' ' + f['a'] for f in spec['faq']]))
    if not update and n < 1100:
        die(f'body_html has {n} words (want at least 1100)')
    if update and (n < 600 or total < 900):
        die(f'rewrite too thin: body {n} words (want 600+), article total {total} (want 900+)')
    full = ' '.join([spec['title'], spec['description'], spec['dek'], spec['summary'], body] +
                    spec['takeaways'] + [f['q'] + ' ' + f['a'] for f in spec['faq']])
    m = BANNED_CLAIMS.search(full)
    if m:
        die(f'remove hype/unsafe claim wording: "{m.group(0)}"')
    if re.search(r'[\U0001F300-\U0001FAFF☀-➿]', full):
        die('remove emoji from the article text')
    if len(spec['sources']) < 3:
        die('cite at least 3 sources')
    for s in spec['sources']:
        if not s.get('url', '').startswith('https://') or not s.get('title'):
            die('every source needs a title and an https url')
    auth = [s for s in spec['sources'] if re.sub(r'^https://([^/]+).*', r'\1', s['url']).lower().endswith(AUTHORITATIVE)]
    if len(auth) < 2:
        die('at least 2 sources must be authoritative (CDC, NIH/PubMed, MedlinePlus, WHO, NHS, Mayo Clinic, '
            'Cleveland Clinic, FDA, professional bodies or major journals)')
    if len(spec['faq']) < 3:
        die('include at least 3 FAQ entries')
    if len(spec['takeaways']) < 3:
        die('include at least 3 key takeaways')
    kw = spec.get('focus_keyword', '').strip().lower()
    if not kw:
        die('set focus_keyword (the exact phrase people search)')
    first_p = re.search(r'<p>(.*?)</p>', body, re.S)
    h2s = ' '.join(re.findall(r'<h2[^>]*>(.*?)</h2>', body, re.S)).lower()
    words_kw = [w.rstrip('s') for w in re.findall(r'[a-z0-9]+', kw) if len(w) > 3] or kw.split()
    has = lambda text: all(w in text.lower() for w in words_kw)
    for name, text in [('title', spec['title']), ('description', spec['description']),
                       ('first paragraph', first_p.group(1) if first_p else ''), ('an <h2>', h2s)]:
        if not has(text):
            die(f'focus keyword "{kw}" missing from {name}')
    if len(re.findall(r'href="(?!https?:)', body)) < 2:
        die('add at least 2 internal links in body_html')
    for r in spec.get('related', []):
        if r not in arts and r != spec['slug']:
            die(f'related slug not found: {r}')
    if spec.get('hub') and spec['hub'] not in HUBS:
        die('hub must be one of: ' + ', '.join(HUBS))
    if spec.get('svg'):
        svg = spec['svg'].strip()
        if not svg.startswith('<svg') or re.search(r'<script|\son\w+\s*=|href\s*=\s*["\']https?:|<image', svg, re.I):
            die('svg must be a self-contained <svg> with no scripts, event handlers, external refs or <image>')
    return arts, n


# ---------- images ----------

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


def legacy_image(slug):
    f = BLOG / f'{slug}.html'
    if f.exists():
        s = f.read_text(encoding='utf-8')
        a = s.find('/shared header')
        m = re.search(r'<img[^>]+src="\.\./media/blog_images/([^"]+)"', s[a:])
        if m:
            return m.group(1)
    return None


# ---------- article page ----------

def slugify(t):
    return re.sub(r'[^a-z0-9]+', '-', html.unescape(re.sub(r'<[^>]+>', '', t)).lower()).strip('-')[:60]


def add_heading_ids(body):
    toc, seen = [], set()

    def rep(m):
        attrs, inner = m.group(1), m.group(2)
        if 'id=' in attrs:
            hid = re.search(r'id="([^"]+)"', attrs).group(1)
        else:
            hid = slugify(inner) or 'section'
            while hid in seen:
                hid += '-2'
            attrs = f' id="{hid}"' + attrs
        seen.add(hid)
        toc.append((hid, re.sub(r'<[^>]+>', '', inner).strip()))
        return f'<h2{attrs}>{inner}</h2>'
    body = re.sub(r'<h2([^>]*)>(.*?)</h2>', rep, body, flags=re.S)
    return body, toc


def article_html(spec, specs):
    slug, title, cat = spec['slug'], spec['title'], spec['category']
    url = f'{BASE}blog/{slug}'
    img = spec['image']
    img_url = f'{BASE}media/blog_images/{img}'
    cat_file = '/blog/' + CATEGORIES[cat]
    n_words = words(spec['body_html'])
    read_min = max(3, round(n_words / 220))
    pub, upd = spec['published'], spec.get('updated') or spec['published']
    ld = [
        {"@context": "https://schema.org", "@type": "Article", "headline": title,
         "description": spec['description'], "image": [img_url], "datePublished": pub, "dateModified": upd,
         "articleSection": cat, "keywords": spec['keywords'], "wordCount": n_words, "inLanguage": "en",
         "author": {"@type": "Organization", "name": "Marcus Gautam",
                    "url": f"{BASE}about#editorial-team"},
         "publisher": {"@id": f"{BASE}#organization", "@type": "Organization", "name": "Healthume",
                       "logo": {"@type": "ImageObject", "url": f"{BASE}media/logo.png"}},
         "mainEntityOfPage": {"@type": "WebPage", "@id": url},
         "isAccessibleForFree": True,
         "citation": [s['url'] for s in spec['sources']]},
        {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
            {"@type": "Question", "name": f['q'], "acceptedAnswer": {"@type": "Answer", "text": f['a']}}
            for f in spec['faq']]},
    ]
    ld_html = '\n'.join(
        '    <script type="application/ld+json">\n    ' + json.dumps(x, ensure_ascii=False).replace('</', '<\\/') + '\n    </script>'
        for x in ld)
    t_full = f'{title} | Healthume'
    body, toc = add_heading_ids(spec['body_html'].strip())
    toc_html = '\n'.join(f'                            <li><a href="#{h}">{esc(t)}</a></li>' for h, t in toc)
    takeaways = '\n'.join(f'                            <li>{esc(t)}</li>' for t in spec['takeaways'])
    faq = '\n'.join(
        f'                    <details class="faq-item">\n                        <summary>{esc(f["q"])}</summary>\n'
        f'                        <p>{esc(f["a"])}</p>\n                    </details>' for f in spec['faq'])
    sources = '\n'.join(
        f'                        <li><a href="{esc(s["url"])}" target="_blank" rel="noopener">{esc(s["title"])}</a></li>'
        for s in spec['sources'])
    related = [r for r in dict.fromkeys(spec.get('related', [])) if r in specs and r != slug][:3]
    rel_cards = '\n'.join(
        f'''                        <a class="related-card" href="/blog/{r}">
                            <img src="../media/blog_images/{specs[r]['image']}" alt="" loading="lazy" decoding="async" width="1200" height="675">
                            <span class="story-cat">{esc(specs[r]['topic_label'])}</span>
                            <span class="related-title">{esc(specs[r]['title'])}</span>
                        </a>''' for r in related)
    rel_block = f'''                    <section class="related-reading" aria-labelledby="related-heading">
                        <h2 id="related-heading">Related reading on Healthume</h2>
                        <div class="related-grid">
{rel_cards}
                        </div>
                        <p class="mt-3 mb-0"><a href="{cat_file}">More {esc(cat)} articles &rarr;</a></p>
                    </section>
''' if related else ''
    hub = HUBS.get(spec.get('hub', ''))
    hub_html = f'''                <aside class="hub-banner mb-4" aria-label="Part of a guide">
                    <i class="fas fa-layer-group" aria-hidden="true"></i>
                    <div><strong>Part of our <a href="{hub[1]}">{esc(hub[0])}</a>.</strong> {esc(hub[2])}</div>
                </aside>
''' if hub else ''
    upd_html = (f' · Updated <time datetime="{upd}">{pretty(upd)}</time>' if upd != pub else '')
    meta = {k: spec[k] for k in ('slug', 'title', 'category', 'topic_label', 'teaser', 'image', 'image_alt',
                                 'published', 'icon')}
    meta['updated'] = upd
    body = '\n'.join('                    ' + ln for ln in body.splitlines())
    return f'''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="google-adsense-account" content="ca-pub-3582391366443366">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{esc(t_full)}</title>
    <meta name="description" content="{esc(spec['description'])}">
    <meta name="keywords" content="{esc(spec['keywords'])}">
    <meta name="author" content="Marcus Gautam">
    <meta property="article:published_time" content="{pub}">
    <meta property="article:modified_time" content="{upd}">
    <meta property="article:section" content="{esc(cat)}">
    <link rel="preconnect" href="https://cdn.jsdelivr.net" crossorigin>
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
    <link rel="stylesheet" href="../css/style.css">
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.0/css/all.min.css">
    <link rel="alternate" type="application/rss+xml" title="Healthume articles" href="{BASE}feed.xml">
{ld_html}
    <script type="application/json" id="healthume-article-meta">{json.dumps(meta, ensure_ascii=False).replace('</', '<\\/')}</script>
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
                    <li class="breadcrumb-item"><a href="/">Home</a></li>
                    <li class="breadcrumb-item"><a href="/blog/">Articles</a></li>
                    <li class="breadcrumb-item"><a href="{cat_file}">{esc(cat)}</a></li>
                    <li class="breadcrumb-item active" aria-current="page">{esc(spec['topic_label'])}</li>
                </ol>
            </nav>
            <article class="article-card p-4 p-lg-5">
                <header class="mb-4">
                    <span class="hero-kicker"><i class="fas fa-{esc(spec['icon'])}" aria-hidden="true"></i> {esc(cat)}</span>
                    <h1 class="hero-title mt-3">{esc(title)}</h1>
                    <p class="hero-text">{esc(spec['dek'])}</p>
                    <div class="article-byline">
                        <span class="byline-avatar" aria-hidden="true"><i class="fas fa-heartbeat"></i></span>
                        <div>
                            <div>By <a href="/about#editorial-team">Marcus Gautam</a></div>
                            <div class="small text-muted">Published <time datetime="{pub}">{pretty(pub)}</time>{upd_html} · {read_min} min read</div>
                        </div>
                        <a class="evidence-badge" href="#sources"><i class="fas fa-check-circle" aria-hidden="true"></i> {len(spec['sources'])} sources cited</a>
                    </div>
                    <img src="../media/blog_images/{img}" class="article-hero-img rounded-4 mt-3" width="1200" height="675" alt="{esc(spec['image_alt'])}" fetchpriority="high">
                </header>
{hub_html}                <div class="tl-dr-box mb-4">
                    <strong>Quick summary</strong>
                    <p class="mb-0">{esc(spec['summary'])}</p>
                </div>
{citations.article_box(spec)}                <nav class="article-toc mb-4" aria-label="In this article">
                    <details open>
                        <summary>In this article</summary>
                        <ol>
{toc_html}
                        </ol>
                    </details>
                </nav>
                <div class="content-body">
{body}
                    <div class="card sidebar-card p-4 my-4">
                        <h2 class="h5" id="key-takeaways">Key takeaways</h2>
                        <ul class="mb-0">
{takeaways}
                        </ul>
                    </div>
                    <h2 id="faq">Frequently asked questions</h2>
{faq}
{rel_block}                    <h2 id="sources">Sources</h2>
                    <ol class="source-list">
{sources}
                    </ol>
                    <div class="editorial-note">
                        <p><strong>Health note:</strong> This article is for general education and does not diagnose, treat, or replace advice from a qualified healthcare professional. Individual needs vary; talk with your doctor or pharmacist before changing medicines, supplements, diet, or exercise, and seek urgent care for severe or sudden symptoms.</p>
                        <p><strong>How we wrote this:</strong> Marcus Gautam researched this topic using the sources listed above and drafted it with AI assistance, then checked it against our <a href="/about#editorial-policy">editorial policy</a>. It has not been individually reviewed by a licensed clinician. Information is current as of {pretty(upd)}.</p>
                        <p class="mb-0"><strong>Spot an error?</strong> Email <a href="mailto:support@healthume.com?subject=Correction%3A%20{slug}">support@healthume.com</a> and we will review it. See our <a href="/about#corrections">corrections policy</a>.</p>
                    </div>
                </div>
            </article>
        </div>
    </main>
    <!-- ===== Healthume shared footer ===== -->
    <!-- ===== /shared footer ===== -->
    <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/js/bootstrap.bundle.min.js" defer></script>
    <script src="../js/main.js" defer></script>
</body>
</html>
'''


def redirect_html(old, target, title):
    url = f'{BASE}blog/{target}'
    return f'''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    {REDIRECT_MARK} content="{target}">
    <meta name="robots" content="noindex,follow">
    <title>Moved: {esc(title)}</title>
    <link rel="canonical" href="{url}">
    <meta http-equiv="refresh" content="0; url=/blog/{target}">
    <script>location.replace('/blog/{target}' + location.hash);</script>
</head>
<body>
    <p>This article has been replaced by <a href="/blog/{target}">{esc(title)}</a>.</p>
</body>
</html>
'''


# ---------- listing pages ----------

def card_html(sp, prefix, badge=None):
    cat_file = '/blog/' + CATEGORIES[sp['category']]
    b = f'\n                            <span class="featured-badge">{badge}</span>' if badge else ''
    return f'''<div class="col-md-6 col-lg-4">
                    <div class="card h-100">
                        <img src="{prefix}media/blog_images/{sp['image']}" class="card-img-top" alt="{esc(sp['image_alt'])}" loading="lazy" decoding="async" width="1200" height="675">
                        <div class="card-body">{b}
                            <h2 class="card-title"><a href="/blog/{sp['slug']}" class="stretched-link text-reset text-decoration-none">{esc(sp['title'])}</a></h2>
                            <p class="card-text">{esc(sp['teaser'])}</p>
                            <p class="card-meta small text-muted mb-0">{esc(sp['category'])} · {'Updated' if sp.get('updated', sp['published']) != sp['published'] else 'Published'} <time datetime="{sp.get('updated') or sp['published']}">{pretty(sp.get('updated') or sp['published'])}</time></p>
                        </div>
                    </div>
                </div>'''


def grid_bounds(s, fname):
    """Return (start, end) of the inner content of the first article grid."""
    a = s.find('<!-- Article Grid -->')
    if a == -1:
        die(f'"<!-- Article Grid -->" marker not found in {fname}')
    m = re.compile(r'<div class="row g-4">').search(s, a)
    if not m:
        die(f'grid not found in {fname}')
    i = m.end()
    depth = 1
    for t in re.finditer(r'<div\b|</div>', s[i:]):
        depth += 1 if t.group(0) == '<div' else -1
        if depth == 0:
            return i, i + t.start()
    die(f'unbalanced grid in {fname}')


def page_file(stem, k):
    """File name of page k of a listing chain: index.html, page-2.html, category-x.html, category-x-page-2.html."""
    if k == 1:
        return f'{stem}.html'
    return f'page-{k}.html' if stem == 'index' else f'{stem}-page-{k}.html'


def page_url(stem, k):
    """Clean URL path of page k of a listing chain (no .html)."""
    return '/blog/' if (stem == 'index' and k == 1) else '/blog/' + page_file(stem, k)[:-5]


def chain_files(stem):
    files = [BLOG / page_file(stem, 1)]
    k = 2
    while (BLOG / page_file(stem, k)).exists():
        files.append(BLOG / page_file(stem, k))
        k += 1
    return files


def pagination(stem, n, cur):
    name = lambda k: page_url(stem, k)
    li = []
    li.append(f'<li class="page-item"><a class="page-link" href="{name(cur - 1)}">Previous</a></li>' if cur > 1
              else '<li class="page-item disabled"><span class="page-link">Previous</span></li>')
    for k in range(1, n + 1):
        li.append(f'<li class="page-item active" aria-current="page"><span class="page-link">{k}</span></li>' if k == cur
                  else f'<li class="page-item"><a class="page-link" href="{name(k)}">{k}</a></li>')
    li.append(f'<li class="page-item"><a class="page-link" href="{name(cur + 1)}">Next</a></li>' if cur < n
              else '<li class="page-item disabled"><span class="page-link">Next</span></li>')
    return '<nav aria-label="Page navigation" class="mt-5"><ul class="pagination justify-content-center">' + ''.join(li) + '</ul></nav>'


NAV_RE = re.compile(r'[ \t]*<nav aria-label="(?:Article pages|Page navigation)"[^>]*>\s*<ul class="pagination.*?</nav>\n?', re.S)


def listing_redirect(stem, target_name):
    return f'''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    {REDIRECT_MARK} content="{target_name}">
    <meta name="robots" content="noindex,follow">
    <title>Healthume articles</title>
    <link rel="canonical" href="{BASE}{target_name.lstrip('/')}">
    <meta http-equiv="refresh" content="0; url={target_name}">
    <script>location.replace('{target_name}' + location.hash);</script>
</head>
<body><p><a href="{target_name}">Browse Healthume articles</a></p></body>
</html>
'''


CAT_INTRO = {
    'index': ('newspaper', 'All Articles', 'Health &amp; Wellness Articles',
              'Source-backed guides on nutrition, weight, heart health, sleep, mental health and skincare, written for real life and updated as the evidence changes.'),
    'category-mental-health': ('brain', 'Mental Health', 'Mental Health Articles',
              'Practical, evidence-based guides on stress, mindfulness, mood, family wellbeing and where to find support.'),
    'category-nutrition-diet': ('apple-alt', 'Nutrition &amp; Diet', 'Nutrition &amp; Diet Articles',
              'What to eat, how much and why: calories, hunger, gut health, superfoods, hydration and supplements, explained with sources.'),
    'category-physical-health': ('running', 'Physical Health', 'Physical Health Articles',
              'Weight, heart health, blood pressure, sleep, fitness and common conditions, explained clearly with links to the research.'),
    'category-skin-beauty': ('spa', 'Skin &amp; Beauty', 'Skin &amp; Beauty Articles',
              'Dermatology-informed skincare: building a routine, choosing actives and protecting your skin.'),
}
HERO_RE = re.compile(r'<!-- Page header -->.*?<!-- Article Grid -->', re.S)
ALERT_RE = re.compile(r'[ \t]*<!-- Alert -->\s*<div id="health-alert".*?</div>\n?', re.S)


def listing_hero(stem, k):
    icon, kicker, h1, text = CAT_INTRO[stem]
    btns = ''.join(
        f'\n                            <a href="{page_url(f, 1)}" class="btn btn-sm {"btn-primary" if f == stem else "btn-outline-primary"}"'
        f'{" aria-current=\"page\"" if f == stem else ""}>{lbl}</a>'
        for f, lbl in [('index', 'All'), ('category-mental-health', 'Mental Health'), ('category-nutrition-diet', 'Nutrition'),
                       ('category-physical-health', 'Physical'), ('category-skin-beauty', 'Skin &amp; Beauty')])
    page = f' <span class="text-muted fs-5">(page {k})</span>' if k > 1 else ''
    return f'''<!-- Page header -->
            <div class="hero-panel mb-4">
                <div class="row align-items-center g-4">
                    <div class="col-lg-8">
                        <span class="hero-kicker"><i class="fas fa-{icon}" aria-hidden="true"></i> {kicker}</span>
                        <h1 class="hero-title">{h1}{page}</h1>
                        <p class="hero-text">{text}</p>
                        <p class="small mb-0"><a href="/weight-loss/"><i class="fas fa-layer-group" aria-hidden="true"></i> Explore our Weight &amp; Metabolic Health hub</a></p>
                    </div>
                    <div class="col-lg-4">
                        <form action="/search" method="GET" role="search">
                            <label class="visually-hidden" for="articles-search">Search articles</label>
                            <div class="input-group">
                                <input id="articles-search" type="search" name="q" class="form-control" placeholder="Search articles...">
                                <button class="btn btn-primary" type="submit" aria-label="Search"><i class="fas fa-search" aria-hidden="true"></i></button>
                            </div>
                        </form>
                        <div class="d-flex flex-wrap gap-2 mt-3" aria-label="Filter by category">{btns}
                        </div>
                    </div>
                </div>
            </div>

            <!-- Article Grid -->'''


def rebuild_chain(stem, items):
    master = (BLOG / 'index.html').read_text(encoding='utf-8')
    master = ALERT_RE.sub('', master)
    pages = max(1, math.ceil(len(items) / PER_PAGE))
    for k in range(1, pages + 1):
        f = BLOG / page_file(stem, k)
        s = HERO_RE.sub(lambda _m: listing_hero(stem, k), master, count=1)
        s = NAV_RE.sub('', s)
        a, b = grid_bounds(s, 'index.html')
        chunk = items[(k - 1) * PER_PAGE:k * PER_PAGE]
        ind = '\n                '
        cards = ind.join(card_html(sp, '../', 'New' if (stem == 'index' and k == 1 and i == 0) else None)
                         for i, sp in enumerate(chunk))
        s = s[:a] + ind + cards + '\n            ' + s[b:]
        if pages > 1:
            a, b = grid_bounds(s, 'index.html')
            s = s[:b] + '</div>\n            ' + pagination(stem, pages, k) + s[b + len('</div>'):]
        f.write_text(s, encoding='utf-8')
    k = pages + 1
    while (BLOG / page_file(stem, k)).exists():
        (BLOG / page_file(stem, k)).write_text(listing_redirect(stem, page_url(stem, 1)), encoding='utf-8')
        k += 1


def fix_listing_meta(stem):
    """Give every page of a listing chain a unique title, a description and a self canonical."""
    names = {v: k for k, v in CATEGORIES.items()}
    label = 'All Health Articles' if stem == 'index' else f'{names[stem]} Articles'
    desc = ('Browse source-backed health and wellness articles on Healthume: nutrition, weight, heart health, sleep, '
            'mental health and skincare.' if stem == 'index' else
            f'Browse {names.get(stem, "")} articles on Healthume: practical, source-backed health and wellness guides.')
    for k, f in enumerate(chain_files(stem), 1):
        s = f.read_text(encoding='utf-8')
        if REDIRECT_MARK in s:
            continue
        title = label + (f' - Page {k}' if k > 1 else '') + ' | Healthume'
        url = BASE + page_url(stem, k).lstrip('/')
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


def update_home(items):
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
    cards = [f'''<div class="col-sm-6 col-lg-3">
                        <a href="/blog/{sp['slug']}" class="story-card">
                            <div class="story-media"><img src="media/blog_images/{sp['image']}" alt="{esc(sp['image_alt'])}" loading="lazy" decoding="async" width="1200" height="675"></div>
                            <span class="story-cat">{esc(sp['topic_label'])}</span>
                            <h3 class="story-title">{esc(sp['title'])}</h3>
                            <p class="story-dek">{esc(sp['teaser'])}</p>
                        </a>
                    </div>''' for sp in items[:HOME_LATEST]]
    ind = '\n                    '
    s = s[:i] + ind + ind.join(cards) + '\n                ' + s[end:]
    f.write_text(s, encoding='utf-8')


def sync_titles(specs):
    """Keep hand-curated links on the home page in step with article titles."""
    f = ROOT / 'index.html'
    s = f.read_text(encoding='utf-8')
    for slug, sp in specs.items():
        pat = re.compile(r'(<a href="/?blog/' + re.escape(slug) + r'(?:\.html)?"[^>]*>(?:(?!</a>).)*?<h[1-3] class="story-title">)(.*?)(</h[1-3]>)', re.S)
        s = pat.sub(lambda m: m.group(1) + esc(sp['title']) + m.group(3), s)
    f.write_text(s, encoding='utf-8')


def update_search_db(items):
    p = ROOT / 'js' / 'search-db.js'
    s = p.read_text(encoding='utf-8')
    db = json.loads(s[s.index('{'):s.rindex('}') + 1])
    db['posts'] = [{
        "title": sp['title'], "slug": sp['slug'], "image": f"blog_images/{sp['image']}",
        "category_name": sp['category'], "content_preview": sp['teaser'],
        "content": re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', sp['summary'] + ' ' + sp['body_html'])).strip(),
    } for sp in items]
    p.write_text('const searchDatabase = ' + json.dumps(db, ensure_ascii=False, indent=2) + ';\n', encoding='utf-8')


def update_feed(items):
    now = dt.datetime.now(dt.timezone.utc).strftime('%a, %d %b %Y %H:%M:%S +0000')
    rows = []
    for sp in items[:30]:
        d = dt.datetime.combine(dt.date.fromisoformat(sp['published']), dt.time(12), dt.timezone.utc)
        u = f"{BASE}blog/{sp['slug']}"
        rows.append(f'''  <item>
    <title>{esc(sp['title'])}</title>
    <link>{u}</link>
    <guid isPermaLink="true">{u}</guid>
    <pubDate>{d.strftime('%a, %d %b %Y %H:%M:%S +0000')}</pubDate>
    <category>{esc(sp['category'])}</category>
    <description>{esc(sp['description'])}</description>
  </item>''')
    (ROOT / 'feed.xml').write_text(f'''<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">
<channel>
  <title>Healthume</title>
  <link>{BASE}</link>
  <atom:link href="{BASE}feed.xml" rel="self" type="application/rss+xml"/>
  <description>Source-backed health and wellness articles from Healthume.</description>
  <language>en</language>
  <lastBuildDate>{now}</lastBuildDate>
{chr(10).join(rows)}
</channel>
</rss>
''', encoding='utf-8')


def update_sitemap(specs):
    """Write lastmod for articles from their spec dates; scripts/seo.py keeps these and adds the rest."""
    f = ROOT / 'sitemap.xml'
    known = {}
    if f.exists():
        for loc, lm in re.findall(r'<loc>(.*?)</loc>\s*<lastmod>(.*?)</lastmod>', f.read_text(encoding='utf-8')):
            known[re.sub(r'https?://(?:www\.)?healthume\.com/', BASE, loc)] = lm
    for sp in specs.values():
        known[f"{BASE}blog/{sp['slug']}"] = sp.get('updated') or sp['published']
    urls = []
    for p in sorted(ROOT.rglob('*.html')):
        rel = p.relative_to(ROOT).as_posix()
        if rel.startswith(('.', '_', 'scripts/')) or rel in ('404.html', 'search.html'):
            continue
        head = p.read_text(encoding='utf-8').split('</head>')[0]
        if 'noindex' in head:
            continue
        if REDIRECT_MARK in head:
            continue
        loc = BASE + clean_rel(rel)
        urls.append((loc, known.get(loc, today_central().isoformat())))
    body = '\n'.join(f'  <url>\n    <loc>{esc(u)}</loc>\n    <lastmod>{lm}</lastmod>\n  </url>' for u, lm in urls)
    f.write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                 + body + '\n</urlset>\n', encoding='utf-8')


# ---------- topic hub ----------

HUB_PLAN = [
    ('Understand how weight works', 'Start with the basics of energy balance and why the body resists weight loss.',
     ['the-science-of-weight-gain-and-loss', 'calorie-the-proven-and-ultimate-weight-loss-factor']),
    ('Build habits that last', 'Practical, research-backed changes to what, when and how you eat and move.',
     ['25-effective-ways-to-lose-weight', 'how-to-manage-calorie-intake-and-hunger', 'intermittent-fasting-a-beginners-guide-to-a-health',
      'ultimate-fruits-for-weight-loss-top-10-fat-burnin', 'how-to-lose-belly-fat-a-complete-guide']),
    ('Protect your heart and metabolism', 'Excess weight raises blood pressure, strains the heart and disturbs sleep. Know the risks and the numbers.',
     ['how-to-maintain-healthy-blood-pressure', 'healthy-heart-happy-life-simple-tips-that-save-liv',
      'understanding-congestive-heart-failure-causes-symp', 'sleep-apnea-the-silent-nighttime-threat', 'case-study-sleep-apnea']),
    ('When lifestyle is not enough', 'Medical treatment for obesity is effective and nothing to be ashamed of.',
     ['ozempic-for-weight-loss']),
]


def build_hub(specs):
    d = ROOT / 'weight-loss'
    d.mkdir(exist_ok=True)
    hub = [sp for sp in specs.values() if sp.get('hub') == 'weight']
    planned = {x for _, _, xs in HUB_PLAN for x in xs}
    extra = sorted([sp['slug'] for sp in hub if sp['slug'] not in planned],
                   key=lambda x: specs[x]['published'], reverse=True)
    plan = HUB_PLAN + ([('Latest in weight and metabolic health', 'New guides added to this hub.', extra)] if extra else [])

    def card(sp):
        return f'''<div class="col-md-6 col-lg-4">
                        <a class="related-card h-100" href="/blog/{sp['slug']}">
                            <img src="../media/blog_images/{sp['image']}" alt="" loading="lazy" decoding="async" width="1200" height="675">
                            <span class="story-cat">{esc(sp['topic_label'])}</span>
                            <span class="related-title">{esc(sp['title'])}</span>
                            <span class="d-block px-3 pb-3 small text-muted">{esc(sp['teaser'])}</span>
                        </a>
                    </div>'''
    sections = []
    for i, (h, intro, slugs) in enumerate(plan, 1):
        cards = '\n                    '.join(card(specs[x]) for x in slugs if x in specs)
        if not cards:
            continue
        sections.append(f'''            <section class="hub-section" aria-labelledby="step-{i}">
                <h2 id="step-{i}"><span class="text-primary">{i}.</span> {esc(h)}</h2>
                <p class="text-muted">{esc(intro)}</p>
                <div class="row g-3">
                    {cards}
                </div>
            </section>''')
    n = len(hub)
    newest = max((sp.get('updated') or sp['published']) for sp in hub) if hub else today_central().isoformat()
    html_out = f'''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="google-adsense-account" content="ca-pub-3582391366443366">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Weight &amp; Metabolic Health: Evidence-Based Guide | Healthume</title>
    <meta name="description" content="Healthume's evidence-based hub for weight loss and metabolic health: how weight works, habits that last, blood pressure, heart and sleep, GLP-1 medicines and free calculators.">
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
    <link rel="stylesheet" href="../css/style.css">
    <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.5.0/css/all.min.css">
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
                    <li class="breadcrumb-item"><a href="/">Home</a></li>
                    <li class="breadcrumb-item active" aria-current="page">Weight &amp; Metabolic Health</li>
                </ol>
            </nav>
            <header class="hub-hero">
                <span class="hero-kicker"><i class="fas fa-layer-group" aria-hidden="true"></i> Topic hub</span>
                <h1 class="hero-title mt-3">Weight &amp; Metabolic Health</h1>
                <p class="hero-text">A step-by-step, source-backed guide to managing your weight and protecting your heart, blood pressure and sleep. {n} in-depth guides, each with cited sources and a clear "when to see a doctor" section.</p>
                <p class="small text-muted mb-0">By <a href="/about#editorial-team">Marcus Gautam</a> · Last updated <time datetime="{newest}">{pretty(newest)}</time></p>
            </header>

            <section class="hub-section" aria-labelledby="key-facts">
                <h2 id="key-facts">The short version</h2>
                <div class="row g-4">
                    <div class="col-lg-7 content-body">
                        <p>Body weight is regulated by a powerful biological system, which is why lasting change rarely comes from willpower alone. The approaches with the best evidence are a modest calorie deficit built on protein, vegetables and fiber; daily movement plus strength training; enough sleep; and steady tracking. For people with obesity, medicines and surgery are effective medical treatments.</p>
                        <ul>
                            <li>Losing about <strong>0.5 to 1 kg (1 to 2 lb) a week</strong> is a realistic target for most adults.</li>
                            <li>Losing just <strong>5% of your body weight</strong> can improve blood pressure, blood sugar and cholesterol.</li>
                            <li>A <strong>waist more than half your height</strong> signals higher metabolic risk, even at a "normal" BMI.</li>
                            <li>Loud snoring with daytime tiredness may be <strong>sleep apnea</strong>, which is linked with weight and blood pressure.</li>
                        </ul>
                    </div>
                    <div class="col-lg-5 hub-tools">
                        <div class="card p-4 mb-3">
                            <h3 class="h5"><i class="fas fa-calculator text-primary" aria-hidden="true"></i> BMI calculator</h3>
                            <p class="small text-muted">Check where your weight sits relative to your height.</p>
                            <a class="btn btn-primary btn-sm align-self-start" href="/tools/bmi-calculator">Calculate my BMI</a>
                        </div>
                        <div class="card p-4">
                            <h3 class="h5"><i class="fas fa-fire text-primary" aria-hidden="true"></i> Daily calorie calculator</h3>
                            <p class="small text-muted">Estimate how many calories you use, and a sensible target for weight loss.</p>
                            <a class="btn btn-primary btn-sm align-self-start" href="/tools/calorie-calculator">Estimate my calories</a>
                        </div>
                    </div>
                </div>
            </section>

{chr(10).join(sections)}

            <aside class="editorial-note mt-5">
                <p class="mb-0"><strong>Health note:</strong> These guides are for general education and do not replace advice from a qualified healthcare professional. Talk to a doctor before starting a weight-loss plan if you have a medical condition, take regular medicines, are pregnant, or have a history of eating disorders. Read how we research and write in our <a href="/about#editorial-policy">editorial policy</a>.</p>
            </aside>
        </div>
    </main>
    <!-- ===== Healthume shared footer ===== -->
    <!-- ===== /shared footer ===== -->
    <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/js/bootstrap.bundle.min.js" defer></script>
    <script src="../js/main.js" defer></script>
</body>
</html>
'''
    (d / 'index.html').write_text(html_out, encoding='utf-8')


def rebuild(render_articles=False):
    specs = load_specs()
    for sp in specs.values():
        if render_articles:
            (BLOG / f"{sp['slug']}.html").write_text(article_html(sp, specs), encoding='utf-8')
    live = existing_articles()
    missing = sorted(set(live) - set(specs))
    if missing:
        print('note: articles without a spec are left out of listings:', ', '.join(missing))
    items = sorted(specs.values(), key=lambda sp: (sp['published'], sp.get('hub') == 'weight', sp['title']), reverse=True)
    rebuild_chain('index', items)
    fix_listing_meta('index')
    for cat, stem in CATEGORIES.items():
        rebuild_chain(stem, [sp for sp in items if sp['category'] == cat])
        fix_listing_meta(stem)
    update_home(items)
    sync_titles(specs)
    build_hub(specs)
    update_search_db(items)
    update_feed(items)
    citations.update_pages(ROOT, specs)
    update_sitemap(specs)
    subprocess.run([sys.executable, str(ROOT / 'scripts' / 'apply_layout.py'), str(ROOT)], check=True,
                   capture_output=True)
    return specs


def main():
    args = sys.argv[1:]
    if args[:1] == ['--list']:
        for slug, t in existing_articles().items():
            print(f'{slug}\t{t}')
        return
    if args[:1] == ['--rebuild']:
        specs = rebuild(render_articles=True)
        print(f'Rebuilt {len(specs)} articles, listings, home, search, feed and sitemap')
        return
    if args[:1] == ['--retire']:
        if len(args) != 4 or args[2] != '--to':
            die('usage: --retire OLD_SLUG --to NEW_SLUG')
        old, new = args[1], args[3]
        specs = load_specs()
        if new not in specs:
            die(f'target {new} has no spec')
        (BLOG / f'{old}.html').write_text(redirect_html(old, new, specs[new]['title']), encoding='utf-8')
        (SPECS / f'{old}.json').unlink(missing_ok=True)
        r = retired()
        r[old] = new
        RETIRED.write_text(json.dumps(r, indent=1, sort_keys=True) + '\n', encoding='utf-8')
        for sp in specs.values():
            if old in sp.get('related', []):
                sp['related'] = [new if x == old else x for x in sp['related']]
                save_spec(sp)
        rebuild(render_articles=True)
        print(f'Retired blog/{old}.html -> {new}.html')
        return
    if not args:
        die(__doc__)
    spec = json.loads(pathlib.Path(args[0]).read_text(encoding='utf-8'))
    update = '--update' in args
    arts, n_words = validate(spec, update)
    if '--check' in args:
        print(f'OK: {n_words} words, {len(spec["sources"])} sources')
        return
    today = today_central()
    if '--date' in args:
        today = dt.date.fromisoformat(args[args.index('--date') + 1])
    specs = load_specs()
    old = specs.get(spec['slug'], {})
    if update:
        spec['published'] = old.get('published') or legacy_published(spec['slug']) or today.isoformat()
        spec['updated'] = today.isoformat()
        spec['image'] = write_image(spec) if spec.get('svg') else (old.get('image') or legacy_image(spec['slug']))
        if not spec['image']:
            die('no existing image found; include an svg')
    else:
        spec['published'] = spec['updated'] = today.isoformat()
        spec['image'] = write_image(spec)
    save_spec(spec)
    specs = load_specs()
    (BLOG / f"{spec['slug']}.html").write_text(article_html(specs[spec['slug']], specs), encoding='utf-8')
    if '--no-rebuild' in args:  # batch mode: run --rebuild once at the end
        print(f"Saved spec for {spec['slug']}")
        return
    rebuild()
    print(f"{'Updated' if update else 'Published'} blog/{spec['slug']}.html ({n_words} words, image {spec['image']})")


if __name__ == '__main__':
    main()
