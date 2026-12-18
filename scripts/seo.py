#!/usr/bin/env python3
"""Site-wide SEO pass for Healthume. Safe to run any number of times.

Usage:  python3 scripts/seo.py [site_root]
scripts/apply_layout.py runs it automatically at the end, so the daily post flow stays in sync.

For every HTML page it:
  * uses the canonical host https://www.healthume.com (the CNAME; the bare domain redirects there)
  * sets a "<page> | Healthume" title so the brand is always visible in results
  * keeps the page's own meta description, or writes one from the first real paragraph
  * writes one managed block of canonical, robots, Open Graph and Twitter tags
  * writes one JSON-LD @graph: Organization, WebSite (+SearchAction), WebPage, BreadcrumbList,
    and Article for articles/buying guides that do not already carry Article schema
  * lazy-loads every image except the first one in the page body, and fills empty alt text
  * marks search and 404 pages noindex, and rebuilds sitemap.xml / robots.txt
"""
import datetime as dt
import html
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else pathlib.Path(__file__).resolve().parent.parent)
BASE = 'https://www.healthume.com/'
BRAND = 'Healthume'
DEFAULT_IMG = 'media/blog_images/healthy-lifestyle-10-simple-tips.jpg'
ORG_DESC = ('Healthume (healthume.com) is an independent health and wellness website that brings research and '
            'guidance from trusted health organizations and peer-reviewed studies together in one place. Every '
            'article on nutrition, weight, sleep, heart and mental health and skincare links its sources. Healthume '
            'also offers free health calculators and product buying guides.')

CATS = {
    'category-mental-health': 'Mental Health',
    'category-nutrition-diet': 'Nutrition & Diet',
    'category-physical-health': 'Physical Health',
    'category-skin-beauty': 'Skin & Beauty',
    'category-supplements': 'Supplements',
    'category-fitness-equipment': 'Fitness Equipment',
    'category-personal-care': 'Personal Care',
    'category-health-monitoring-devices': 'Health Monitoring Devices',
    'category-natural-organic-products': 'Natural & Organic Products',
}
BLOG_CATS = ('category-mental-health', 'category-nutrition-diet', 'category-physical-health', 'category-skin-beauty')

DESCS = {
    'index.html': 'Health research from the CDC, NIH, WHO and peer-reviewed studies, gathered in one place: clear, '
                  'cited guides on weight, sleep, heart health and nutrition.',
    'about.html': 'Healthume brings trusted health research together in one place, with every source linked. '
                  'Learn how we research, use AI, fix errors and are funded.',
    'how-we-research.html': 'How Healthume researches every article: we gather guidance from the CDC, NIH, WHO, NHS, '
                            'FDA and peer-reviewed studies in one place and link every source.',
    'contact.html': 'Contact Healthume: report an error, send feedback or topic ideas, or ask about advertising '
                    'and partnerships. Email support@healthume.com.',
    'search.html': 'Search Healthume for health articles, wellness guides, free calculators and product buying guides.',
    '404.html': 'This Healthume page could not be found. Browse our latest health articles, tools and guides instead.',
    'privacy-policy.html': 'Read the Healthume privacy policy: what data we collect, how cookies and analytics are used, '
                           'and how to contact us about your information.',
    'terms-of-service.html': 'Read the Healthume terms of service covering use of our health articles, tools, '
                             'affiliate links and the medical disclaimer.',
}
FORCE_DESC = {'index.html', 'about.html', 'contact.html', 'how-we-research.html', 'search.html', '404.html'}

NOINDEX = {'search.html', '404.html'}
# Affiliate product and shop listing pages are kept online for readers but out of search and the
# sitemap: thin affiliate pages hurt AdSense approval. Only substantial guides stay indexed.
SHOP_INDEXED = {'shop/skincare-routine-essentials.html'}
MANAGED_RE = re.compile(r'[ \t]*<!-- ===== Healthume SEO.*?<!-- ===== /SEO ===== -->[ \t]*\n?', re.S)
LD_RE = re.compile(r'[ \t]*<script type="application/ld\+json"[^>]*>(.*?)</script>[ \t]*\n?', re.S)
REGEN_TYPES = {'WebSite', 'Organization', 'BreadcrumbList', 'WebPage', 'CollectionPage', 'AboutPage', 'ContactPage'}

