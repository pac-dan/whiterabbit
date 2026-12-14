# Map run tags Implementation Plan

> For agentic workers: executed natively in the session (Dan approved the design and asked to go).

**Goal:** Riders suggest what a run is good for; Dan or Kevin approve; everyone sees approved tags, can agree, and can filter runs by tag.
**Architecture:** Two tables (RunTag, RunTagVote) made by db.create_all(); service app/services/run_tags.py; JSON route /map/tags/<what>; admin queue on /admin/crew-map; panel + chips in mountain-map.js.
**Tech Stack:** Flask, SQLAlchemy, Jinja, plain JS.
**Spec:** docs/superpowers/specs/2026-12-14-map-tags-and-reports-design.md

## Global Constraints
- Tag text 2-30 chars after collapsing spaces; letters, numbers, spaces and ' . - & /.
- Rider: at most 10 waiting at once; route limited 30 per hour.
- Same run + same text (case ignored) is stored once; a binned text can be suggested again only by staff.
- Visible copy: plain, no obvious headings (feedback: no obvious copy).

## Review Focus
- A rider suggests a tag that already waits or is live on that run: no duplicate; live one counts as their agree.
- Unknown run ref, or a non-joined visitor posting: 404 / 403 with a plain message.
- HTML in tag text never renders as HTML (escaped in panel, chips, admin).
- Staff approving a tag twice or binning a missing id: no crash.
- Filter chip for a tag whose runs are all closed: still filters; clearing restores closed-grey look.

### Task 1: Store and rules (app/models/run_tag.py, app/services/run_tags.py, tests/test_run_tags.py)
- Produces: suggest(rider, ref, text, staff=False) -> (tag|None, why); agree(rider, tag_id) -> bool (toggle); review(tag_id, ok: bool) -> tag|None; remove(tag_id); live(rider=None) -> {ref: [{id, text, votes, mine}]} most votes first; waiting() -> [RunTag]; suggestions() -> sorted distinct live texts.
- Tests: rider suggest waits and is not in live(); staff suggest is live; approve makes live; bin hides; duplicate (case) returns existing; 11th waiting refused; agree toggles count; bad text refused; unknown ref refused.

### Task 2: Routes (app/routes/main.py, app/routes/admin.py, templates)
- POST /map/tags/suggest {run, text}; POST /map/tags/agree {tag}; responses {tags, suggestions, message}. Staff never need a rider.
- Map config gets tags + suggestions; crew.state() unchanged.
- Admin crew map: waiting queue with Approve/Bin, add tag form, live list with Remove.
- Tests: route 403 without rider, rider suggest 200 + waiting, staff suggest live, admin approve.

### Task 3: Map UI (mountain-map.js, mountain-map.css, mountain_map.html)
- Panel: "Good for" row of tag buttons with counts (tap = agree), "Suggest a tag" inline form with datalist.
- Chips under the map from live tag texts; tap dims runs without it (view.only(set|null)) and hides those list rows.
- Browser check script tagshots.mjs: suggest as rider → waiting message; staff-approved tag shows; agree count goes up; chip filters list and map.

### Task 4: Ship
- pytest full, PR, merge, wait for asset version on live, run tagshots with LIVE=yes (read-only parts), ledger T-items.
