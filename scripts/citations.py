"""Source and citation stats for Healthume, built from the article specs in _content/articles/.

Healthume's strength is that every article brings together research and guidance from many trusted health
organizations and journals in one place, with every source linked. This module turns the real sources listed
in the specs into:
  * a "How this article is sourced" box on each article (article_box)
  * the "Trusted research, gathered in one place" band on the home page
  * the stats block on the About page
  * the whole /how-we-research page
so the numbers are always true and update with every new post (publish_post.py calls update_pages()).

Honesty rules (do not break them when editing): no organization logos; never say or imply that these
organizations wrote, reviewed, endorsed or partner with Healthume; never claim medical review or credentials.
"""
import html
import re

esc = lambda s: html.escape(s, quote=True)

# (key, full name, short name, what we use it for, domain suffixes). First match wins, so specific first.
GROUPS = [
    ('pubmed', 'Peer-reviewed studies indexed in PubMed (U.S. National Library of Medicine)', 'peer-reviewed studies',
     'Original research and reviews, found through the NLM\'s PubMed and PubMed Central databases.',
     ('pubmed.ncbi.nlm.nih.gov', 'pmc.ncbi.nlm.nih.gov', 'ncbi.nlm.nih.gov')),
    ('medlineplus', 'MedlinePlus (U.S. National Library of Medicine)', 'MedlinePlus',
     'Plain-language medical encyclopedia and health topic pages.', ('medlineplus.gov',)),
    ('nih', 'U.S. National Institutes of Health (NIH) institutes', 'NIH',
     'Fact sheets and research summaries from NIH institutes such as NHLBI, NIDDK, NIMH, NCCIH and the Office of '
     'Dietary Supplements.', ('nih.gov',)),
    ('cdc', 'U.S. Centers for Disease Control and Prevention (CDC)', 'CDC',
     'Public health guidance, prevention advice and national statistics.', ('cdc.gov',)),
    ('who', 'World Health Organization (WHO)', 'WHO', 'Global health guidelines and fact sheets.', ('who.int',)),
    ('nhs', 'NHS (UK National Health Service)', 'NHS', 'Patient guidance on symptoms, conditions and treatments.',
     ('nhs.uk',)),
    ('fda', 'U.S. Food and Drug Administration (FDA)', 'FDA',
     'Medicine approvals, safety communications and product guidance.', ('fda.gov',)),
    ('journals', 'Leading medical journals (NEJM, JAMA, BMJ, The Lancet and others)', 'medical journals',
     'Published clinical trials and studies.',
     ('nejm.org', 'jamanetwork.com', 'bmj.com', 'thelancet.com', 'onlinelibrary.wiley.com', 'ahajournals.org',
      'nature.com', 'academic.oup.com', 'sciencedirect.com', 'cell.com', 'diabetesjournals.org', 'springer.com',
      'frontiersin.org', 'mdpi.com', 'plos.org', 'annals.org')),
    ('aha', 'American Heart Association', 'American Heart Association',
     'Heart and blood pressure guidance and news on new cardiovascular research.', ('heart.org',)),
    ('mayo', 'Mayo Clinic', 'Mayo Clinic', 'Patient information on conditions and treatments.', ('mayoclinic.org',)),
    ('cleveland', 'Cleveland Clinic', 'Cleveland Clinic', 'Patient information on conditions and treatments.',
     ('clevelandclinic.org',)),
    ('hopkins', 'Johns Hopkins Medicine', 'Johns Hopkins Medicine', 'Patient information and research news.',
     ('hopkinsmedicine.org', 'jhu.edu')),
    ('harvard', 'Harvard T.H. Chan School of Public Health and Harvard Health Publishing', 'Harvard',
     'Nutrition and public health explainers.', ('hsph.harvard.edu', 'health.harvard.edu')),
    ('cochrane', 'Cochrane', 'Cochrane', 'Systematic reviews that pool the results of many studies.',
     ('cochrane.org', 'cochranelibrary.com')),
    ('usgov', 'U.S. Dietary Guidelines, USDA and HHS', 'U.S. Dietary Guidelines',
     'Official U.S. nutrition and physical activity guidelines and food data.',
     ('dietaryguidelines.gov', 'myplate.gov', 'usda.gov', 'hhs.gov', 'health.gov')),
    ('nice', 'NICE (UK National Institute for Health and Care Excellence)', 'NICE', 'UK clinical guidelines.',
     ('nice.org.uk',)),
    ('aad', 'American Academy of Dermatology', 'American Academy of Dermatology', 'Skin care and skin condition guidance.',
     ('aad.org',)),
    ('aao', 'American Academy of Ophthalmology', 'American Academy of Ophthalmology', 'Eye health guidance.',
     ('aao.org',)),
    ('aasm', 'American Academy of Sleep Medicine', 'American Academy of Sleep Medicine', 'Sleep health guidance.',
     ('aasm.org', 'sleepeducation.org')),
    ('ada', 'American Diabetes Association', 'American Diabetes Association', 'Diabetes guidance.', ('diabetes.org',)),
    ('specialty', 'Other professional medical bodies and patient organizations', 'professional medical bodies',
     'For example the American Academy of Pediatrics, ACOG, the Arthritis Foundation, the Crohn\'s & Colitis '
     'Foundation, the British Heart Foundation and the 988 Suicide & Crisis Lifeline.',
     ('aap.org', 'healthychildren.org', 'acog.org', 'arthritis.org', 'crohnscolitisfoundation.org', 'bhf.org.uk',
      '988lifeline.org', 'nami.org', 'samhsa.gov', 'eatright.org', 'kidshealth.org', 'hss.edu', 'ki.se')),
]
BY_KEY = {g[0]: g for g in GROUPS}
THE = {'cdc', 'who', 'nhs', 'fda', 'nih', 'aha', 'aad', 'aao', 'aasm', 'ada', 'usgov'}
GENERIC = {'pubmed', 'journals', 'specialty'}