esc = lambda s: html.escape(s, quote=True)


def text(s):
    s = re.sub(r'<(script|style)[^>]*>.*?</\1>', ' ', s, flags=re.S)
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', s))).strip()


def clip(s, n=158):
    s = s.strip()
    if len(s) <= n:
        return s
    end = max(s.rfind('. ', 0, n), s.rfind('! ', 0, n), s.rfind('? ', 0, n))
    if end >= 100:
        return s[:end + 1]
    return s[:n - 1].rsplit(' ', 1)[0].rstrip(',;:-–— ') + '…'


def body_region(s):
    a = s.find('<!-- ===== /shared header ===== -->')
    a = a if a != -1 else s.find('<body')
    b = s.find('<!-- ===== Healthume shared footer ===== -->')
    return a, (b if b != -1 else len(s))


def kind_of(rel):
    parts = rel.split('/')
    name = parts[-1]
    if rel == 'index.html':
        return 'home'
    if name in NOINDEX:
        return 'utility'
    if parts[0] == 'blog':
        return 'blog-list' if name.startswith(('index', 'category-', 'page-')) else 'article'
    if parts[0] == 'shop':
        return 'shop-list' if name.startswith(('index', 'category-')) else 'guide'
    if parts[0] == 'tools':
        return 'tool'
    if name == 'about.html':
        return 'about'
    if name == 'contact.html':
        return 'contact'
    return 'page'


def url_of(rel):
    """Public URL of a page: no .html (GitHub Pages serves blog/foo.html at /blog/foo)."""
    if rel == 'index.html':
        return BASE
    if rel.endswith('/index.html'):
        return BASE + rel[:-len('index.html')]
    return BASE + (rel[:-5] if rel.endswith('.html') else rel)


def first_paragraph(s):
    a, b = body_region(s)
    for m in re.finditer(r'<p\b[^>]*>(.*?)</p>', s[a:b], re.S):
        t = text(m.group(1))
        if len(t) >= 90 and not t.lower().startswith(('published', 'by healthume', 'your privacy', 'we use cookies')):
            return t
    return ''


def parse_date(s):
    m = re.search(r'article:published_time" content="(\d{4}-\d{2}-\d{2})', s) \
        or re.search(r'"datePublished":\s*"(\d{4}-\d{2}-\d{2})', s) \
        or re.search(r'<time datetime="(\d{4}-\d{2}-\d{2})', s)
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


def page_image(s, rel):
    """Absolute URL of a raster image for social cards (SVG is not supported by most platforms)."""
    a, b = body_region(s)
    d = pathlib.PurePosixPath(rel).parent
    root = ROOT.resolve()
    for src in re.findall(r'<img[^>]+src="([^"]+)"', s[a:b]):
        if src.startswith(('http', 'data:')):
            continue
        p = (root / d / src.split('?')[0]).resolve()
        try:
            p.relative_to(root)
        except ValueError:
            continue
        if p.suffix.lower() == '.svg':
            for ext in ('.jpg', '.png'):
                if p.with_suffix(ext).exists():
                    return BASE + p.with_suffix(ext).relative_to(root).as_posix()
            continue
        if p.exists():
            return BASE + p.relative_to(root).as_posix()
    return BASE + DEFAULT_IMG


def category_of(s):
    a, b = body_region(s)
    m = re.search(r'href="(?:/?(?:\.\./)?(?:blog|shop)/)?(category-[a-z-]+?)(?:-page-\d+)?(?:\.html)?"', s[a:b])
    return m.group(1) if m else None


def h1_of(s):
    m = re.search(r'<h1[^>]*>(.*?)</h1>', s, re.S)
    return text(m.group(1)) if m else ''


def make_title(s, rel, kind):
    m = re.search(r'<title>(.*?)</title>', s, re.S)
    raw = html.unescape(re.sub(r'\s+', ' ', m.group(1)).strip()) if m else h1_of(s)
    if kind == 'home':
        return 'Healthume: Health & Wellness Guides and Free Health Tools'
    if rel == 'search.html':
        return 'Search Health Articles & Guides | Healthume'
    if rel == 'about.html':
        return 'About Healthume: Our Mission & Editorial Policy'
    if rel == 'contact.html':
        return 'Contact Healthume'
    base = re.sub(r'\s*[-|–]\s*healthume\s*$', '', raw, flags=re.I).strip()
    base = re.sub(r'\s*\(404\)', '', base).strip()
    return f'{base} | {BRAND}'


