import re, sys, pathlib

ROOT = pathlib.Path(sys.argv[1])

def header(p):
    return f'''<!-- ===== Healthume shared header (same on every page; paths use "{p or './'}") ===== -->
    <a class="skip-link" href="#main-content">Skip to main content</a>
    <header class="site-header sticky-top">
        <nav class="navbar navbar-expand-lg" aria-label="Main navigation">
            <div class="container">
                <a class="navbar-brand" href="/" aria-label="Healthume home">
                    <span class="brand-mark" aria-hidden="true"><i class="fas fa-heartbeat"></i></span>
                    <span class="brand-name">health<b>ume</b></span>
                </a>
                <button class="navbar-toggler" type="button" data-bs-toggle="collapse" data-bs-target="#navbarNav"
                    aria-controls="navbarNav" aria-expanded="false" aria-label="Toggle navigation">
                    <i class="fas fa-bars"></i>
                </button>

                <div class="collapse navbar-collapse" id="navbarNav">
                    <ul class="navbar-nav me-auto mb-2 mb-lg-0">
                        <li class="nav-item dropdown">
                            <a class="nav-link dropdown-toggle" href="#" id="blogCategoryDropdown" role="button"
                                data-bs-toggle="dropdown" aria-expanded="false">Health Topics</a>
                            <div class="dropdown-menu mega-menu" aria-labelledby="blogCategoryDropdown">
                                <div class="mega-cols">
                                    <div>
                                        <h6 class="dropdown-header">Categories</h6>
                                        <a class="dropdown-item" href="/blog/category-mental-health"><i class="fas fa-brain"></i> Mental Health</a>
                                        <a class="dropdown-item" href="/blog/category-nutrition-diet"><i class="fas fa-apple-alt"></i> Nutrition &amp; Diet</a>
                                        <a class="dropdown-item" href="/blog/category-physical-health"><i class="fas fa-running"></i> Physical Health</a>
                                        <a class="dropdown-item" href="/blog/category-skin-beauty"><i class="fas fa-spa"></i> Skin &amp; Beauty</a>
                                    </div>
                                    <div>
                                        <h6 class="dropdown-header">Popular</h6>
                                        <a class="dropdown-item" href="/weight-loss/"><i class="fas fa-weight"></i> Weight Loss Hub</a>
                                        <a class="dropdown-item" href="/blog/the-importance-of-sleep-why-you-cant-afford-to-ign"><i class="fas fa-moon"></i> Sleep</a>
                                        <a class="dropdown-item" href="/blog/healthy-heart-happy-life-simple-tips-that-save-liv"><i class="fas fa-heart"></i> Heart Health</a>
                                        <a class="dropdown-item" href="/blog/the-ultimate-guide-to-gut-health"><i class="fas fa-leaf"></i> Gut Health</a>
                                    </div>
                                </div>
                            </div>
                        </li>
                        <li class="nav-item"><a class="nav-link" href="/weight-loss/">Weight Loss</a></li>
                        <li class="nav-item"><a class="nav-link" href="/blog/">Articles</a></li>
                        <li class="nav-item dropdown">
                            <a class="nav-link dropdown-toggle" href="#" id="toolsDropdown" role="button"
                                data-bs-toggle="dropdown" aria-expanded="false">Tools</a>
                            <ul class="dropdown-menu" aria-labelledby="toolsDropdown">
                                <li><a class="dropdown-item" href="/tools/bmi-calculator"><i class="fas fa-calculator"></i> BMI Calculator</a></li>
                                <li><a class="dropdown-item" href="/tools/calorie-calculator"><i class="fas fa-fire"></i> Daily Calorie Calculator</a></li>
                            </ul>
                        </li>
                        <li class="nav-item"><a class="nav-link" href="/about">About</a></li>
                    </ul>

                    <form class="d-flex search-form" action="/search" method="GET" role="search">
                        <label class="visually-hidden" for="site-search">Search Healthume</label>
                        <input id="site-search" class="form-control" type="search" name="q"
                            placeholder="Search health topics..." aria-label="Search">
                        <button class="btn btn-search" type="submit" aria-label="Search"><i class="fas fa-search"></i></button>
                    </form>
                    <a class="btn btn-primary btn-sm btn-subscribe ms-lg-3" href="#newsletter">Follow</a>
                </div>
            </div>
        </nav>
        <div class="topic-strip d-none d-md-block">
            <div class="container">
                <ul>
                    <li><span class="topic-label">Trending</span></li>
                    <li><a href="/blog/ozempic-for-weight-loss">GLP-1 Medicines</a></li>
                    <li><a href="/blog/category-mental-health">Mental Health</a></li>
                    <li><a href="/blog/category-nutrition-diet">Nutrition</a></li>
                    <li><a href="/blog/category-physical-health">Fitness &amp; Body</a></li>
                    <li><a href="/blog/category-skin-beauty">Skin Care</a></li>
                    <li><a href="/blog/intermittent-fasting-a-beginners-guide-to-a-health">Intermittent Fasting</a></li>
                    <li><a href="/blog/how-to-maintain-healthy-blood-pressure">Blood Pressure</a></li>
                    <li><a href="/blog/sleep-apnea-the-silent-nighttime-threat">Sleep Apnea</a></li>
                    <li><a href="/tools/bmi-calculator">BMI Calculator</a></li>
                </ul>
            </div>
        </div>
    </header>
    <!-- ===== /shared header ===== -->'''

