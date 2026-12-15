# Map: run tags and rider reports (design, approved by Dan 14 Dec 2026)

## Why
The map is the social heart of Momentum Crew. Two things nobody else maps:
1. What each run is good for (learning toe side, side hits, quiet...). Riders differ; we map it.
2. Whether a run or lift is really open, when the resort's site is wrong (Google Maps style: people on the spot correct it).

## Tags (build first, PR A)
- A rider who joined the crew map taps a run, then "Suggest a tag": pick one already in use or type a new one (2-30 chars).
- Suggestions wait in a queue on Admin > Pings and lifts. Dan or Kevin approve or bin. Approved tags show on the run for everyone.
- Riders can tap an approved tag to agree (toggle). Most-agreed first; the panel shows all, the run list shows the top three.
- Staff (signed-in admin) add tags directly from the map or admin, no queue.
- Filter chips under the map: one chip per approved tag text; tapping one dims the runs without it (map and list). Tap again to clear.
- Limits (my call): a rider may have at most 10 tags waiting at once; the same text on the same run (any case) is never stored twice; 30 suggestions an hour per IP.

## Reports (PR B, after tags)
- A rider taps a run or lift: "Actually open" / "Actually closed". Shows straight away: "Rider says open · 5 min ago", next to what the resort says. No approval queue.
- Other riders tap "Still true" or "Not any more"; two "not any more" remove it. Reports fade after 3 hours and clear overnight. One live report per rider per run or lift. Staff overrule everything.
- My call: one report changes the label only; two riders agreeing changes the colour (grey or back) and the route finder.

## Approaches considered
- Riders only (no moderation): empty map on day one, open to abuse. Rejected.
- Staff only: clean but loses the social side. Rejected.
- Riders suggest, staff approve, riders agree (chosen by Dan).

## Not in this round
Photos on reports, snow condition reports, points or badges.

## Builder notes
- Tables are made by db.create_all() at start-up (no migration needed for new tables).
- Riders are the existing crew riders (name + signed cookie). Staff = _staff() in app/routes/main.py.