def crumbs(rel, kind, s, title):
    name = rel.split('/')[-1]
    stem = name[:-5]
    items = [('Home', BASE)]
    page_name = re.sub(r'\s*\|\s*Healthume$', '', title)
    if kind in ('article', 'blog-list'):
        items.append(('Articles', BASE + 'blog/'))
        cstem = re.sub(r'-page-\d+$', '', stem)
        if kind == 'article':
            c = category_of(s)
            if c in BLOG_CATS:
                items.append((CATS[c], BASE + f'blog/{c}'))
            items.append((h1_of(s) or page_name, url_of(rel)))
        elif cstem in CATS:
            items.append((CATS[cstem], BASE + f'blog/{cstem}'))
            items.append((page_name, url_of(rel)))
        else:
            items.append((page_name, url_of(rel)))
    elif kind in ('guide', 'shop-list'):
        items.append(('Shop', BASE + 'shop/'))
        if kind == 'guide':
            c = category_of(s)
            if c in CATS and c not in BLOG_CATS:
                items.append((CATS[c], BASE + f'shop/{c}'))
            items.append((h1_of(s) or page_name, url_of(rel)))
        elif stem != 'index':
            items.append((CATS.get(stem, page_name), url_of(rel)))
    else:
        items.append((h1_of(s) or page_name, url_of(rel)))
    out, seen = [], set()
    for n, u in items:
        if u in seen:
            continue
        seen.add(u)
        out.append({"@type": "ListItem", "position": len(out) + 1, "name": n, "item": u})
    return {"@type": "BreadcrumbList", "@id": url_of(rel) + '#breadcrumb', "itemListElement": out}