def footer(p):
    return f'''<!-- ===== Healthume shared footer ===== -->
    <footer class="site-footer">
        <div class="container">
            <section class="footer-newsletter" id="newsletter" aria-labelledby="newsletter-heading">
                <div>
                    <h2 id="newsletter-heading">Follow new Healthume articles</h2>
                    <p>Get every new source-backed guide in your feed reader, or start with our most useful tools and guides.</p>
                </div>
                <div class="d-flex flex-wrap gap-2 align-items-center">
                    <a class="btn btn-warning rss-cta" href="{p}feed.xml"><i class="fas fa-rss" aria-hidden="true"></i> RSS feed</a>
                    <a class="btn btn-outline-light" href="/weight-loss/">Weight loss hub</a>
                    <a class="btn btn-outline-light" href="/tools/bmi-calculator">BMI calculator</a>
                </div>
            </section>

            <div class="row g-4">
                <div class="col-lg-4">
                    <a class="footer-brand" href="/">
                        <span class="brand-mark" aria-hidden="true"><i class="fas fa-heartbeat"></i></span>healthume
                    </a>
                    <p class="footer-disclaimer">Healthume brings research from trusted health organizations and
                        peer-reviewed studies together in one place, with every source cited.
                        Our content is for general education only and is not a substitute for professional medical
                        advice, diagnosis, or treatment.</p>
                </div>
                <div class="col-6 col-md-3 col-lg-2">
                    <h3 class="footer-title">Health Topics</h3>
                    <ul class="footer-links">
                        <li><a href="/blog/category-mental-health">Mental Health</a></li>
                        <li><a href="/blog/category-nutrition-diet">Nutrition &amp; Diet</a></li>
                        <li><a href="/blog/category-physical-health">Physical Health</a></li>
                        <li><a href="/blog/category-skin-beauty">Skin &amp; Beauty</a></li>
                        <li><a href="/weight-loss/">Weight &amp; Metabolic Health</a></li>
                        <li><a href="/blog/">All Articles</a></li>
                    </ul>
                </div>
                <div class="col-6 col-md-3 col-lg-2">
                    <h3 class="footer-title">Tools</h3>
                    <ul class="footer-links">
                        <li><a href="/tools/bmi-calculator">BMI Calculator</a></li>
                        <li><a href="/tools/calorie-calculator">Calorie Calculator</a></li>
                        <li><a href="/search">Search</a></li>
                    </ul>
                </div>
                <div class="col-6 col-md-3 col-lg-2">
                    <h3 class="footer-title">Guides</h3>
                    <ul class="footer-links">
                        <li><a href="/weight-loss/">Weight Loss Hub</a></li>
                        <li><a href="/blog/case-study-sleep-apnea">Sleep Apnea Case Study</a></li>
                        <li><a href="/shop/skincare-routine-essentials">Skincare Routine Guide</a></li>
                    </ul>
                </div>
                <div class="col-6 col-md-3 col-lg-2">
                    <h3 class="footer-title">About</h3>
                    <ul class="footer-links">
                        <li><a href="/about">About Healthume</a></li>
                        <li><a href="/about#editorial-policy">Editorial Policy</a></li>
                        <li><a href="/how-we-research">How We Research</a></li>
                        <li><a href="/about#funding">Advertising &amp; Affiliates</a></li>
                        <li><a href="/contact">Contact Us</a></li>
                        <li><a href="/privacy-policy">Privacy Policy</a></li>
                        <li><a href="/terms-of-service">Terms of Service</a></li>
                    </ul>
                </div>
            </div>

            <p class="footer-ai-note small mb-0 mt-3">Some content on Healthume is created with the help of AI tools and is for informational purposes only, not medical advice.</p>

            <div class="footer-bottom">
                <span>&copy; 2026 Healthume. All rights reserved.</span>
                <nav aria-label="Legal">
                    <a href="/privacy-policy">Privacy Policy</a>
                    <a href="/terms-of-service">Terms of Service</a>
                </nav>
            </div>
        </div>
    </footer>
    <!-- ===== /shared footer ===== -->'''