def domain(url):
    return re.sub(r'^https?://(?:www\.)?', '', url).split('/')[0].lower()


def org_of(url):
    d = domain(url)
    for key, *_rest, suffixes in GROUPS:
        if any(d == s or d.endswith('.' + s) for s in suffixes):
            return key
    return None


def article_orgs(spec):
    """Recognized source groups of one article, in order of first citation, no repeats."""
    return list(dict.fromkeys(k for k in (org_of(s['url']) for s in spec.get('sources', [])) if k))


def stats(specs):
    specs = list(specs.values()) if isinstance(specs, dict) else list(specs)
    per = {}
    for sp in specs:
        for k in article_orgs(sp):
            per[k] = per.get(k, 0) + 1
    n_sources = sum(len(sp.get('sources', [])) for sp in specs)
    domains = {domain(s['url']) for sp in specs for s in sp.get('sources', [])}
    return {
        'articles': len(specs),
        'sources': n_sources,
        'cited': sum(1 for sp in specs if len(sp.get('sources', [])) >= 3),
        'domains': len(domains),
        'avg': round(n_sources / len(specs), 1) if specs else 0,
        'groups': sorted(per.items(), key=lambda kv: (-kv[1], [g[0] for g in GROUPS].index(kv[0]))),
    }


def _join(names):
    return names[0] if len(names) == 1 else ', '.join(names[:-1]) + ' and ' + names[-1]


DISCLAIM = ('Healthume is independent. We link to these organizations\' public research and guidance; they did not '
            'write, review or endorse Healthume, and we are not affiliated with them.')


def article_box(spec):
    n = len(spec['sources'])
    keys = article_orgs(spec)
    names = [('the ' if k in THE else '') + BY_KEY[k][2] for k in keys if k not in GENERIC][:3]
    if {'pubmed', 'journals'} & set(keys):
        names.append('peer-reviewed research')
    elif 'specialty' in keys or not names:
        names += ['professional medical bodies'] if 'specialty' in keys else []
    incl = f', including {_join(names)}' if names else ''
    return f'''                <aside class="sourcing-box mb-4" aria-label="How this article is sourced">
                    <i class="fas fa-book-medical" aria-hidden="true"></i>
                    <div>
                        <strong>{n} cited sources, gathered in one place.</strong>
                        This guide brings together {n} cited sources{esc(incl)}, summarized in plain language so you
                        do not have to read them all yourself. <a href="#sources">See every source</a> &middot;
                        <a href="/how-we-research">How we research</a>
                        <span class="sourcing-fine">These organizations did not write, review or endorse this article.</span>
                    </div>
                </aside>
'''