def process(f):
    rel = f.relative_to(ROOT).as_posix()
    if rel.startswith(('scripts/', '.', '_')):
        return None
    s = f.read_text(encoding='utf-8')
    if '</head>' not in s or 'name="healthume:redirect"' in s:  # verification files, redirect stubs
        return None
    orig = s
    kind = kind_of(rel)
    url = url_of(rel)

    # 1. canonical host everywhere (links, schema, og)
    s = re.sub(r'https?://(?:www\.)?healthume\.com', 'https://www.healthume.com', s)
    s = s.replace('"https://www.healthume.com/index.html"', '"https://www.healthume.com/"')

    # 2. title
    title = make_title(s, rel, kind)
    s = re.sub(r'<title>.*?</title>', lambda _m: f'<title>{esc(title)}</title>', s, count=1, flags=re.S)

    # 3. description: keep the page's own, else write one
    m = re.search(r'<meta name="description"\s+content="(.*?)"\s*/?>', s, re.S)
    desc = html.unescape(re.sub(r'\s+', ' ', m.group(1))).strip() if m else ''
    if rel in DESCS and (not desc or rel in FORCE_DESC):
        desc = DESCS[rel]
    if len(desc) < 70 or desc.endswith('…'):  # missing, too short, or an earlier auto-clip
        desc = clip(first_paragraph(s)) or desc or clip(f'{h1_of(s)}: practical, source-backed guidance from Healthume.')
    desc = re.sub(r'\bhealthume\b(?!\.com)', BRAND, desc)

    # 4. strip the tags we manage, then write one block right after <title>
    s = MANAGED_RE.sub('', s)
    s = re.sub(r'[ \t]*<meta name="description"\s+content=".*?"\s*/?>[ \t]*\n?', '', s, flags=re.S)
    s = re.sub(r'[ \t]*<meta name="robots"[^>]*>[ \t]*\n?', '', s)
    s = re.sub(r'[ \t]*<link rel="canonical"[^>]*>[ \t]*\n?', '', s)
    s = re.sub(r'[ \t]*<meta (?:property|name)="(?:og|twitter):[^"]*"\s+content="[^"]*"\s*/?>[ \t]*\n?', '', s)
    s = re.sub(r'[ \t]*<meta property="article:(?:published|modified)_time"[^>]*>[ \t]*\n?', '', s)
    s = re.sub(r'\n(?:[ \t]*\n){2,}', '\n\n', s)

    img = page_image(s, rel)
    img_alt = h1_of(s) or title
    date = parse_date(orig)
    mm = re.search(r'article:modified_time" content="(\d{4}-\d{2}-\d{2})', orig) \
        or re.search(r'"dateModified":\s*"(\d{4}-\d{2}-\d{2})', orig)
    modified = mm.group(1) if mm else date
    og_type = 'article' if kind in ('article', 'guide') else 'website'
    robots = 'noindex,follow' if kind == 'utility' or (rel.startswith('shop/') and rel not in SHOP_INDEXED) else 'index,follow,max-image-preview:large,max-snippet:-1,max-video-preview:-1'
    tags = [f'<meta name="description" content="{esc(desc)}">',
            f'<meta name="robots" content="{robots}">']
    if kind != 'utility':
        tags.append(f'<link rel="canonical" href="{url}">')
    tags += [f'<meta property="og:site_name" content="{BRAND}">',
             '<meta property="og:locale" content="en_US">',
             f'<meta property="og:type" content="{og_type}">',
             f'<meta property="og:title" content="{esc(title)}">',
             f'<meta property="og:description" content="{esc(desc)}">',
             f'<meta property="og:url" content="{url}">',
             f'<meta property="og:image" content="{img}">',
             f'<meta property="og:image:alt" content="{esc(img_alt)}">']
    if og_type == 'article' and date:
        tags += [f'<meta property="article:published_time" content="{date}">',
                 f'<meta property="article:modified_time" content="{modified}">']
    tags += ['<meta name="twitter:card" content="summary_large_image">',
             f'<meta name="twitter:title" content="{esc(title)}">',
             f'<meta name="twitter:description" content="{esc(desc)}">',
             f'<meta name="twitter:image" content="{img}">']
    block = '    <!-- ===== Healthume SEO (generated by scripts/seo.py) ===== -->\n' + \
            ''.join(f'    {t}\n' for t in tags) + '    <!-- ===== /SEO ===== -->\n'
    s = re.sub(r'<title>.*?</title>[ \t]*\n?', lambda m_: m_.group(0).rstrip('\n') + '\n' + block, s, count=1, flags=re.S)

    # 5. JSON-LD: regenerate the site graph + breadcrumb; keep page-specific schema (Article, FAQ, ...)
    has_article = False

    def keep(m_):
        nonlocal has_article
        if 'id="healthume-schema"' in m_.group(0):
            return ''
        try:
            data = json.loads(m_.group(1))
        except ValueError:
            return m_.group(0)
        t = data.get('@type') if isinstance(data, dict) else None
        if t in ('Article', 'BlogPosting', 'MedicalWebPage', 'NewsArticle'):
            has_article = True
        return '' if t in REGEN_TYPES else m_.group(0)
    s = LD_RE.sub(keep, s)

    org = {"@type": "Organization", "@id": BASE + '#organization', "name": BRAND,
           "alternateName": ["healthume.com", "Healthume.com"], "url": BASE,
           "logo": {"@type": "ImageObject", "url": BASE + 'media/logo.png'},
           "description": ORG_DESC, "email": "support@healthume.com",
           "publishingPrinciples": BASE + 'how-we-research'}
    site = {"@type": "WebSite", "@id": BASE + '#website', "name": BRAND,
            "alternateName": ["healthume.com", "Healthume.com"], "url": BASE, "inLanguage": "en",
            "publisher": {"@id": BASE + '#organization'},
            "potentialAction": {"@type": "SearchAction",
                                "target": {"@type": "EntryPoint", "urlTemplate": BASE + 'search?q={search_term_string}'},
                                "query-input": "required name=search_term_string"}}
    ptype = {'about': 'AboutPage', 'contact': 'ContactPage', 'blog-list': 'CollectionPage', 'shop-list': 'CollectionPage'}.get(kind, 'WebPage')
    page = {"@type": ptype, "@id": url + '#webpage', "url": url, "name": title, "description": desc,
            "isPartOf": {"@id": BASE + '#website'}, "inLanguage": "en",
            "primaryImageOfPage": {"@type": "ImageObject", "url": img}}
    if kind == 'home':
        page["about"] = {"@id": BASE + '#organization'}
    graph = [org, site]
    if kind != 'utility':
        graph.append(page)
    if kind not in ('home', 'utility'):
        bc = crumbs(rel, kind, s, title)
        page["breadcrumb"] = {"@id": bc["@id"]}
        graph.append(bc)
    if kind in ('article', 'guide') and not has_article:
        art = {"@type": "Article", "@id": url + '#article', "headline": (h1_of(s) or title)[:110],
               "description": desc, "image": [img], "inLanguage": "en",
               "author": {"@type": "Person", "name": "Marcus Gautam", "url": BASE + 'about'},
               "publisher": {"@id": BASE + '#organization'},
               "mainEntityOfPage": {"@id": url + '#webpage'}, "isPartOf": {"@id": BASE + '#website'}}
        if date:
            art["datePublished"] = date
            art["dateModified"] = modified
        c = category_of(s)
        if c in CATS:
            art["articleSection"] = CATS[c]
        graph.append(art)
    ld = json.dumps({"@context": "https://schema.org", "@graph": graph}, ensure_ascii=False, indent=1)
    ld_tag = '    <script type="application/ld+json" id="healthume-schema">\n' + ld.replace('</', '<\\/') + '\n    </script>\n'
    s = s.replace('</head>', ld_tag + '</head>', 1)

    # 6. images: lazy-load everything below the first body image; never leave alt empty
    a, _ = body_region(s)
    count = [0]

    def fix_img(m_):
        tag = m_.group(0)
        count[0] += 1
        if not re.search(r'\salt="[^"]+"', tag):
            src = re.search(r'src="([^"]+)"', tag)
            alt = pathlib.PurePosixPath(src.group(1)).stem if src else BRAND
            alt = re.sub(r'[-_]+', ' ', re.sub(r'(?i)[-_](removebg|preview|min)', '', alt)).strip().capitalize()
            tag = re.sub(r'\salt=""', '', tag).replace('<img', f'<img alt="{esc(alt)}"', 1)
        if count[0] == 1 and kind not in ('blog-list', 'shop-list'):
            return tag
        if 'loading=' not in tag and 'fetchpriority' not in tag:
            tag = tag.replace('<img', '<img loading="lazy"', 1)
        if 'decoding=' not in tag:
            tag = tag.replace('<img', '<img decoding="async"', 1)
        return tag
    s = s[:a] + re.sub(r'<img\b[^>]*>', fix_img, s[a:])

    if s != orig:
        f.write_text(s, encoding='utf-8')
        return rel
    return None