# Already-converted pages: replace between markers
H_RE = re.compile(r'<!-- ===== Healthume shared header.*?<!-- ===== /shared header ===== -->', re.S)
F_RE = re.compile(r'<!-- ===== Healthume shared footer ===== -->.*?<!-- ===== /shared footer ===== -->', re.S)

# Google Tag Manager (GTM-T7CNVJX9): in <head> and noscript fallback after <body>, on every page
GTM_HEAD = """    <!-- Google Tag Manager -->
    <script>(function(w,d,s,l,i){w[l]=w[l]||[];w[l].push({'gtm.start':
    new Date().getTime(),event:'gtm.js'});var f=d.getElementsByTagName(s)[0],
    j=d.createElement(s),dl=l!='dataLayer'?'&l='+l:'';j.async=true;j.src=
    'https://www.googletagmanager.com/gtm.js?id='+i+dl;f.parentNode.insertBefore(j,f);
    })(window,document,'script','dataLayer','GTM-T7CNVJX9');</script>
    <!-- End Google Tag Manager -->
"""
GTM_BODY = """    <!-- Google Tag Manager (noscript) -->
    <noscript><iframe src="https://www.googletagmanager.com/ns.html?id=GTM-T7CNVJX9" height="0" width="0" style="display:none;visibility:hidden"></iframe></noscript>
    <!-- End Google Tag Manager (noscript) -->
"""


def add_gtm(s):
    if 'GTM-T7CNVJX9' not in s.split('</head>')[0]:
        m = re.search(r'<meta charset[^>]*>[ \t]*\n', s) or re.search(r'<head[^>]*>[ \t]*\n?', s)
        if m:
            s = s[:m.end()] + ('' if s[m.end() - 1] == '\n' else '\n') + GTM_HEAD + s[m.end():]
    if 'ns.html?id=GTM-T7CNVJX9' not in s:
        m = re.search(r'<body[^>]*>', s)
        if m:
            s = s[:m.end()] + '\n' + GTM_BODY + s[m.end():]
    return s


# Favicons (site root): same mark as the header logo
ICONS_HEAD = """    <link rel="icon" href="/favicon.ico" sizes="48x48">
    <link rel="icon" href="/favicon.svg" type="image/svg+xml">
    <link rel="icon" href="/favicon-96x96.png" type="image/png" sizes="96x96">
    <link rel="apple-touch-icon" href="/apple-touch-icon.png">
    <link rel="manifest" href="/site.webmanifest">
    <meta name="theme-color" content="#2445c8">
"""


def add_icons(s):
    if 'href="/site.webmanifest"' in s:
        return s
    s = re.sub(r'[ \t]*<link rel="(?:shortcut )?icon"[^>]*>\n?', '', s)
    m = re.search(r'<!-- End Google Tag Manager -->[ \t]*\n', s) or re.search(r'<meta charset[^>]*>[ \t]*\n', s)
    if m:
        s = s[:m.end()] + ICONS_HEAD + s[m.end():]
    return s


FONTS_URL = 'https://fonts.googleapis.com/css2?family=Inter:ital,wght@0,400;0,500;0,600;0,700;0,800;0,900;1,400&family=Source+Serif+4:opsz,wght@8..60,400;8..60,600;8..60,700&display=swap'
FONTS_HEAD = ('    <link rel="preconnect" href="https://fonts.googleapis.com">\n'
              '    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\n'
              f'    <link rel="stylesheet" href="{FONTS_URL}">\n')


def add_fonts(s):
    """Load the site fonts from <head> (faster than an @import inside style.css)."""
    if FONTS_URL in s:
        return s
    s = re.sub(r'[ \t]*<link[^>]+fonts\.googleapis\.com/css2[^>]*>[ \t]*\n?', '', s)
    m = re.search(r'[ \t]*<link[^>]+(?:bootstrap(?:\.min)?\.css|css/style\.css)[^>]*>', s)
    if m:
        s = s[:m.start()] + FONTS_HEAD + s[m.start():]
    return s


CSS_VERSION = '20261212a'  # bump when css/style.css changes so browsers fetch the new file


