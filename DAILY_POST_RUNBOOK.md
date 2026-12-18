# Daily trending post: runbook for the scheduled task

A scheduled cloud task starts once a day just after midnight US Central. It picks a random time
later that day, waits until then, and publishes exactly one new article, but only on Tuesdays and
Fridays (`PUBLISH_WEEKDAYS` in `scripts/daily_gate.py`; on other days the gate prints `SKIP`). Edit this
file to change how posts are written.

Why twice a week (2026-12-18): AdSense rejected the site. A daily stream of AI-drafted health posts with
no named expert reads as scaled content. Spend the saved effort on depth: each post must answer its
question better than the top results, add something they lack (a worked example, a comparison table, a
clear "what to do this week" plan) and never pad.

## 0. Gate and random time
1. Run `python3 scripts/daily_gate.py --pick-time`. If it prints `SKIP`, stop: do nothing else.
2. If it prints `WAIT_UNTIL: <time>`, schedule a one-shot reminder to this same session at that
   time (send_later with `at` set to that exact value), end the turn, and continue from step 3
   when the reminder arrives. If scheduling a reminder is not possible, continue right away.
3. When resuming, pull the latest main (`git pull --ff-only` or a fresh shallow clone), then run
   `python3 scripts/daily_gate.py --force`. If it prints `SKIP`, stop.

## 1. Pick today's most-searched health topic (SEO is the top priority)
The goal of every post is search traffic: pick what the most people are searching for right now,
where a small site can still rank, and write the best answer on the web for that search.

1. **Collect candidates (at least 8).** Check, for today and this week:
   - Google Trends daily trending searches, US: `https://trends.google.com/trending/rss?geo=US`
     (keep only health/wellness items), plus web searches such as "trending health searches today",
     "health news today", "<this month> health awareness".
   - Health news front pages: Medical News Today, Healthline news, NBC/CNN/AP health, ScienceDaily
     health, CDC/WHO/NIH newsrooms, FDA announcements (recalls, approvals) and seasonal topics
     (flu/RSV/COVID season, holidays, New Year resolutions, summer heat, allergy season).
   - "People also ask" and autocomplete style questions that web search shows for each candidate.
