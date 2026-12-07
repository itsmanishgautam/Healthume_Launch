#!/usr/bin/env python3
"""Decide whether this scheduled run should publish today's post.

The daily task fires several times a day (see SLOTS). The first run of a US Central
day that wins a random draw publishes; later runs that day see the post and skip.
The last slot always publishes if nothing went out yet, so there is exactly one
post per day at a varying time.

Prints POST or SKIP (and the reason). Exit code is 0 either way.
"""
import datetime as dt
import pathlib
import random
import sys
from zoneinfo import ZoneInfo

SLOTS = [0, 4, 8, 12, 16, 20]  # local hours the task fires (America/Chicago)
ROOT = pathlib.Path(__file__).resolve().parent.parent

now = dt.datetime.now(ZoneInfo('America/Chicago'))
today = now.date().isoformat()
marker = f'<meta property="article:published_time" content="{today}">'
for f in (ROOT / 'blog').glob('*.html'):
    if marker in f.read_text(encoding='utf-8', errors='ignore'):
        print(f'SKIP: already published today ({f.name})')
        sys.exit(0)
if '--force' in sys.argv:
    print('POST: forced')
    sys.exit(0)
remaining = len([h for h in SLOTS if h >= (now.hour // 4) * 4]) or 1
if random.random() < 1 / remaining:
    print(f'POST: won draw (1 in {remaining}) at {now:%H:%M} {today}')
else:
    print(f'SKIP: lost draw (1 in {remaining}); a later run today will post')