def css_version(s):
    return re.sub(r'(href="(?:/|(?:\.\./)*)css/style\.css)(?:\?v=[^"]*)?"', rf'\1?v={CSS_VERSION}"', s)


# Pages that must not carry the AdSense auto-ads script: near-empty utility pages and the
# affiliate product pages, which are also noindexed by scripts/seo.py (see SHOP_INDEXED there).
# AdSense policy: no ad code on pages with little or no original content.
SHOP_INDEXED = {'shop/skincare-routine-essentials.html'}
ADSENSE_RE = re.compile(r'[ \t]*<script async src="https://pagead2\.googlesyndication\.com/pagead/js/adsbygoogle\.js[^"]*"\s*crossorigin="anonymous">\s*</script>[ \t]*\n?')


def ad_free(rel):
    r = rel.as_posix()
    return r in ('404.html', 'search.html') or (r.startswith('shop/') and r not in SHOP_INDEXED)


report = []
for f in sorted(ROOT.rglob('*.html')):
    rel = f.relative_to(ROOT)
    p = '../' * (len(rel.parts) - 1)
    s = f.read_text(encoding='utf-8')
    if rel.parts[0].startswith(('_', '.')) or 'name="healthume:redirect"' in s:
        continue  # spec store and redirect stubs
    orig = s
    notes = []

    if ad_free(rel):
        s = ADSENSE_RE.sub('', s)
    s = add_gtm(s)
    s = add_icons(s)
    s = add_fonts(s)
    s = css_version(s)

    # Header
    if H_RE.search(s):
        s = H_RE.sub(lambda m: header(p), s, count=1)
    else:
        body = re.search(r'<body[^>]*>', s)
        b_end = body.end()
        n = s.find('<nav class="navbar', b_end)
        if n != -1:
            h = s.find('<header', b_end)
            start = h if (h != -1 and h < n) else n
            end = s.find('</nav>', n) + len('</nav>')
            s = s[:start] + header(p) + s[end:]
        else:
            placeholder = '<!-- Keep the shared topbar, navbar, health alert, and footer blocks from an existing blog article here. -->'
            if placeholder in s:
                s = s.replace(placeholder, header(p))
            else:
                s = s[:b_end] + '\n    ' + header(p) + s[b_end:]
            notes.append('header inserted')
    # skip-link target right after header (+ alert)
    if 'id="main-content"' not in s:
        s = s.replace('<!-- ===== /shared header ===== -->', '<!-- ===== /shared header ===== -->\n    <span id="main-content" tabindex="-1"></span>', 1)

    # Footer
    if F_RE.search(s):
        s = F_RE.sub(lambda m: footer(p), s, count=1)
    else:
        m = re.search(r'<footer[\s\S]*?</footer>(\s*</footer>)*', s)
        if m:
            s = s[:m.start()] + footer(p) + s[m.end():]
        else:
            placeholder = '<!-- Paste the standard footer block from an existing blog article here. -->'
            if placeholder in s:
                s = s.replace(placeholder, footer(p))
            else:
                s = s.replace('</body>', '    ' + footer(p) + '\n</body>')
            notes.append('footer inserted')

    # main.js on every page
    if 'js/main.js' not in s:
        bs = re.search(r'<script src="https://cdn\.jsdelivr\.net/npm/bootstrap@5\.3\.0/dist/js/bootstrap\.bundle\.min\.js"></script>', s)
        tag = f'<script src="{p}js/main.js"></script>'
        if bs:
            s = s[:bs.end()] + '\n    ' + tag + s[bs.end():]
        else:
            s = s.replace('</body>', '    ' + tag + '\n</body>')
        notes.append('main.js added')

    if s != orig:
        f.write_text(s, encoding='utf-8')
    report.append(f'{rel}: {", ".join(notes) or "ok"}')
print('\n'.join(report))

# Affiliate tags, rel=sponsored and shop disclosures
import subprocess  # noqa: E402
subprocess.run([sys.executable, str(pathlib.Path(__file__).resolve().parent / 'affiliate.py')], check=True)

# SEO pass (titles, meta, canonicals, social tags, schema, lazy images, sitemap) on every page
import subprocess  # noqa: E402
subprocess.run([sys.executable, str(pathlib.Path(__file__).resolve().parent / 'seo.py'), str(ROOT)], check=True)

# Clean URLs (no .html anywhere): links, canonicals, schema, feed, sitemap, search index, redirects for moved pages
subprocess.run([sys.executable, str(pathlib.Path(__file__).resolve().parent / 'clean_urls.py'), str(ROOT)], check=True)