def update_sitemap():
    f = ROOT / 'sitemap.xml'
    known = {}
    if f.exists():
        for loc, lm in re.findall(r'<loc>(.*?)</loc>\s*<lastmod>(.*?)</lastmod>', f.read_text(encoding='utf-8')):
            known[re.sub(r'https?://(?:www\.)?healthume\.com/', BASE, loc)] = lm
    today = dt.date.today().isoformat()
    urls = []
    for p in sorted(ROOT.rglob('*.html')):
        rel = p.relative_to(ROOT).as_posix()
        if rel.startswith(('.', '_', 'scripts/')) or rel in NOINDEX:
            continue
        s = p.read_text(encoding='utf-8')
        if '</head>' not in s or 'noindex' in s.split('</head>')[0] or 'name="healthume:redirect"' in s:
            continue
        loc = url_of(rel)
        urls.append((loc, known.get(loc, today)))
    body = '\n'.join(f'  <url>\n    <loc>{esc(u)}</loc>\n    <lastmod>{lm}</lastmod>\n  </url>' for u, lm in urls)
    f.write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                 + body + '\n</urlset>\n', encoding='utf-8')
    (ROOT / 'robots.txt').write_text(f'User-agent: *\nAllow: /\n\nSitemap: {BASE}sitemap.xml\n', encoding='utf-8')


def main():
    changed = [r for r in (process(f) for f in sorted(ROOT.rglob('*.html'))) if r]
    update_sitemap()
    print(f'seo.py: updated {len(changed)} page(s)')


if __name__ == '__main__':
    main()