def _chips(st, n=10):
    return '\n'.join(
        f'                        <li><span>{esc(BY_KEY[k][2] if BY_KEY[k][2][0].isupper() else BY_KEY[k][2].capitalize())}</span>'
        f' <small>{c} articles</small></li>'
        for k, c in st['groups'][:n] if k != 'specialty')


def _numbers(st):
    pct = round(100 * st['cited'] / st['articles']) if st['articles'] else 0
    return f'''                    <ul class="trust-stats">
                        <li><b>{st['articles']}</b> in-depth articles</li>
                        <li><b>{st['sources']}</b> cited sources</li>
                        <li><b>{st['domains']}</b> different organizations, journals and publishers</li>
                        <li><b>{pct}%</b> of articles list their sources</li>
                    </ul>'''


def home_band(st):
    return f'''<!-- trust:home -->
        <section class="pt-5" aria-labelledby="trust-heading">
            <div class="container">
                <div class="trust-band">
                    <div class="trust-copy">
                        <span class="hero-kicker"><i class="fas fa-book-medical" aria-hidden="true"></i> Why Healthume</span>
                        <h2 id="trust-heading">Trusted health research, gathered in one place</h2>
                        <p>Good health information is spread across government agencies, medical journals and clinic
                            websites. Healthume reads them for you and brings the key findings together in one clear
                            guide, with every source linked at the end so you can check it yourself.</p>
                        <a class="btn-link-arrow" href="/how-we-research">How we research and cite <i class="fas fa-arrow-right" aria-hidden="true"></i></a>
                    </div>
                    <div class="trust-data">
{_numbers(st)}
                        <p class="trust-label">Most-cited sources across our articles</p>
                        <ul class="trust-chips">
{_chips(st, 8)}
                        </ul>
                        <p class="sourcing-fine mb-0">{esc(DISCLAIM)}</p>
                    </div>
                </div>
            </div>
        </section>
        <!-- /trust:home -->'''


def about_block(st):
    return f'''<!-- trust:about -->
                    <div class="trust-band trust-band-inline">
                        <div class="trust-data">
{_numbers(st)}
                            <p class="trust-label">Most-cited sources across our articles</p>
                            <ul class="trust-chips">
{_chips(st, 10)}
                            </ul>
                            <p class="sourcing-fine mb-0">{esc(DISCLAIM)} <a href="/how-we-research">Full list and method</a>.</p>
                        </div>
                    </div>
                    <!-- /trust:about -->'''


