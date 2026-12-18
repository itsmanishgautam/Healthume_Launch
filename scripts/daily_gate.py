#!/usr/bin/env python3
"""Decide whether this scheduled run should publish today's post.

The daily task fires several times a day (see SLOTS). The first run of a US Central
day that wins a random draw publishes; later runs that day see the post and skip.
The last slot always publishes if nothing went out yet, so there is exactly one
post per day at a varying time.

Prints POST or SKIP (and the reason). Exit code is 0 either way.
With --pick-time: prints WAIT_UNTIL: <local time> (a random time later today) or POST: now.
"""
import datetime as dt
import pathlib
import random
import sys
from zoneinfo import ZoneInfo

SLOTS = [0, 4, 8, 12, 16, 20]  # local hours the task fires (America/Chicago)
# Days a new post may go out (Monday=0 ... Sunday=6). Slowed from daily to twice a week on
# 2026-12-18 after the AdSense rejection: a stream of one AI-drafted post a day with no named
# expert looks like scaled content. Fewer, deeper posts with first-hand detail help approval more.
# To go back to daily, set this to {0, 1, 2, 3, 4, 5, 6}.
PUBLISH_WEEKDAYS = {1, 4}  # Tuesday and Friday
ROOT = pathlib.Path(__file__).resolve().parent.parent

now = dt.datetime.now(ZoneInfo('America/Chicago'))
today = now.date().isoformat()
if now.weekday() not in PUBLISH_WEEKDAYS:
    print(f'SKIP: not a publishing day ({now:%A}); posts go out on '
          + ', '.join(dt.date(2026, 1, 5 + d).strftime('%A') for d in sorted(PUBLISH_WEEKDAYS)))
    sys.exit(0)
marker = f'<meta property="article:published_time" content="{today}">'
for f in (ROOT / 'blog').glob('*.html'):
    if marker in f.read_text(encoding='utf-8', errors='ignore'):
        print(f'SKIP: already published today ({f.name})')
        sys.exit(0)
if '--pick-time' in sys.argv:
    # random publish time later today, between 06:00 and 22:59 local (and at least 5 min from now)
    start = max(now + dt.timedelta(minutes=5), now.replace(hour=6, minute=0, second=0, microsecond=0))
    end = now.replace(hour=22, minute=59, second=0, microsecond=0)
    if start >= end:
        print('POST: now')
    else:
        t = start + dt.timedelta(seconds=random.randint(0, int((end - start).total_seconds())))
        print(f"WAIT_UNTIL: {t:%Y-%m-%dT%H:%M:00}[America/Chicago]")
    sys.exit(0)
if '--force' in sys.argv:
    print('POST: forced')
    sys.exit(0)
remaining = len([h for h in SLOTS if h >= (now.hour // 4) * 4]) or 1
if random.random() < 1 / remaining:
    print(f'POST: won draw (1 in {remaining}) at {now:%H:%M} {today}')
else:
    print(f'SKIP: lost draw (1 in {remaining}); a later run today will post')
