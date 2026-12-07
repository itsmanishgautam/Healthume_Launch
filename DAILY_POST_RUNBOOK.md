# Daily trending post: runbook for the scheduled task

A scheduled cloud task starts once a day just after midnight US Central. It picks a random time
later that day, waits until then, and publishes exactly one new article. Edit this file to change
how posts are written.

## 0. Gate and random time
1. Run `python3 scripts/daily_gate.py --pick-time`. If it prints `SKIP`, stop: do nothing else.
2. If it prints `WAIT_UNTIL: <time>`, schedule a one-shot reminder to this same session at that
   time (send_later with `at` set to that exact value), end the turn, and continue from step 3
   when the reminder arrives. If scheduling a reminder is not possible, continue right away.
3. When resuming, pull the latest main (`git pull --ff-only` or a fresh shallow clone), then run
   `python3 scripts/daily_gate.py --force`. If it prints `SKIP`, stop.

## 1. Pick a trending topic
- Search the web for what is trending in health and wellness **this week** (news sites such as
  Healthline / Medical News Today news pages, ScienceDaily health, NIH/CDC/WHO news, Google-Trends
  coverage, seasonal topics). Pick one topic people are actively searching for.
- Run `python3 scripts/publish_post.py --list` and do not repeat a topic that is already covered
  (same subject or near-duplicate angle).
- Topic must fit one category: Mental Health, Nutrition & Diet, Physical Health, Skin & Beauty.
- Avoid: miracle cures, unproven treatments, drug dosing, prescription-drug promotion, anything
  sexual, political, or about a named private person, and anything AdSense restricts
  (dangerous products, shocking content). Seasonal and practical "how to" angles work well.

## 2. Research
- Read at least 3 reliable sources; at least 2 should be authoritative (CDC, NIH/MedlinePlus,
  WHO, NHS, Mayo Clinic, Cleveland Clinic, peer-reviewed studies via PubMed/PMC, professional
  bodies). The trend source (news/magazine) may be one of them.
- Note facts and numbers with the source they came from. Do not invent statistics, study
  details, author names or quotes.

## 3. Write an original article
- Write entirely in your own words. Never copy or closely paraphrase sentences from sources.
- 1,000-1,600 words, helpful and specific, for a general audience. Plain, warm, conservative tone.
- Structure: intro (what and why now), at least 4 `<h2>` sections (use `<h3>` where helpful), a
  practical tips/steps section, a "limits / what the evidence does not show" section, a
  "when to see a doctor" section, and a short bottom line.
- Medical care: no dosing advice, no diagnosis, no promises of cures; separate association from
  causation; suggest talking with a healthcare professional where relevant.
- Add 1-2 internal links inside the body where natural (e.g. `../tools/bmi_calculator.html`,
  `../tools/calorie_calculator.html`, or an existing article `slug.html`).
- Primary keyword in the title, first paragraph, one `<h2>` and the description. No keyword stuffing.
- Title 40-65 characters; meta description 120-160 characters.
- Image: write an original, simple flat illustration as SVG (viewBox `0 0 1200 675`, brand blues
  `#2445c8`, `#1e3a8a`, light `#eff6ff`, accents amber `#f59e0b`, green `#22c55e`; include
  `<title>` and `<desc>`; no external images, no `<image>`, no scripts). Never hotlink or copy
  images from other websites.

## 4. Build the spec and publish
Write the spec JSON to a scratch file outside the repo (format in the docstring of
`scripts/publish_post.py`: title, slug, category, topic_label, description, keywords, dek, teaser,
icon, image_alt, svg, summary, body_html, takeaways (4-6), faq (3-5), sources (3-6, https),
related (2-4 existing slugs)). Then from the repo root:

```
python3 scripts/publish_post.py /tmp/spec.json --check   # fix any error it reports
python3 scripts/publish_post.py /tmp/spec.json
```

The script creates the article page, the image (SVG + JPG), registers the post on the blog index
pages, the category pages, the home page "Latest in wellness" grid and `js/search-db.js`, updates
pagination, `sitemap.xml` and `robots.txt`, and runs `scripts/apply_layout.py` (which also adds the Google Tag Manager tag GTM-WT3MZS9Q to every page and then runs `scripts/seo.py`, which writes titles, meta descriptions, www canonicals, Open Graph/Twitter tags, JSON-LD schema, lazy images and the sitemap for every page). The site's canonical host is `https://www.healthume.com/`; never hard-code the bare domain.

## 5. Verify
- `git status` shows only the expected files.
- Open the new HTML and check: one `<h1>`, sources listed, health note present, no broken markup.
- Optional: render with headless Chrome to a screenshot and look at it.

## 6. Commit and push to main
```
git add -A
git commit -m "Daily post: <title>"
git push origin HEAD:main
```
If the push is rejected because main moved, fetch, rebase onto `origin/main`, and push again.
Never force-push.

## 7. Report
Finish with a short summary: the title, the live URL `https://www.healthume.com/blog/<slug>.html`,
the sources used, and why the topic was chosen.