def research_page(st):
    rows = '\n'.join(
        f'                            <tr><th scope="row">{esc(BY_KEY[k][1])}</th><td>{esc(BY_KEY[k][3])}</td><td>{c}</td></tr>'
        for k, c in st['groups'])
    return f'''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="google-adsense-account" content="ca-pub-3582391366443366">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>How We Research: Trusted Sources in One Place | Healthume</title>
    <meta name="description" content="How Healthume researches every article: we bring together guidance from the CDC, NIH, WHO, NHS, FDA and peer-reviewed studies in one place, and link every source.">
    <link rel="preconnect" href="https://cdn.jsdelivr.net" crossorigin>
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css" rel="stylesheet">
    <link rel="stylesheet" href="css/style.css">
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
                    <li class="breadcrumb-item"><a href="/about">About</a></li>
                    <li class="breadcrumb-item active" aria-current="page">How we research</li>
                </ol>
            </nav>
            <article class="article-card p-4 p-lg-5">
                <header class="mb-4">
                    <span class="hero-kicker"><i class="fas fa-book-medical" aria-hidden="true"></i> Our sources</span>
                    <h1 class="hero-title mt-3">How Healthume researches and cites its articles</h1>
                    <p class="hero-text">Reliable health information is spread across government health agencies,
                        medical journals and clinic websites. Healthume brings it together: each article gathers what
                        trusted organizations and peer-reviewed research say about one question, explains it in plain
                        language, and links every source so you can check it yourself.</p>
                </header>
                <div class="content-body">
{_numbers(st)}
                    <p class="small text-muted">These figures are counted automatically from the sources listed on
                        our articles and update each time we publish.</p>

                    <h2 id="where">Where our information comes from</h2>
                    <p>This table lists the organizations and kinds of sources our articles cite, and how many articles
                        cite each one. Every article also links its sources individually at the end.</p>
                    <div class="table-responsive">
                        <table class="table source-table">
                            <thead><tr><th scope="col">Source</th><th scope="col">What we use it for</th><th scope="col">Articles</th></tr></thead>
                            <tbody>
{rows}
                            </tbody>
                        </table>
                    </div>

                    <h2 id="method">How an article is built</h2>
                    <ol>
                        <li><strong>One clear question.</strong> We pick a question people are asking, such as whether a
                            new study changes what you should do.</li>
                        <li><strong>At least three sources, two of them authoritative.</strong> Our publishing system
                            will not accept an article with fewer than three sources, or with fewer than two from public
                            health bodies, medical references, professional medical organizations or peer-reviewed
                            research.</li>
                        <li><strong>Our own words.</strong> We explain the findings in plain language and never copy
                            sentences from sources.</li>
                        <li><strong>Every number checked.</strong> Our rule is that each statistic, study detail and
                            guideline in an article must appear in one of its listed sources. We do not invent statistics, quotes,
                            studies or experts.</li>
                        <li><strong>Careful claims.</strong> We separate what research shows from what it only suggests,
                            give no medicine dosing advice, promise no cures, and say when to see a doctor.</li>
                        <li><strong>Sources on show.</strong> Every article ends with a numbered, linked list of its
                            sources, and shows when it was published and last updated.</li>
                    </ol>

                    <h2 id="limits">What this does and does not mean</h2>
                    <ul>
                        <li><strong>We summarize research; we do not do our own.</strong> The studies and guidance belong
                            to the organizations and researchers who produced them. Healthume's job is to find them,
                            compare them and explain them clearly.</li>
                        <li><strong>No endorsement.</strong> Citing an organization does not mean it endorses, reviewed
                            or partners with Healthume. We are independent and not affiliated with any of the
                            organizations listed here, and we do not use their logos.</li>
                        <li><strong>No individual medical review.</strong> Our articles are researched and drafted with
                            the help of AI tools and checked against their sources, but they are not currently reviewed
                            one by one by a licensed clinician. Each article says so.</li>
                        <li><strong>Not medical advice.</strong> Our articles are for general education. Talk with a
                            doctor or pharmacist about your own situation, and seek urgent care for severe or sudden
                            symptoms.</li>
                    </ul>

                    <h2 id="check">Check it yourself, and tell us if we got it wrong</h2>
                    <p>Every source is linked, so you can read the original. If you find an error, an outdated figure or
                        a source that does not support what we wrote, email
                        <a href="mailto:support@healthume.com">support@healthume.com</a> with the page link. See our
                        <a href="/about#editorial-policy">editorial policy</a> and
                        <a href="/about#corrections">corrections policy</a>.</p>
                    <p><a class="btn-link-arrow" href="/blog/">Browse all articles <i class="fas fa-arrow-right" aria-hidden="true"></i></a></p>
                </div>
            </article>
        </div>
    </main>
    <!-- ===== Healthume shared footer ===== -->
    <!-- ===== /shared footer ===== -->
    <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/js/bootstrap.bundle.min.js" defer></script>
    <script src="js/main.js" defer></script>
</body>
</html>
'''


def _swap(path, tag, block, anchor_after=None):
    s = path.read_text(encoding='utf-8')
    rx = re.compile(rf'<!-- trust:{tag} -->.*?<!-- /trust:{tag} -->', re.S)
    if rx.search(s):
        s = rx.sub(lambda m: block, s, count=1)
    elif anchor_after and anchor_after in s:
        i = s.index(anchor_after) + len(anchor_after)
        s = s[:i] + '\n\n        ' + block + s[i:]
    else:
        print(f'note: no trust:{tag} marker in {path.name}; skipped')
        return
    path.write_text(s, encoding='utf-8')


def update_pages(root, specs):
    """Refresh the home band, About stats and /how-we-research page from the specs."""
    st = stats(specs)
    _swap(root / 'index.html', 'home', home_band(st))
    _swap(root / 'about.html', 'about', about_block(st))
    page = root / 'how-we-research.html'
    new = research_page(st)
    if page.exists():
        # keep whatever apply_layout/seo already added; only replace the body content between header and footer
        old = page.read_text(encoding='utf-8')
        a, b = '<span id="main-content" tabindex="-1"></span>', '<!-- ===== Healthume shared footer ===== -->'
        if a in old and b in old:
            na, nb = new.index(a), new.index(b)
            new = old[:old.index(a)] + new[na:nb] + old[old.index(b):]
    page.write_text(new, encoding='utf-8')
    return st