2. **Score each candidate** (write the scores down briefly):
   - Search demand now: is it in Trends or in several major outlets in the last 48 hours? (0-3)
   - Lasting demand: will people still search it in 3-12 months (evergreen question behind the
     news)? (0-3)
   - Rankability: can a small site rank? Prefer a specific long-tail question ("is walking after
     meals good for blood sugar") over a broad head term ("diabetes"). (0-3)
   - Fit and safety: fits a category, AdSense-safe, no dosing or treatment claims needed. (0-2)
   Pick the highest total. Ties: prefer the one with the clearest evergreen question.
3. **Choose the angle and focus keyword.** Turn the news into the question people type, e.g.
   news "study links X to Y" becomes "Does X cause Y? What the new study shows". Pick one
   focus keyword (2-5 words, the exact phrase people search) and 4-8 related phrases and
   questions to cover naturally.
4. Run `python3 scripts/publish_post.py --list`; do not repeat a covered topic or near-duplicate
   angle. A new angle on an old topic is fine only if the search intent is clearly different.
5. Topic must fit one category: Mental Health, Nutrition & Diet, Physical Health, Skin & Beauty.
6. Avoid: miracle cures, unproven treatments, drug dosing, prescription-drug promotion, anything
   sexual, political, about a named private person, celebrity gossip, or anything AdSense
   restricts (dangerous products, shocking content).

### On-page SEO rules for the article
- **Title (50-65 chars):** starts with or contains the focus keyword, says what the reader gets,
  includes the year or "new study" only when it is true and useful. No clickbait.
- **Slug:** the focus keyword, short (3-6 words), lowercase-hyphenated.
- **Meta description (140-160 chars):** focus keyword + the answer/benefit + a reason to click.
- **First paragraph:** answer the main question directly in 2-3 sentences (featured-snippet
  style) and use the focus keyword once.
- **Headings:** H2s phrased the way people search (questions and "how to"), at least one with
  the focus keyword; cover the related questions from "People also ask".
- **Snippet-friendly blocks:** a short definition paragraph, one numbered steps list, and a
  comparison table when it fits.
- **FAQ:** 4-5 real follow-up questions people search, each answered in 2-3 sentences.
- **Internal links:** 2-3 links in the body to related Healthume articles or tools, plus the
  `related` list. External links: authoritative sources only.
- **Freshness:** name the date or news event that makes it timely, but keep the body useful
  after the news fades.
- **Length:** 1,200-1,800 words of genuinely useful content; depth beats padding.
- **Image alt text** describes the image and naturally includes the topic.
- Set `"focus_keyword"` in the spec; `publish_post.py --check` verifies it appears in the
  title, description, first paragraph and an H2.

## 2. Research
- Read at least 3 reliable sources; at least 2 should be authoritative (CDC, NIH/MedlinePlus,
  WHO, NHS, Mayo Clinic, Cleveland Clinic, peer-reviewed studies via PubMed/PMC, professional
  bodies). The trend source (news/magazine) may be one of them.
- Note facts and numbers with the source they came from. Do not invent statistics, study
  details, author names or quotes.

## 3. Write an original article
- Write entirely in your own words. Never copy or closely paraphrase sentences from sources.
- 1,200-1,800 words, helpful and specific, for a general audience. Plain, warm, conservative tone.
- Structure: intro (what and why now), at least 4 `<h2>` sections (use `<h3>` where helpful), a
  practical tips/steps section, a "limits / what the evidence does not show" section, a
  "when to see a doctor" section, and a short bottom line.
- Medical care: no dosing advice, no diagnosis, no promises of cures; separate association from
  causation; suggest talking with a healthcare professional where relevant.
- Add 1-2 internal links inside the body where natural (e.g. `/tools/bmi-calculator`,
  `/tools/calorie-calculator`, or an existing article `/blog/<slug>`).
- **Clean URLs only.** The site never uses `.html` in a URL. Link to pages as `/blog/<slug>`, `/blog/`,
  `/weight-loss/`, `/tools/bmi-calculator`, `/about#editorial-policy`. Files on disk are still
  `blog/<slug>.html` (GitHub Pages serves them at `/blog/<slug>`), and `scripts/clean_urls.py` (run by the
  publisher) rewrites any `.html` link it finds, but write clean links in the spec.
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

The script validates the spec (it refuses hype wording such as "miracle cure" or "detox your body",
emoji, fewer than 3 sources, or fewer than 2 authoritative sources such as CDC, NIH/PubMed, MedlinePlus,
WHO, NHS, Mayo Clinic, Cleveland Clinic, FDA, professional bodies or major journals). It then saves the spec
to `_content/articles/<slug>.json` (the source of truth for every article), writes the article page and
image (SVG + JPG), and rebuilds everything that lists articles from the specs: blog index and category
pages (10 per page), the home page "Latest in wellness" grid and curated titles, the Weight & Metabolic
Health hub (`weight-loss/index.html`, for specs with `"hub": "weight"`), `js/search-db.js`, `feed.xml`
(RSS) and `sitemap.xml`. Finally it runs `scripts/apply_layout.py`, which applies the shared header and
footer, Google Tag Manager, favicons and fonts, runs `scripts/affiliate.py` (Amazon tag, rel="sponsored",
shop disclosures) and then `scripts/seo.py` (titles, meta descriptions, www canonicals, Open Graph/Twitter
tags, JSON-LD schema, lazy images and the sitemap) and last `scripts/clean_urls.py` (clean URLs with no
`.html` in every link, canonical, schema, feed, sitemap and search index). The site's canonical host is
`https://www.healthume.com/`; never hard-code the bare domain.

If the topic fits weight, appetite, metabolism, blood pressure, heart health or sleep apnea, add
`"hub": "weight"` to the spec so it appears in the hub. That is Healthume's focus niche: prefer topics
that deepen it.

Other publisher commands (from the repo root):
- `python3 scripts/publish_post.py spec.json --update` rewrites an existing article at the same URL,
  keeps its original publish date and shows "Updated <today>". Use it to refresh old articles.
- `python3 scripts/publish_post.py --rebuild` re-renders every article and listing from the specs
  (use after changing the article template).
- Never delete an article or change its URL.

The article template also adds a "N cited sources, gathered in one place" box under the summary, and the rebuild
refreshes the source stats on the home page, About page and `/how-we-research` (all from `scripts/citations.py`,
counted from the specs' `sources`). Prefer official guidance and peer-reviewed studies over news coverage so these
stats stay strong. Never add wording that says or implies a cited organization wrote, reviewed, endorsed or partners
with Healthume.

## 4b. Self-review before publishing (nobody else reviews daily posts)
Read the finished article once as a careful editor and confirm every point:
- Every number, study and guideline in the text appears in one of the listed sources.
- No dosing advice, no diagnosis, no promise of a cure, no "this treats X" claim for a supplement,
  food or herb. Association is not described as causation.
- The "when to see a doctor" section names the red-flag symptoms that need urgent care.
- Medicines are described as their approved uses; off-label use is labeled as such.
- Nothing sounds like a person, doctor or reviewer wrote it who did not. The byline stays
  "Marcus Gautam". Never invent people, credentials, quotes, reviews or statistics.
- If any point fails, fix the spec and run `--check` again. If you cannot fix it, skip the day.

## 5. Verify
- `git status` shows only the expected files.
- Open the new HTML and check: one `<h1>`, sources listed, health note present, no broken markup.
- `_content/articles/<slug>.json` exists and `feed.xml` lists the new article first.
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
Finish with a short summary: the title, the live URL `https://www.healthume.com/blog/<slug>` (no `.html`),
the sources used, and why the topic was chosen.
