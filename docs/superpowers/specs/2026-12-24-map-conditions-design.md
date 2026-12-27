# Map conditions: forecast and rider snow reports (design, 24 Dec 2026)

Asked by Dan on 24 Dec 2026. He agreed the list in section 2 and then asked for the feature to be improved as a whole; everything in section 3 is my call, not his, and the questions in section 14 are still his to answer.

Decisions taken after the design round (my calls):
- Tier C is NOT in this build: no `wind_log` table, no wind log, no "Today on the hill" admin table, no `today_rows()`. Skip every line marked tier C. The table test is `test_the_three_tables_exist`.
- Task B10 (watching the resort page before opening) is not part of this build.
- Forecast source is Open-Meteo; its free tier is "non-commercial", flagged to Dan (question 1). `WEATHER_FEED=off` stops it.
- `WEATHER_WORDS` stays unset by default (sentences show to everyone) until Dan answers question 4.

Research behind this document is in `dan_file/.runs/2026-12-24-crew-conditions/research/`.

---

# Conditions on the Bansko map: build spec (revision 2)

Worktree: `C:/Users/Dan/dan_file/white-rabbit-conditions` (branch `crew/conditions`). Run folder: `C:/Users/Dan/dan_file/.runs/2026-12-24-crew-conditions/`.

Status of this document: nothing was built or run, and no browser was used. Every position, width and character budget is an estimate from CSS and must be checked on the shots in J2 and J3.

Files re-read in the worktree for this revision:
- `app/static/css/mountain-map.css:95-264`
- `app/static/js/mountain-map.js:1-68, 196-246, 796-830`
- `app/static/js/mountain-members.js` (all), `app/static/js/mountain-crew.js:1-40, 138-287`
- `app/static/experience/js/signin.js`
- `app/templates/mountain_map.html`, `app/templates/admin/members.html`, `app/templates/admin/crew_map.html`
- `app/services/lift_status.py`, `rider_reports.py`, `meetups.py`, `tricks.py:155-237`, `crew.py:110-277`
- `app/models/members.py`, `app/models/__init__.py`, `app/utils/clock.py`
- `app/routes/main.py:15-40, 240-295, 440-490`, `app/routes/admin.py:195-292`
- `tests/page_words.py`, `tests/members_help.py`, `tests/test_members.py:60-88`, `tests/test_page_map.py:1-35`, `tests/test_map_gestures.py`
- `env.example:50-63`
- `C:/Users/Dan/dan_file/.runs/2026-12-13-crew-go-live/serve_prod.py`
- the shape of `research/forecast-sample.json` in the run folder

Three repo facts found in this pass change the critics' fixes:
- Everything in `mountain-map.js` after line 16 waits for the terrain files (top-level `await`), including the run-list handlers at 206-216. A chip bound there is not early, so the module starts before line 16 (10.3).
- `status.textContent` is rewritten on every GPS fix (`mountain-map.js:222, 237`). A link put in the status line has to be put back each time (7.9).
- A two-line clamp on the status line cuts a link added at its end, so on short phones the link goes first (7.9).

---

## 1. Why

A rider at breakfast, or on a chairlift, should get "what is it like up there" from the map they already have open to find their friends. Three things make this worth opening over a forecast site:

- It speaks in this mountain's places (town, gondola top, up top).
- It knows when the gondola or a chair is shut right now, because the map already reads that.
- It carries the crew's eyes, with the time each thing was seen.

It has to be worth opening with zero reports. That is the normal state for a small crew, and always the state at 7:30.

## 2. What Dan agreed (verbatim)

- A conditions box on the map: forecast plus same-day reports from riders who were up there.
- Forecast at three heights (town, gondola top / mid mountain, summit): snow, wind, temperature, visibility, today + next 3 days.
- Looking is free. Posting a report needs sign-in (a crew member), like every other action on the map.
- ANY signed-in member can post; posts go up instantly; members can flag, staff (Dan and Kevin) can pull.
- Reports are quick taps (powder / groomed / icy / slush, visibility, wind, queues) plus one short line. Only today's reports show.

## 3. What we added and why (all "my call")

Tier A is the first version. Tier B lands in the same build if nothing slips. Tier C is cut first; nothing else depends on it.

| # | Addition | Why a rider cares | Tier |
|---|---|---|---|
| 1 | A glance chip on the map itself, one line, always about conditions. | The answer with zero taps. A fifth dock button shows nothing until tapped and makes the phone dock scroll sideways. | A |
| 2 | The box opens with one short sentence the server writes. | Nobody combines five numbers on a chairlift. | A |
| 3 | The live lift feed joined in: "Gondola shut" on the chip, and one sentence naming the chairs that are shut. | No forecast site knows what is actually shut. | A |
| 4 | Rain or snow named by place: "Rain in town, snow from the gondola top up." | Town sits at 990 m; in mild spells this is the Bansko question. | A |
| 5 | Forecast snow is always worded as a forecast, never as snow that fell. | The model said 11 cm on a day the top had no snow. Only a rider can say it is there. | A |
| 6 | From 16:00 the chip and the box talk about tomorrow. | In the evening the question is "do we set an alarm". | A |
| 7 | A report carries a place (four of them), preset from the rider's dot. | "Icy" means nothing without where. | A |
| 8 | Each tap has a shelf life (queue 45 min, wind and visibility 2 h, snow 4 h). Stale reports fold under "Earlier today". | An 8:50 "walk on" must not mislead anyone at 11:00. | A |
| 9 | The chip prefers a fresh rider word and shows how old it is. A shut gondola or storm wind still comes first. | By 11:00 what is new is what someone just saw. | A |
| 10 | "Still true" is one tap and refreshes a report's age. "It has changed" opens the form with the place set. | The cheapest way for a second rider to help. | A |
| 11 | One open flag takes a report off the chip and hides it for the flagger. | A small crew rarely reaches three flags in a day. | A |
| 12 | Visitors see the taps, place and age, but not names or the free line. Crew rows are named to everyone. | Any Google account can post text instantly; this keeps free text off the public page. | A |
| 13 | Rounded words only: whole degrees, snow in buckets, gusts "near 60 km/h", visibility as words. | Models disagreed 10 to 17 cm on the test day. A wrong decimal costs more trust than a round word. | A |
| 14 | "Up top", never "summit". | The top lift (about 2510 m) is not the summit (2746 m, not lift-served). | A |
| 15 | Forecast fails quiet: the last good copy with its age; when there is none, the chip steps aside and the box leads with riders. | A rider never sees an error or an empty shell. | A |
| 16 | `/map?snow` opens the box, with no sign-in pop-up over it. | A link for the group chat. The screenshot script needs it too. | A |
| 17 | Two morning hints from temperature (icy first thing, slush after lunch). | Fills the breakfast gap, when no rider has reported yet. | B |
| 18 | A report by Dan or Kevin is marked Crew, listed first, in the coral outline, and cannot be flagged. | The crew note, with no second form. | B |
| 19 | Staff can pull a report from the map. | Dan and Kevin are on a phone on the hill, not at the admin page. | B |
| 20 | A member who is up there gets one question a day in the status line they are already reading: "How is it up there?" | Nine in ten people never post unless asked at the moment they know. | B |
| 21 | Ages tick on the phone. With no signal the box says "No signal. This is from 10:40." | Signal drops on the hill; "5 min ago" must not sit there for an hour. | B |
| 22 | A switch that shows forecast sentences to staff only (`WEATHER_WORDS=staff`). | Dan and Kevin can compare the words with the hill for a few days before riders rely on them (question 4). | B |
| 23 | A gust log beside lift closures (no screen). | Turns "may stop" from borrowed numbers into Bansko numbers. Days not logged cannot be recovered. | C |
| 24 | Admin table "Today on the hill". | Staff can already pull from the map and from the flagged list. | C |

## 4. What the rider sees

Temperatures use the true minus sign (U+2212), as the zoom-out button already does.

### 4.1 Closed: the chip (phone first)

One glass pill at the top left of the map, under the tool row, in the status line's skin. 44 px tall, one line, never wraps. A small still dot on the left: white for forecast, coral for a rider's word. No animation (pings own the beating dot).

| Moment | Chip |
|---|---|
| Morning, forecast only | `10 cm forecast up top` |
| | `Rain in town, snow above` |
| | `Likely icy first thing` |
| | `Windy up top` |
| | `Clear up top, −4°` |
| Lift feed says so, 09:00 to 15:45 | `Gondola shut` |
| Gusts 80 km/h or more forecast | `Very windy up top` / `Storm winds up top` |
| A rider reported in the last 90 min | `Icy up top · 20 min ago` (coral dot) |
| Before 11:00, fresh gondola queue word | `Gondola queue 30 min · 10 min ago` |
| From 16:00 | `Tomorrow: 10 cm forecast up top` |
| Forecast words are staff only (first days) | `−5° up top` |
| No forecast, no lift word, no fresh rider word | the chip is not shown |

- The chip never asks a question and never shows a name. Names and "and 1 more" live in the box.
- Tap it: the box opens under the map (leaves full screen and scrolls to it, like the other boxes). The chip turns white while open, like the dock pills.
- The chip is never hidden to make room. On short phones (viewport 604 px tall or less) the status line under it is held to two lines instead, so chip plus status end near y 182 on a 420 px stage, above the arrow pad at 196.

The ask is not on the chip. A located member in lift hours who has not reported today sees it as a link in the status line (7.9):

```
You are on Run 5, Shiligarnik 1. Blue (easy). About 2010 m up. How is it up there?
```

### 4.2 Open: the box (phone)

```
About 10 cm forecast up top overnight.                   <- h2.map-snow-line, one sentence, drawn by JS

Rain in town, snow from the gondola top up.              <- hints, up to three, body type
Strong wind up top, gusts near 60 km/h. The top chairs may stop.
Wind picks up around 1 pm.
The Todorka chair is shut right now.                     <- 09:00 to 15:45 only, with a fresh lift read

 +-------------------------------------------------+
 | Dan  [Crew] · mid mountain · 10 min ago         |     <- crew row: coral outline, first
 | Groomed. Clear.                                 |
 | "Plato is scraped, Shiligarnik is good"         |
 +-------------------------------------------------+

Kev and 1 more · up top · 20 min ago
Icy. Flat light. Blowing hard.
"Left side of Plato is scraped"
(Still true) (It has changed)
                                         Flag it         <- own line, right, text button

You · mid mountain · just now
Groomed. Clear.
Take it down

Earlier today                                            <- underlined opener; stale rows fold under it
   Mila · at 8:50
   Gondola queue about 30 min.

[ Say how it is ]

Today    −5° up top now · about 10 cm · windy            <- pressed, open
   UP TOP · 2500 M                                 −5°
   Feels like −12°. Snowing. About 10 cm forecast. Strong wind, gusts near 60 km/h. In the cloud.
   MID MOUNTAIN · GONDOLA TOP, 1600 M              −1°
   Snowing. About 5 cm forecast. Breezy.
   TOWN · 990 M                                     3°
   Rain. Light wind.
Fri      −9° to −4° up top · about 10 cm · breezy
Sat      −12° to −8° up top · clear · light wind
Sun      −6° to −2° up top · cloudy · very windy

Forecast from 20 min ago. The forecast is a guess and a report is one
rider's view. Follow the resort's signs and ski patrol.
Weather data by Open-Meteo.com                           <- link
```

- Tapping a day row opens its three heights and closes the other. The first row is open at first.
- Visitor rows read `A rider · up top · 20 min ago`, with the taps, no note, no buttons. Crew rows keep the name and the note.
- Gondola queue rows drop the place (`Mila · at 8:50`); the sentence already says it.
- Staff see one more text button on every row: `Pull it`. Crew rows have no `Flag it`.
- `Flag it` asks `Flag this for Dan and Kevin to look at?` (the clip flag's `confirm()`, `mountain-members.js:150`). `Pull it` asks `Pull this report?`.

### 4.3 States

| State | What shows |
|---|---|
| No reports today | In place of the rows: `No word from the hill yet today.` (from 16:00: `Nobody reported today.`), then `[ Say how it is ]`. |
| Visitor | In place of the button, the existing inline sign-in block with `Sign in to say how it is up there.` |
| Forecast 2 to 24 h old | Everything shows. The foot starts `This forecast is 5 hours old.` |
| No usable forecast (5, Fail-safe) | Hints and day rows are gone. The heading is the best real thing, in this order: the gondola sentence, the newest fresh rider phrase (`Icy up top.`), the no-reports line. The foot starts `No forecast just now.` |
| Nothing at all (no forecast, no lift word, nobody posted) | Chip not shown. Box (by `?snow` or the ask): heading `No word from the hill yet today.`, the button, the foot. The no-reports line is not drawn twice. |
| From 16:00 | Heading `Tomorrow: about 10 cm forecast up top overnight.` The first day row is `Tomorrow`, open. Today's row is gone. Today's reports stay listed. |
| A load fails | Data stays. One small line at the top: `No signal. This is from 10:40.` Ages keep ticking. |
| Forecast words staff only, rider view | Heading by the no-forecast order above; no hints; chip `−5° up top`. Day rows and the foot show as normal. |

### 4.4 Report flow

`Say how it is` swaps the box to the form, scrolled to the top, with `Back` to return. Every option is a 44 px chip like the run tags.

```
Back

WHERE ARE YOU
(Gondola queue) (Lower down)
(Mid mountain) (Up top)
From your dot on the map.                 <- only when the place was preset

SNOW
(Powder) (Groomed) (Icy) (Slush)
VISIBILITY
(Clear) (Flat light) (Cloud)
WIND
(Calm) (Breezy) (Blowing hard)
QUEUES
(Walk on) (15 min) (30 min) (1 hour+)

[ Send it ]
Add a line                                <- underlined opener; shows one input, 80 characters,
                                             placeholder "Plato is scraped, Shiligarnik is good"
```

- Choosing `Gondola queue` hides the Snow, Visibility and Wind rows. That report is one queue chip, then Send.
- With the place preset: one chip, Send. Without: place, one chip, Send.
- Send sits directly under the tap rows, so nothing invites the keyboard on the way to it.
- After `It has changed` the form opens with that row's place set and the line `What is it like now?` above the rows.
- The form must fit 390x844 with no scroll (J3 shot). The place row wraps to two lines at 350 px by estimate; the other four fit one line with 12 px chip padding.

Messages (in the box's message line):

| When | Words |
|---|---|
| Sent | `Thanks. Riders can see it now.` |
| No place | `Say where you are.` |
| No tap | `Tap at least one.` |
| Link in the line | `Leave links out.` |
| Over the day's cap | `That is a lot for one day. Try again tomorrow.` |
| Still true | `Thanks.` |
| Flag | `Thanks. Dan or Kevin will look at it.` (the row goes for that rider) |
| Target gone, or your own | `That report has gone.` |
| Not signed in (server) | `Sign in to the crew map first.` (and the sign-in block is drawn) |
| Network | `That did not work. Try again.` / `No signal just now. Try again.` (the existing lines) |

### 4.5 Laptop

Same chip at `left:14px; top:72px` (`top:124px` from 901 to 1180 px wide, following `.map-says`). Same box under the map. An open day's three heights sit side by side as three columns above 900 px.

## 5. Forecast

**Source:** Open-Meteo `/v1/forecast`. No key, one request for all three points, read by the server only (the content policy blocks the browser from calling it).

**Exact URL** (a critic fetched this exact URL once: HTTP 200, a list of 3 objects in request order, 120 hourly values from yesterday 00:00 to today+3 23:00 Sofia time, no nulls):

```
https://api.open-meteo.com/v1/forecast?latitude=41.8270,41.7813,41.7579&longitude=23.4773,23.4395,23.4358&elevation=990,1600,2510&timezone=Europe%2FSofia&past_days=1&forecast_days=4&wind_speed_unit=kmh&hourly=temperature_2m,apparent_temperature,precipitation,snowfall,wind_gusts_10m,weather_code
```

Headers: `User-Agent: Mozilla/5.0 (compatible; mountain-map)` (the lift feed's). `timeout=(2, 3)`: 2 s to connect, 3 s to read.

**Points** (fixed order; index 0, 1, 2 in the reply):

| Key | Rider name | Label in a day row | lat | lon | Elevation sent | In the repo data |
|---|---|---|---|---|---|---|
| `town` | Town | `Town · 990 m` | 41.8270 | 23.4773 | 990 | gondola base |
| `mid` | Mid mountain | `Mid mountain · gondola top, 1600 m` | 41.7813 | 23.4395 | 1600 | Banderishka Polyana, 1599 m |
| `top` | Up top | `Up top · 2500 m` | 41.7579 | 23.4358 | 2510 | Plato chair top, 2512 m |

One pair of names everywhere a rider reads it: forecast rows and the form say `Mid mountain`; sentences say `from the gondola top up`.

**Reply:** each object carries `utc_offset_seconds` and `hourly` with `time` (local, `"2026-12-24T09:00"`) and six arrays. Cost is 3.0 units a read by the `X-RateLimit-Cost` header; worst case 48 reads a day is 144 against 10,000.

**Stored body** (trimmed, in `weather_reads.body`):

```json
{"v": 1, "off": 7200, "time": ["2026-12-23T00:00", "..."],
 "pts": [{"t": [], "feel": [], "wet": [], "snow": [], "gust": [], "code": []}, {}, {}]}
```

- `v` is the format number. `body()` treats any other value as no forecast, so a later deploy cannot trip on an old row.
- `off` is the reply's `utc_offset_seconds`. The provider labels the whole reply with the offset in force at request time.
- Hours are found by key, never by position: `key(dt) = (dt in UTC + off seconds).strftime('%Y-%m-%dT%H:00')`. This stays right across the March clock change.
- Yesterday's hours are optional; rules that need them are skipped without them.

**Sanity gate** (`read(payload, at)` returns `{}` and the old body is kept if any check fails):
- exactly 3 objects, each with all six arrays as long as `time`;
- `time` holds the key of every hour from today 00:00 to today+3 23:00 (Bansko date at read time);
- no null in those hours;
- temperature within −45..40, gusts 0..250, hourly snowfall 0..30.

**Cache and refresh:**
- Triggered only by `GET /map/conditions.json`. Never by the `/map` page render and never by `crew.state()`.
- `refresh_if_old()` is only the guard: return under `TESTING`, or when `WEATHER_FEED=off`; otherwise call `refresh()`.
- `refresh(at=None)` does the work, so tests can call it directly:
  1. Make sure row `id=1` exists (insert; on `IntegrityError` roll back and carry on).
  2. Stamp with one conditional statement and commit. The commit hands the database connection back before the outside call (the Vercel pool is 1):
     `UPDATE weather_reads SET tried_at=:now, failed=true WHERE id=1 AND (tried_at IS NULL OR (failed AND tried_at < :now-10min) OR tried_at < :now-30min)`
  3. Fetch only if `rowcount == 1`. Two requests that arrive together cannot both fetch.
  4. A good read sets `body`, `read_at` and `failed=false`. Anything else leaves `failed=true`.
- So the next try is 30 minutes after a good read and 10 minutes after a failed one, or after one that was killed mid-fetch.
- Never raises: outer `except Exception` with rollback and a logged warning, as in `lift_status.refresh_if_old`.

**Fail-safe:** a failed read keeps the last good body. Values are looked up by the clock at serve time, so an older copy still gives the forecast for this hour. A day whose 09:00 to 16:00 hours are not all in the body is left out. The forecast is usable while `read_at` is under 24 hours old and the body holds the lead day's 09:00 to 16:00 hours. An evening read therefore still serves the 07:30 page.

| Age of `read_at` | Foot line |
|---|---|
| under 60 min | `Forecast from N min ago.` |
| 60 to 119 min | `Forecast from an hour ago.` |
| 2 to 24 h | `This forecast is N hours old.` |
| not usable | `No forecast just now.` |

**Settings** (read with `os.environ.get` where used; documented in the module docstring and in `env.example`):
- `WEATHER_FEED=off` stops the outside read.
- `WEATHER_WORDS=staff` shows forecast sentences (heading, hints, forecast chip text) to staff viewers only. Riders still get the day rows, the foot, lift words and rider words. Unset means everyone.
- Add `LIFT_FEED` to `env.example` too; it is missing there.

**Attribution** (required by the data licence, beside the data): `<a href="https://open-meteo.com/" rel="noopener">Weather data by Open-Meteo.com</a>` in the box foot, and the same link added to `p.map-note`, because the chip shows the data on the map itself.

## 6. Computed hints

Every sentence and every label a rider reads is a Python string in `app/services/conditions.py` (sentence builders, `FORM`, `WORDS`), so one test can run all of them through the wording rules. The JS module holds no words of its own.

### 6.1 Clock (one seam)

- `conditions.clock()` returns the aware Bansko now (`meetups.BANSKO`). Every function takes `at=None` and defaults to it. Tests and the local serve replace `conditions.clock`.
- For every database comparison and stamp: `utc(at) = at.astimezone(UTC).replace(tzinfo=None)`. Nothing in this module calls `utc_now()` directly.
- Lead day: today before 16:00, tomorrow from 16:00. From 16:00 today is left out of `days`, the heading and forecast chip start `Tomorrow: `, and the rest drops its capital.
- Window for today: from the current hour (not before 09:00) to 16:00. Window for a later day: 09:00 to 16:00. Every helper returns nothing for an empty list.
- Overnight for a day: 17:00 the day before to 08:00 that day. From 00:00 when yesterday's hours are missing.
- Lift gate hours: 09:00 to 15:45 (6.4). Ask hours (`open`): 08:30 to 16:00.

### 6.2 Rounding: round first, compare after

- Temperature: `int(floor(t + 0.5))`; the minus sign only when that int is below 0 (so −0.4 prints `0°`).
- Gusts: `5 * floor(g / 5 + 0.5)`; every threshold is on that number. Always written `gusts near N km/h` in sentences.
- Snow: whole cm by `floor(x + 0.5)`, then buckets: 0 says nothing; 1 to 2 `a dusting`; 3 to 7 `about 5 cm`; 8 to 14 `about 10 cm`; 15 to 24 `about 20 cm`; 25 and up `30 cm or more`.
- Rain is the liquid part only: `rain_mm = max(0, precipitation − snowfall / 0.7)`. The provider's snowfall is 0.7 cm per 1 mm of water, so light snow would otherwise read as rain.

### 6.3 Clauses, in priority order

Each clause has a `head` (one sentence, 46 characters or fewer), an optional `rest`, and a `short` for the chip (24 characters or fewer, so `Tomorrow: ` still fits 34).

- The heading (`line`) is the head of the first clause that fires.
- Hints, at most three: the first clause's `rest` if it has one, then each later clause as `head` plus `rest`.
- `G` is the highest rounded gust up top over the window.
- `gondola_shut` and `top_shut` come from 6.4 and are false outside the gate.

| # | Fires when | Head | Rest | Chip short |
|---|---|---|---|---|
| L1 | `gondola_shut` | `The gondola is shut right now.` | | `Gondola shut` |
| W1 | G 100 or more | `Storm winds up top, gusts near G km/h.` | `Lifts may not run.` (dropped when `gondola_shut`) | `Storm winds up top` |
| W2 | G 80 to 99 | `Very strong wind up top, gusts near G km/h.` | `The top chairs may not run, and the gondola may stop.`; with `top_shut`: `The gondola may stop.`; with `gondola_shut`: none | `Very windy up top` |
| N1 | overnight snow up top 1 cm or more; today only before 12:00 | `About 10 cm forecast up top overnight.` / `A dusting forecast up top overnight.` / `30 cm or more forecast up top overnight.` | | `10 cm forecast up top` / `Dusting forecast up top` / `Big snow forecast up top` |
| P | rain or snow by place (6.5) | see 6.5 | | see 6.5 |
| W3 | G 55 to 79 | `Strong wind up top, gusts near G km/h.` | `The top chairs may stop.` (dropped when `top_shut` or `gondola_shut`) | `Windy up top` |
| Wt | today; a W clause fired; the first hour at 55 or more is 2 or more hours away | `Wind picks up around 1 pm.` (`9 am`, `noon`, `2 pm`) | | hint only, placed right after its W clause |
| N2 | window snow up top 3 cm or more | today: `About 5 cm forecast up top today.` Later day: `About 5 cm forecast up top in the day.` | | `5 cm forecast up top` |
| C | weather code 45 or 48 up top in half or more of the window hours | `In the cloud from the gondola top up.` if mid is too, else `In the cloud up top.` | | `Cloud up top` |
| F1 | today only, before 11:00; yesterday's high at mid above 0; overnight low there −2 or colder; overnight snow there under 3 cm | `Froze overnight, likely icy first thing.` | | `Likely icy first thing` |
| F2 | window high at mid 6 or more; today only before 13:00 | `Likely slush lower down after lunch.` | | `Slush likely after lunch` |
| K | lowest feels-like up top over the window −15 or colder | `Feels like −18° up top.` | | `Feels like −18° up top` |
| S | fewer than two clauses above fired (Wt not counted) | `Clear up top, −6°.` (sky word from 6.6; no word: `−6° up top.`). Today: the current hour's temperature. Later day: the window high. | | the same, no full stop |

- F1 needs yesterday's hours; without them it is skipped.
- N1 and N2 use the 6.2 buckets. The chip short drops "about" because "forecast" carries the hedge: `5 cm`, `10 cm`, `20 cm`, `Dusting`, `Big snow`.
- No forecast sentence says `fell` or `new`. Only a rider's Powder tap states snow as a fact.
- A short made from a `Likely` sentence keeps the word.
- There is no "top chairs are shut" clause. The chairs sentence (6.4) is the one statement, it never sits beside a gust figure, and it never takes the chip.

### 6.4 Lift gate

Lift words (L1, the chairs sentence, `gondola_shut`, `top_shut`) exist only when all hold:
- the lead day is today and the Bansko time is 09:00 or later and before 15:45;
- `lift_status.checked_at()` is not None;
- that read is 30 minutes old or less (by `utc(at)`).

Why these hours: the gondola opens 08:30, chairs 08:45, Plato's last ride is 16:00. Nobody has yet watched what the resort page shows before opening, so "not open yet" may look the same as "closed". Do not widen the gate before task B10 has been done.

The closed list is `rider_reports.closed_now(rider)['closed']`, so it matches the map's colours.

- `gondola_shut`: both `Bansko to Chalin Valog` and `Chalin Valog to Banderishka Polyana` are closed.
- `top_shut`: `Plato` and `Banderitsa 2` are both closed.
- The chairs, in this order: Chalin Valog, Kolarski, Banderitsa 1, Mosta, Shiligarnik, Todorka, Plato, Banderitsa 2.

The chairs sentence (`shut`), built with a plain join and `and`:

| Closed chairs | Sentence |
|---|---|
| gate shut, or `gondola_shut`, or none, or all 8 | empty string |
| 1 | `The Todorka chair is shut right now.` |
| 2 or 3 | `The Todorka and Plato chairs are shut right now.` / `The Todorka, Plato and Banderitsa 2 chairs are shut right now.` |
| 4 to 7 | `5 of the 8 chairs are shut right now.` |

The word `chair` is there because Todorka, Kolarski, Shiligarnik, Plato, Chalin Valog and Banderitsa are also run names on this map.

### 6.5 Rain or snow by place (clause P)

Per height over the window: `snow` if the rounded snow sum is 1 cm or more; else `rain` if `rain_mm` is 1 or more; else `none`. Look the triple (town, mid, top) up in this dict. Any other triple (17 of the 27) means P does not fire; each height row still says its own `Snowing.` or `Rain.`

| town, mid, top | Head | Short |
|---|---|---|
| snow, snow, snow | `Snowing all the way down to town.` | `Snow down to town` |
| none, snow, snow | `Snow from the gondola top up.` | `Snow from the gondola up` |
| none, none, snow | `Snow up top.` | `Snow up top` |
| rain, snow, snow | `Rain in town, snow from the gondola top up.` | `Rain in town, snow above` |
| rain, rain, snow and none, rain, snow | `Rain up to the gondola top, snow higher up.` | `Rain low, snow up top` |
| rain, rain, rain | `Rain all the way up.` | `Rain all the way up` |
| rain, rain, none | `Rain up to the gondola top.` | `Rain to the gondola top` |
| rain, none, none | `Rain in town.` | `Rain in town` |

The provider's own snowfall per point is used, not a freezing-level sum: the three points snap to different grid cells whose freezing levels disagree by 400 m.

### 6.6 Words in a height row

Order: feels-like, falling, snow, wind, sky.

- Temperature (right-hand number): today, the current hour; a later day, low to high over the window (`−9° to −4°`).
- Feels-like: today only, when 5 or more below the temperature: `Feels like −12°.`
- Falling over the window: `Snowing.` / `Rain.` by the 6.5 test; else nothing.
- Snow: summed from 17:00 the day before to 16:00 that day (from 00:00 if yesterday is missing): `About 10 cm forecast.` / `A dusting forecast.`
- Wind, highest rounded gust over the window: under 25 `Light wind.`; 25 to 39 `Breezy.`; 40 to 54 `Windy, gusts near N km/h.`; 55 to 79 `Strong wind, gusts near N km/h.`; 80 and up `Very strong wind, gusts near N km/h.`
- Sky: code 45 or 48 in half or more of the window hours gives `In the cloud.` (`Fog.` in town). Otherwise, only when nothing is falling, the commonest code: 0 or 1 `Clear.`; 2 `Some cloud.`; 3 `Cloudy.`; any other code, nothing.

Day row summary (`sum`), all for up top, joined with ` · `, 50 characters or fewer:
- temperature: `−5° up top now` or `−9° to −4° up top`;
- then the snow bucket without "forecast" or "new" (`about 10 cm`), or the sky word in lower case;
- then the short wind word: under 25 `light wind`; 25 to 39 `breezy`; 40 to 79 `windy`; 80 and up `very windy`.

### 6.7 Caveat policy

Never shown, whatever the data says:
- avalanche or off-piste advice, the word "safe", any go or no-go verdict or score;
- a reason for a closure, or a gust figure beside a closure (on 24 Dec the top was shut for lack of snow, not wind);
- "will" about lifts (only "may");
- forecast snow as fact: no "fell", no "new", no "powder", no "bluebird" (only a rider who saw it can say powder);
- visibility in metres, snow in decimals, the model's snow depth;
- a number or code when the weather code is unknown (say nothing).

Every threshold above is a starting estimate from general sources. None is measured at Bansko. Hence "about", "near", "may", "likely", "forecast", and the age of the forecast always on screen.

## 7. Rider reports

### 7.1 Fields and allowed values

| Field | Values (form label) |
|---|---|
| `place` (required) | `base` (Gondola queue), `low` (Lower down), `mid` (Mid mountain), `top` (Up top) |
| `snow` | `powder` (Powder), `groomed` (Groomed), `icy` (Icy), `slush` (Slush) |
| `sight` | `clear` (Clear), `flat` (Flat light), `cloud` (Cloud) |
| `wind` | `calm` (Calm), `breezy` (Breezy), `strong` (Blowing hard) |
| `queue` | `none` (Walk on), `q15` (15 min), `q30` (30 min), `q60` (1 hour+) |
| `note` | free text, whitespace collapsed, cut at 80 |

- A value outside its tuple is dropped. At `base` only `queue` is kept. After that, at least one tap is required; a note alone is refused.
- A note containing `http` or `www.` is refused.
- All rider text goes through `esc()` before it reaches the page, and is never linked.

Row sentence built from the taps (`words`), in the order snow, sight, wind, queue:
- snow: the label and a full stop (`Icy.`);
- sight: `Clear.` / `Flat light.` / `In the cloud.`;
- wind: `Calm.` / `Breezy.` / `Blowing hard.`;
- queue at `base`: `Walk on at the gondola.` / `Gondola queue about 15 min.` / `Gondola queue about 30 min.` / `Gondola queue an hour or more.`;
- queue elsewhere: `No lift queues.` / `Lift queues about 15 min.` / `Lift queues about 30 min.` / `Lift queues an hour or more.`

Place words in a row (`where`): `gondola queue`, `lower down`, `mid mountain`, `up top`.

### 7.2 Where on the mountain

Zone cuts are real breaks in the lift system: about 1600 m (gondola top) and 2200 m (where Plato and Banderitsa 2 begin). The client presets the place from `dots.me`, only when `inBox`:
- within 200 m of the gondola base (lon 23.477267, lat 41.827020, by `metres()`): `base`;
- otherwise under 1050 m: no preset (the whole town is below 1050 m and inside the map);
- under 1550 m: `low`; under 2200 m: `mid`; else `top` (by `heightM()`).

No new location request is made and nothing about location is sent to the server.

### 7.3 One per rider, and limits

- Signed-in crew member only (`crew.current_rider()`); otherwise 403 with `join: true`.
- One live report per rider per place: the older one gets status `off`.
- 12 posts per rider per Bansko day, counted from `snow_reports` (replaced rows included).
- Route limits by address: `GET /map/conditions.json` 400 an hour; `POST /map/conditions/<what>` 60 an hour.
- Take your own down any time (`off`).
- Rows are never deleted.

### 7.4 Ageing

- `expires_at` is the next Bansko midnight as naive UTC: `datetime.combine(at.date() + timedelta(days=1), time(0), tzinfo=BANSKO)`, then to UTC. Not `now + 24 h`; the two differ by an hour on the March change.
- Live means `status == 'live'` and `expires_at > utc(at)`. So only today's show.
- A report's clock is the newer of its `created_at` and its newest "Still true".
- Shelf life from that clock: queue 45 min, wind 120 min, sight 120 min, snow 240 min.
- A row is stale once every tap it holds is past its shelf life. The payload carries that moment (`stale`, epoch seconds), so the phone can fold a row under `Earlier today` without a reload. Stale rows stay there until midnight.
- Age text: `just now` under 1 minute; `N min ago` under 60; then the Bansko clock time from the server (`at 10:40`). The client counts minutes from the payload's own `now`, so a wrong phone clock does not matter, and it does no time zone maths.

### 7.5 The chip, in order

The first rung that applies wins.

1. From 16:00: the lead day's first clause short with `Tomorrow: ` (or rung 6 or 7). Rider rows stay in the box.
2. L1: `Gondola shut`.
3. W1 or W2: `Storm winds up top` / `Very windy up top`.
4. A fresh rider word (below), with its age.
5. The first forecast clause's short.
6. Forecast usable but words are staff only for this viewer: `−5° up top` (current hour up top; from 16:00, tomorrow's window high with the prefix).
7. Nothing: empty text, and the chip is `hidden`.

`WEATHER_WORDS=staff` removes rungs 3 and 5 for non-staff viewers.

**Rider word.** Eligible facts: the report is live, has no open flag, its clock is 90 minutes old or less, and the fact is inside its shelf life.
- Before 11:00: the newest eligible `base` queue fact.
- Otherwise: the newest eligible report's first present fact in the order snow, sight, wind.
- A queue away from `base` never takes the chip (it will not fit one line); it shows in the box.

Rider phrases, written by hand, 23 characters or fewer: the chip label below, then the row's `where`.

| Fact | Chip label | Example |
|---|---|---|
| powder / groomed / icy / slush | `Powder` / `Groomed` / `Icy` / `Slush` | `Icy up top` |
| clear / flat / cloud | `Clear` / `Flat light` / `Cloud` | `Flat light mid mountain` |
| calm / breezy / strong | `No wind` / `Breezy` / `Windy` | `Windy up top` |
| base queue | | `Walk on at the gondola` / `Gondola queue 15 min` / `Gondola queue 30 min` / `Gondola queue an hour` |

The chip is two spans: the phrase (cut with an ellipsis if it must be) and ` · 20 min ago`, which is never cut. The payload also carries `until` (the end of the 90 minutes or the fact's shelf life, whichever is first) and `calm` (what rungs 5 to 7 give). When `until` passes, the phone swaps to `calm` on its own.

The note never reaches the chip or the heading. A rider's word never rewrites the forecast sentences.

### 7.6 Still true / It has changed

- `Still true` (`what=same`): one backer row per rider per report, not on your own. Tapping again moves its time forward. It resets the report's clock and counts in `more`.
- `It has changed`: client only. Opens the form with that row's place set. Nothing is taken down by votes; the newer report sits above the old one and takes the chip. The label differs from the run panel's "Not any more" on purpose, because there that tap can take a report down.

### 7.7 Flag and pull (existing `MemberReport` flow, kind `snow`)

- `what=flag` calls `conditions.flag(rider, id)`. It returns False (404 `That report has gone.`) unless the row is live, not expired, not the rider's own and not a crew row. Then it calls `tricks.report(rider, 'snow', id)`. The liveness check is needed because `tricks.report` looks a target up by id only.
- One open flag: the report leaves the chip, and is left out of `said` for the flagger.
- Three open flags (`HIDE_AT`): status `hidden`, through the existing `else` branch in `tricks.report`.
- Staff keep: status `live`, flags `kept`. Staff pull: status `pulled`, flags `pulled`.
- `staff_set(id, 'live')` works only from `hidden` or `pulled` and only before expiry. It never brings back a report its rider took down or replaced.
- Staff pull from the map: `what=pull`, checked with `_staff()` before the rider check (staff may have no rider cookie).
- `conditions.sweep()` marks open flags on expired snow reports `kept`, so they do not sit in "Flagged by members" for ever. The admin members page calls it before listing.
- Ban: the rider's `live` rows go to `banned`; unban puts them back (the `meetups.on_ban` pattern).

### 7.8 Crew note

`crew = bool(staff)` at post time, as `Meetup.crew` is set. Crew rows sort first, wear the coral outline and the `Crew` pill, show name and note to everyone, and cannot be flagged. Same form, same expiry at midnight.

### 7.9 The ask

Client only. A link in the status line, `How is it up there?`, shown when all hold:
- signed-in member, and the payload's `open` is true (08:30 to 16:00);
- no row of theirs in `said`;
- the status line is showing and its text does not end with `…`;
- `dots.me` is in the box at 1050 m or higher, or they have a live ping of their own (`crew.state.pings`);
- `localStorage['mc-snow-asked']` is not the payload's `date`, or the ask is already up on this page visit.

How it holds its place:
- The date is stored the first time the link is shown. So the ask belongs to one page visit a day.
- `mountain-map.js` rewrites `status.textContent` on every GPS fix. The module watches `#map-where` with a `MutationObserver` (`childList`, and the `hidden` attribute) and puts the link back while the ask is up. It adds nothing when a `[data-snow-ask]` link is already there, so it cannot loop.
- The link is added at the end of the text. On short viewports (604 px tall or less, where the status line is held to two lines) it is added first, so the clamp cannot cut it.
- The link is an `<a href="#map-snow" data-snow-ask>`: the status line's own tap-to-dismiss already ignores links (`mountain-map.js:67`), and `.map-where a` is already coral (`mountain-map.css:109`).
- Tapping it ends the ask, opens the box on the form, with the place preset. Posting a report ends it too.

## 8. Data (new tables only; no column on any existing table)

File: `app/models/conditions.py`, imported in `app/models/__init__.py` so `db.create_all()` sees it.

**`weather_reads`** (`WeatherRead`, single row, `id = 1`, the `CrewSpot` pattern)

| Column | Type | Notes |
|---|---|---|
| `id` | Integer PK | always 1 |
| `body` | Text, nullable | trimmed JSON (section 5) |
| `read_at` | DateTime, nullable | last good read, naive UTC |
| `tried_at` | DateTime, nullable | last attempt (the throttle) |
| `failed` | Boolean, not null, default False | last attempt failed or did not finish |

**`snow_reports`** (`SnowReport`)

| Column | Type | Notes |
|---|---|---|
| `id` | Integer PK | |
| `rider_id` | Integer FK `crew_riders.id`, not null, index | `rider` relationship, `lazy='joined'` |
| `place` | String(8), not null | base / low / mid / top |
| `snow`, `sight`, `wind`, `queue` | String(8), nullable | section 7.1 |
| `note` | String(80), nullable | |
| `crew` | Boolean, not null, default False | |
| `status` | String(8), not null, default `'live'` | live / off / hidden / pulled / banned |
| `created_at` | DateTime, not null | set from `utc(at)` in `post()` |
| `expires_at` | DateTime, not null, index | next Bansko midnight, naive UTC |

`backs` relationship to `SnowBack`, `cascade='all, delete-orphan'`, `lazy='selectin'`.

**`snow_backs`** (`SnowBack`): `id`; `report_id` FK `snow_reports.id` `ondelete='CASCADE'`, index; `rider_id` FK `crew_riders.id`, index; `created_at`. Unique `(report_id, rider_id)` named `uq_snow_back`.

**`wind_log`** (`WindLog`, tier C): `id`; `at` DateTime, index; `gust` Float; `shut` String(120).

Flags reuse `member_reports` with `kind='snow'` (fits `String(8)`; "conditions" would not).

## 9. Server

### 9.1 `app/services/conditions.py` (new)

| Name | Does |
|---|---|
| `clock()` | Aware Bansko now. The one seam for tests and the local serve. |
| `utc(at)` | Naive UTC for the database. |
| `key(dt, off)` | The body's hour key for an aware datetime (section 5). |
| `read(payload, at=None)` | Pure parser plus the sanity gate. Returns the stored-body dict, or `{}`. |
| `refresh_if_old()` | The guard only (`TESTING`, `WEATHER_FEED=off`), then `refresh()`. |
| `refresh(at=None)` | Stamp, fetch, gate, save, wind log. Never raises. True when a body was saved. |
| `body(at=None)` | `(dict, read_at)`, or `(None, None)` when missing, unparsable, `v` is not 1, or not usable (5, Fail-safe). |
| `lifts(closed, at)` | `{'gate', 'gondola_shut', 'top_shut', 'shut'}` (6.4). |
| `clauses(body, day, at, lifts)` | Ordered list of `{'head', 'rest', 'short', 'hint_only'}` for one day (6.3). |
| `days(body, at)` | The `days` list (6.1, 6.6). |
| `post(rider, data, staff=False, at=None)` | `(row, message)` or `(None, why)`. |
| `same(rider, report_id, at=None)` | Still true. Row or None. |
| `off(rider, report_id, at=None)` | Own takedown. True or False. |
| `flag(rider, report_id, at=None)` | Liveness, own and crew checks, then `tricks.report`. True or False. |
| `staff_set(report_id, status, at=None)` | `'pulled'` from any live row; `'live'` only from `hidden` or `pulled` before expiry; closes the flags. |
| `sweep(at=None)` | Open flags on expired snow reports become `kept`. |
| `on_ban(rider, banned)` | Clone of `meetups.on_ban`. |
| `sentence(row)` | The row's `words` (7.1). Also passed to the admin template. |
| `live(rider=None, staff=False, at=None)` | The `said` list (per-viewer names and notes; flagged-by-me left out) and the chip's rider word. |
| `now(rider=None, staff=False, closed=(), at=None)` | The whole payload (9.3). Database only. Never raises. |
| `today_rows(at=None)` | Every report made since Bansko midnight, any status, for the admin table. |
| `board()` | `{'read_at', 'tried_at', 'failed'}` for the admin sentence. |
| `FORM`, `WORDS` | The form definition and every label the JS draws (9.4). |

`now()` never raises, because the `/map` page render calls it. It builds three parts, each inside its own `try / except Exception` (roll back, log a warning, fall to the empty value): riders (`said` and the rider word), lifts, forecast. A forecast bug cannot hide reports, and a broken stored body gives the no-forecast payload, not a 500.

Wind log (tier C), inside `refresh()` after a good save: when the lift gate is open, add one `WindLog(at, gust=raw top gust this hour, shut=','.join(...))` of Plato, Banderitsa 2, Todorka and the two gondola stages that are closed.

### 9.2 Other server edits

- `app/services/tricks.py:173` and `:234`: replace the hard-coded `SpotClip if kind == 'clip' else Meetup` with `FLAGGED = {'clip': SpotClip, 'meetup': Meetup, 'snow': SnowReport}` built inside the functions or at module end to avoid an import loop. The test `kind in ('clip', 'meetup')` becomes `kind in FLAGGED`. Do not call it `KINDS`; `crew.py` has a `KINDS` with another meaning.
- `app/services/crew.py:128-130`: `ban()` also calls `conditions.on_ban(rider, yes)`.
- `app/routes/main.py:292`: `signin=None if (staff or rider or 'snow' in request.args) else _signin_words()`. A shared `/map?snow` link must not get the sign-in pop-up over the forecast about 1.6 s after load.

### 9.3 Routes (`app/routes/main.py`), cloned from `map_reports`

**`GET /map/conditions.json`** (`main.map_conditions`, `@limiter.limit('400 per hour')`)
Calls `conditions.refresh_if_old()`, then returns `conditions.now(rider, _staff(), closed=rider_reports.closed_now(rider)['closed'])`. `Cache-Control: no-store`. It does not call `lift_status.refresh_if_old()`.

Payload (also the body of every successful POST, plus `"message"`):

```json
{
  "date": "2026-12-24",
  "now": 1798102200,
  "clock": "10:50",
  "open": true,
  "tomorrow": false,
  "chip": {"text": "Icy up top", "said": true, "at": 1798101000, "when": "20 min ago", "until": 1798106400},
  "calm": "10 cm forecast up top",
  "line": "About 10 cm forecast up top overnight.",
  "hints": ["Rain in town, snow from the gondola top up.",
            "Strong wind up top, gusts near 60 km/h. The top chairs may stop.",
            "Wind picks up around 1 pm."],
  "shut": "The Todorka chair is shut right now.",
  "days": [
    {"name": "Today", "sum": "−5° up top now · about 10 cm · windy",
     "rows": [
       {"label": "Up top · 2500 m", "temp": "−5°", "words": "Feels like −12°. Snowing. About 10 cm forecast. Strong wind, gusts near 60 km/h. In the cloud."},
       {"label": "Mid mountain · gondola top, 1600 m", "temp": "−1°", "words": "Snowing. About 5 cm forecast. Breezy."},
       {"label": "Town · 990 m", "temp": "3°", "words": "Rain. Light wind."}
     ]},
    {"name": "Fri", "sum": "−9° to −4° up top · about 10 cm · breezy", "rows": ["..."]}
  ],
  "read": {"at": 1798101000},
  "said": [
    {"id": 41, "who": "Kev and 1 more", "crew": false, "place": "top", "where": "up top",
     "at": 1798101000, "clock": "at 10:30", "stale": 1798115400,
     "words": "Icy. Flat light. Blowing hard.", "note": "Left side of Plato is scraped",
     "more": 1, "mine": false, "backed": false}
  ]
}
```

Field rules:
- `date`: Bansko date. `now`: epoch seconds of the server's clock. `clock`: Bansko time, for the no-signal line.
- `open`: 08:30 to 16:00 (the ask). `tomorrow`: true from 16:00.
- `chip`: `text` is `""` when there is nothing (the chip is hidden). `said` is true for a rider's word; then `at`, `when` and `until` are set, otherwise `at` and `until` are `null` and `when` is `""`. `when` is the age at serve time, for the server-rendered chip.
- `calm`: rungs 5 to 7 of 7.5, as text (`""` for hidden).
- `line`: always set. With no usable forecast, or with words staff-only for this viewer: the gondola sentence, else the newest fresh rider phrase with a full stop, else the no-reports line.
- `hints`: at most 3. `[]` with no usable forecast or when words are staff-only for this viewer.
- `shut`: the chairs sentence or `""`.
- `days`: up to 4 (3 from 16:00), each with exactly 3 `rows` in the order top, mid, town. Names: the first is `Today` or `Tomorrow`; the rest are `%a` (`Fri`). `[]` with no usable forecast. The client opens `days[0]`.
- `read`: `{"at": epoch}` of the last good read, or `null`. The client builds the foot line from `WORDS`.
- `said`: crew first, then newest clock first.
  - `who`: member or staff viewer: the name, with `and N more` when backed; `You` (and `You and 1 more`) when `mine`; visitor: `A rider` or `2 riders`. Crew rows always carry the name.
  - `note`: `""` for a visitor unless the row is crew.
  - `at`: the row's clock. `clock`: `at 10:30`. `stale`: when the row goes stale.
  - `backed`: this viewer tapped Still true. `more`: number of backers.

**`POST /map/conditions/<what>`** (`main.map_conditions_do`, `@limiter.limit('60 per hour')`)

| `what` | Body | Success message | Failure |
|---|---|---|---|
| `post` | `{"place": "top", "snow": "icy", "sight": "flat", "wind": "strong", "queue": "", "note": "..."}` | `Thanks. Riders can see it now.` | 400 with the reason from 4.4 |
| `same` | `{"report": 41}` | `Thanks.` | 404 `That report has gone.` |
| `off` | `{"report": 41}` | `""` | 404 `That report has gone.` |
| `flag` | `{"report": 41}` | `Thanks. Dan or Kevin will look at it.` | 404 `That report has gone.` |
| `pull` | `{"report": 41}` (staff only, checked first) | `Pulled.` | 404 for a non-staff caller or a missing row |
| anything else | | | `abort(404)` |

Not signed in (all but `pull` by staff): `403 {"error": "Sign in to the crew map first.", "join": true}`. Every reply carries `Cache-Control: no-store`. `report` ids are accepted only when `isinstance(x, int)`.

### 9.4 Page config (in `mountain_map()`)

```python
config['conditions'] = {
    'js': url_for('static', filename='js/mountain-snow.js', v='map-1'),
    'url': url_for('main.map_conditions'),
    'do': url_for('main.map_conditions_do', what='WHAT'),
    'form': conditions.FORM,
    'words': conditions.WORDS,
    'now': conditions.now(rider, staff, closed=config['closed']),
}
```

and pass `snow=config['conditions']['now']` to the template. Database only; no outside read here.

`FORM`:

```json
{"places": [["base", "Gondola queue"], ["low", "Lower down"], ["mid", "Mid mountain"], ["top", "Up top"]],
 "rows": [{"key": "snow", "label": "Snow", "options": [["powder", "Powder"], ["groomed", "Groomed"], ["icy", "Icy"], ["slush", "Slush"]]},
          {"key": "sight", "label": "Visibility", "options": [["clear", "Clear"], ["flat", "Flat light"], ["cloud", "Cloud"]]},
          {"key": "wind", "label": "Wind", "options": [["calm", "Calm"], ["breezy", "Breezy"], ["strong", "Blowing hard"]]},
          {"key": "queue", "label": "Queues", "options": [["none", "Walk on"], ["q15", "15 min"], ["q30", "30 min"], ["q60", "1 hour+"]]}],
 "note": {"hint": "Plato is scraped, Shiligarnik is good", "max": 80}}
```

`WORDS` (a flat dict; the module reads every label from it):

| Key | Text |
|---|---|
| `say` | `Say how it is` |
| `send` | `Send it` |
| `back` | `Back` |
| `where` | `Where are you` |
| `dot` | `From your dot on the map.` |
| `now_q` | `What is it like now?` |
| `add_line` | `Add a line` |
| `still` | `Still true` |
| `changed` | `It has changed` |
| `flag` | `Flag it` |
| `flag_sure` | `Flag this for Dan and Kevin to look at?` |
| `down` | `Take it down` |
| `pull` | `Pull it` |
| `pull_sure` | `Pull this report?` |
| `crew` | `Crew` |
| `earlier` | `Earlier today` |
| `none` | `No word from the hill yet today.` |
| `none_late` | `Nobody reported today.` |
| `signin` | `Sign in to say how it is up there.` |
| `ask` | `How is it up there?` |
| `just_now` | `just now` |
| `min_ago` | `{n} min ago` |
| `read_min` | `Forecast from {n} min ago.` |
| `read_hour` | `Forecast from an hour ago.` |
| `read_old` | `This forecast is {n} hours old.` |
| `no_forecast` | `No forecast just now.` |
| `foot` | `The forecast is a guess and a report is one rider's view. Follow the resort's signs and ski patrol.` |
| `credit` | `Weather data by Open-Meteo.com` |
| `credit_url` | `https://open-meteo.com/` |
| `offline` | `No signal. This is from {t}.` |
| `oops` | `That did not work. Try again.` |
| `no_signal` | `No signal just now. Try again.` |

No key in this config may be named `clips`, `claim` or `pick` (`tests/test_admin_only_dec13.py` forbids those strings in a visitor's page).

## 10. Front end

### 10.1 Files

| File | Change |
|---|---|
| `app/templates/mountain_map.html` | chip, box, two sentences in the note, version bumps |
| `app/static/css/mountain-map.css` | about fifteen rules, ASCII only |
| `app/static/js/mountain-map.js` | four small edits |
| `app/static/js/mountain-snow.js` | new module, `v='map-1'` (the string is in `main.py`; BACKEND bumps it on request) |
| `app/templates/privacy.html` | one sentence |

### 10.2 Template

- First child of `.map-says` (line 21), guarded so the page renders before the back end lands:
  ```html
  {% if snow %}<button type="button" id="map-snow-open" class="map-snow-chip{% if snow.chip.said %} is-said{% endif %}" aria-controls="map-snow" aria-expanded="false"{% if not snow.chip.text %} hidden{% endif %}><span>{{ snow.chip.text }}</span><span>{% if snow.chip.when %} · {{ snow.chip.when }}{% endif %}</span></button>{% endif %}
  ```
- After `#map-trick` (line 28): `<div id="map-snow" class="map-crew" hidden></div>`
- No new `<h1>` or `<h2>` in the template (`test_headings_in_order`). The box heading is drawn by JS.
- In `p.map-note`, after the pings sentence, add: `A snow report you post shows your name to signed-in crew members for the rest of that day, and we keep the report.` At the end of the note add the Open-Meteo credit link (section 5). Keep `It is not for navigation or safety.` and `for 30 minutes` untouched.
- The same snow-report sentence goes in the `data-privacy-item="ping"` paragraph of `privacy.html`; keep the pinned phrase "rider name and email address you type".
- Bump `css/mountain-map.css` to `map-19` and `js/mountain-map.js` to `map-18`. `signin-box.css` and `signin.js` stay.

### 10.3 `mountain-map.js` edits

1. **Before line 16** (the terrain `await`), so the chip works while the terrain loads and without a sign-in:
   ```js
   const snow = cfg.conditions && $('map-snow-open') ? import(cfg.conditions.js).then(m => m.start({cfg, $})).catch(error => console.warn('Conditions unavailable', error)) : null;
   ```
2. **Inside the crew chain, after line 816:** `const s = await snow; if (s) { s.join({...api, crew}); window.__map.snow = s; }`. If the crew module never loads, the box still reads.
3. **Line 821:** add `'map-snow'` to the `boxes` array (one at a time, leave full screen, scroll to it, all for free).
4. **`size()` (line 532):** swap `.map-says` for `.map-says>:not([hidden])` in the selector, so only the chip and a showing status line hide run names, not the whole strip.

Known limit, accepted: `size()` runs at start and on a stage resize, so a chip whose text grows later is not re-measured until then.

### 10.4 `mountain-snow.js` (new)

`export function start({cfg, $})` returns `{join, load, open, get data()}`.

- **Early start.** `start` runs before the 3D map and before the crew module. It has its own one-line `esc` (same body as `mountain-map.js:177`, which is not yet defined that early) and a token from `meta[name=csrf-token]`.
- **`join({crew, dots, heightM, metres, inBox, status})`** arrives later and switches on the parts that need them: the sign-in block, posting, the place preset, the ask, the `crew.on` listener.
- **State:** `data` (starts as `cfg.conditions.now`), `skew` (payload `now` minus the phone's clock, taken on each load), `view` (`list` or `form`), `form` (pressed chips, the typed note, whether the line is open), `msg`, `offline`, `asking`.
- **`post()`:** copied from `mountain-members.js:14-21` with the busy guard, but it returns `{error, join: data.join === true}` on a refusal (the original drops `join`). `typing()` and `oops()` copied from `:22-23`.
- **`load()`:** GET `cfg.conditions.url`. Success: set `data` and `skew`, clear `offline`, `paint()`. Failure: set `offline`, `paint()`; data stays.
- **`paint()`:** runs after each load and once a minute.
  - Chip: phrase, the `is-said` class, the age span, `hidden` when the text is empty.
  - When `chip.until` has passed, show `calm` instead.
  - Then `draw()`.
- **`draw(force)`:** returns if the box is hidden, or if a field is being typed in and not forced.
  - List view: the no-signal line, `<h2 class="map-snow-line">`, hints, chairs sentence, message line, fresh rows, the `Earlier today` opener with stale rows, the button or the sign-in block, day rows, foot with the credit link.
  - Form view: 4.4.
  - A forced redraw after an error keeps the pressed chips and the typed note (they live in `form`).
- **Ages:** under 1 minute `just_now`; under 60 `min_ago`; else the row's `clock`. All from `data.now`, `skew` and the row's `at`.
- **Chip click:** toggle `box.hidden`, set `aria-expanded`, `draw(true)`, `load()`. Before the map is ready (`!window.__map?.ready`) the module scrolls the box into view itself, because the boxes observer does not exist yet.
- **Loads:** once after start (this is what triggers the forecast read), on open, after each post, on `visibilitychange` when the last load is 10 minutes old or more, and on a 10-minute timer that skips when `document.hidden`. It stays off the 20-second crew poll.
- **`crew.on(fn)`:** `load()` when `state.me` flips (names appear without a reload). `load()` when `JSON.stringify(state.closed)` differs from the last one seen, and once on the first crew state; this is how a fresh lift read reaches the box without waiting 10 minutes. Then re-check the ask.
- **Visitor:** `<div data-signin></div>` and, once joined, `crew.signIn(el, words.signin)`.
- **A 403 with `join`:** show the error in the message line and draw the sign-in block.
- **`?snow`** in the address opens the box at start.
- **The ask:** 7.9.
- **Words and escaping:** everything from the server goes through `esc()`. No rider-facing word is typed in this file; all come from `cfg.conditions.words` and `cfg.conditions.form`.

### 10.5 CSS: existing classes reused, and new rules

Reused as they are:
- `.map-crew` shell, `p`, inputs;
- `.exp-button` with no `type` attribute (to dodge `public.css:70`);
- `.map-crew-ask` for the crew row outline; `.map-meet-crew` pill;
- `.map-link` text buttons (Back, Flag it, Take it down, Pull it);
- `.map-tag-add` underlined opener (Earlier today, Add a line);
- `.map-crew-out` for the day rows;
- `.map-crew-none` and `.map-crew-small` for the empty line and the foot;
- `.map-crew-error`; `.map-report-msg` for the message line;
- the mono small-label recipe for row labels and height labels.

New (ASCII only; two-class selectors where `public.css` would win):
- Add `.map-snow-chip` to the `.map-where,.map-caption` skin group (`:100`) and to its `::before` dot (`:101`).
- `.map-says .map-snow-chip{display:flex;align-items:center;justify-self:start;max-width:100%;min-height:44px;text-align:left;white-space:nowrap;cursor:pointer}` and, after it, `.map-says .map-snow-chip[hidden]{display:none}`.
- `.map-snow-chip span:first-child{min-width:0;overflow:hidden;text-overflow:ellipsis}` and `.map-snow-chip span:last-child{flex:none}`.
- Dot: `var(--ink)` by default, `var(--coral)` under `.is-said`. No animation.
- Open: `.map-says .map-snow-chip[aria-expanded=true]` white pill with plum text and a plum dot, as the dock pills at `:54`.
- Short phones: `@media(max-width:900px) and (max-height:604px){.map-where{display:-webkit-box;-webkit-box-orient:vertical;-webkit-line-clamp:2;overflow:hidden}}`. `.map-where[hidden]` at `:105` still wins. No `:has()`.
- Heading: `.map-crew .map-snow-line{margin:0 0 10px;font:800 clamp(1.25rem,2.6vw,1.7rem)/1.22 Montserrat,sans-serif;letter-spacing:-.025em;text-wrap:balance;max-width:28ch}`. The stock `.map-crew h2` is display type built for one or two words.
- Chips: add `.map-snow-pick button`, its hover and its `[aria-pressed=true]` to the selector group at `:226-229`, plus `.map-snow-pick button{padding:6px 12px}`. Put `class="map-snow-pick"` on each option group and on the Still true / It has changed pair. Scoping by the wrapper keeps the rule off `Send it`.
- `.map-crew .map-snow-said`: plain list, `display:grid;gap:10px;max-width:720px`; `.map-snow-flag{display:block;margin-left:auto}` puts `Flag it` on its own line at the right, away from the two chips.
- `.map-snow-days button[aria-expanded=true]{box-shadow:inset 3px 0 0 var(--coral)}`.
- `.map-crew .map-snow-now`: the three height rows (label left, temperature right, words under); three columns at `min-width:901px`.

## 11. Admin

- `app/routes/admin.py` `members()`:
  - actions `pull-snow` and `keep-snow` call `conditions.staff_set(number, 'pulled' | 'live')` and flash `Report pulled.` / `Report is back up.`;
  - call `conditions.sweep()` before `tricks.waiting_reports()`;
  - pass `said=conditions.sentence` and (tier C) `snow_today=conditions.today_rows()`.
- `app/templates/admin/members.html`:
  - "Flagged by members": a third branch before the `{% else %}`, `{% elif r.kind == 'snow' %}`, showing `Snow report: {place}, {said(r.target)} "{note}"` and the poster. The existing `'pull-' ~ r.kind` buttons then work unchanged. Update the intro sentence to say snow reports too, and that one flag already takes a report off the map's top line.
  - Tier C: new panel `id="snow"`, `<h2>Today on the hill.</h2>`, one explaining paragraph, table: What, Where, By, Posted (UTC), Status. `Pull it` for a live row; `Put back` only for `hidden` or `pulled` (as the Meetups panel, `:32`). Empty line: `No reports today.`
- `app/routes/admin.py` `crew_map()` (line 237): add `weather=conditions.board()` to the `render_template` call.
- `app/templates/admin/crew_map.html`: one sentence: when the forecast was last read (UTC), whether the last try failed, and the setting names `WEATHER_FEED` and `WEATHER_WORDS`.
- No new admin route, so `test_admin_only_dec13.py:144-164` needs no change.

## 12. Tests

Commands (cwd must be the worktree):

```bash
cd /c/Users/Dan/dan_file/white-rabbit-conditions && /c/Users/Dan/dan_file/white-rabbit/.venv/Scripts/python.exe -m pytest tests/test_conditions.py -q -p no:cacheprovider
cd /c/Users/Dan/dan_file/white-rabbit-conditions && /c/Users/Dan/dan_file/white-rabbit/.venv/Scripts/python.exe -m pytest -q -p no:cacheprovider
/c/Users/Dan/dan_file/white-rabbit/.venv/Scripts/python.exe C:/Users/Dan/dan_file/white-rabbit-conditions/scripts/check_wording.py
```

Baseline: 661 passed; wording 0 banned words.

New file `tests/test_conditions.py`, fixture `tests/fixtures/weather.json` (one real reply from the exact URL in section 5, fetched once with the generic User-Agent).

Helpers:
- `member()` and `google_on()` from `tests/members_help.py`; `login()` from `tests/test_functional_admin.py`; `g.pop('_login_user', None)` before a rider acts after staff.
- Every test that depends on time does `monkeypatch.setattr(conditions, 'clock', lambda: FIXED)`.
- Outside reads are faked with `monkeypatch.setattr(requests, 'get', ...)` (the `Reply` pattern, `tests/test_members.py:39-48`) and call `conditions.refresh()` directly.

Forecast:
- `test_the_four_tables_exist` (`{'weather_reads','snow_reports','snow_backs','wind_log'} <= set(db.metadata.tables)`)
- `test_read_parses_three_heights_from_fixture`
- `test_read_keeps_the_offset_and_the_format_number`
- `test_read_rejects_missing_height`
- `test_read_rejects_null_and_absurd_values`
- `test_refresh_if_old_never_fetches_under_testing_or_when_off`
- `test_refresh_saves_body_and_read_at_on_200`
- `test_refresh_keeps_old_body_on_429_timeout_and_bad_json`
- `test_failed_read_retries_after_ten_minutes_not_thirty`
- `test_killed_read_retries_after_ten_minutes` (stamp, no save)
- `test_second_caller_skips_while_the_stamp_is_fresh`
- `test_values_follow_the_clock_not_the_position`
- `test_keys_hold_across_the_march_clock_change` (hand-made body over 2027-03-28)
- `test_forecast_shows_to_24_hours_while_it_covers_the_lead_day`
- `test_day_without_full_riding_hours_is_left_out`
- `test_now_survives_a_broken_body` (garbage JSON, missing keys, empty arrays, wrong `v`; `/map` is 200 and `said` still shows)

Sentences (hand-made bodies, fixed clock):
- `test_round_first_then_compare` (−0.4, 54.6, 79.6, 2.5, 14.5)
- `test_wind_clauses_at_54_55_80_100_say_km_h`
- `test_wind_rest_drops_when_top_chairs_or_gondola_shut`
- `test_wind_picks_up_only_when_two_hours_off`
- `test_rain_or_snow_by_place_every_combination` (all 27 triples)
- `test_light_snow_is_not_rain` (0.8 cm snow, 1.14 mm precipitation, −8°)
- `test_overnight_snow_only_before_noon_and_from_midnight_without_yesterday`
- `test_icy_morning_only_before_eleven_and_needs_yesterday`
- `test_filler_line_when_fewer_than_two_clauses`
- `test_lead_day_at_1559_1600_1629_2000_2359_0010`
- `test_heading_is_one_sentence_and_46_characters_or_fewer`
- `test_forecast_shorts_fit_24_and_likely_keeps_its_word`
- `test_day_summary_is_50_characters_or_fewer`
- `test_gondola_sentence_only_in_gate_hours_with_a_fresh_read` (seed with `lift_status.save({...})`, then set the stamp's `updated_at`)
- `test_chairs_sentence_one_three_many_and_silent_when_all_shut`
- `test_every_sentence_passes_the_wording_rules` (every string the tables can produce, `FORM` labels, every `WORDS` value and all messages, through `tests/page_words.check_words` and the banned list in `scripts/check_wording.py`)
- `test_forecast_never_says_fell_new_powder_or_safe`
- `test_words_setting_staff_hides_sentences_from_riders_not_days`

Reports:
- `test_visitor_post_is_403_with_join`
- `test_place_and_one_tap_required`
- `test_base_keeps_only_the_queue`
- `test_link_in_note_refused`
- `test_one_live_report_per_rider_per_place`
- `test_twelve_a_day_cap`
- `test_gone_at_bansko_midnight` (move the clock)
- `test_expires_at_is_next_bansko_midnight_at_2330_and_on_the_march_change`
- `test_take_your_own_down`
- `test_still_true_not_on_your_own_refreshes_clock_and_counts`
- `test_stale_stamp_queue_45_wind_120_snow_240`
- `test_stale_row_stays_in_said_until_midnight`
- `test_rider_phrases_are_23_characters_or_fewer` (all 34)
- `test_chip_prefers_fresh_rider_word_and_falls_back_after_90_min`
- `test_chip_takes_base_queue_before_eleven`
- `test_queue_away_from_base_never_takes_the_chip`
- `test_gondola_shut_and_storm_hold_the_chip_over_a_rider_word`
- `test_chip_is_tomorrow_from_1600`
- `test_chip_is_empty_when_there_is_nothing`
- `test_visitor_sees_no_name_and_no_note_but_crew_named`
- `test_crew_flag_set_only_for_staff_and_sorted_first`

Flags, staff, ban:
- `test_one_flag_leaves_chip_and_hides_for_flagger`
- `test_three_flags_hide`
- `test_flag_your_own_is_404`
- `test_flag_on_expired_off_or_pulled_is_404`
- `test_crew_row_cannot_be_flagged`
- `test_staff_pull_on_map_and_stranger_pull_is_404`
- `test_admin_pull_and_keep_snow`
- `test_put_back_only_from_hidden_or_pulled`
- `test_flags_on_expired_reports_are_swept`
- `test_ban_hides_and_unban_restores`
- `test_clip_and_meetup_flags_still_work` (the dict change)

Page and log:
- `test_map_carries_conditions_config_chip_and_box`
- `test_conditions_json_shape_for_visitor`
- `test_visitor_page_still_lacks_staff_words`
- `test_snow_link_gets_no_sign_in_box`
- `test_wind_log_row_on_good_read` (tier C)

Edits to existing tests:
- `tests/test_members.py:69-81`: add `/map/conditions/post` to the name-only-rider list.
- `tests/test_page_map.py` `MAP_IDS`: add `map-snow-open` and `map-snow`.
- `tests/test_map_gestures.py:13`: pin `map-18`.

Not caught by any test (CSRF and rate limits are off in tests): the `X-CSRFToken` header and the two limits. Only the production-mode serve in J2 proves them.

## 13. Not in this build

- Yesterday's last report at breakfast: amends "only today's reports show"; needs Dan (question 2).
- "Mid mountain" as the lead place while the top chairs are shut: the gate opens at 09:00, so the chip would flip from "up top" to "mid mountain" mid-morning; wait for the page watch (B10) and a week of use.
- Any lift word before 09:00: nobody has seen what the resort page shows then (question 5).
- Resort's snow on the ground: needs a second parser and a saved test page; the resort page gives no date for the figure.
- One row of conditions in a run's own panel: good, but a second surface in `mountain-map.js`.
- Calendar-based gondola queue hint: regulars know it; a real queue report is the product.
- "Softens late morning", ski road home hints: low-confidence cut-offs; write them once rider taps can check them.
- Snow start time ("Snow starts around 2"): another way to be wrong.
- Pick of the next days: day 3 is where the models disagree most.
- Votes taking a report down: with zero to two reports a day the votes rarely meet.
- One-tap snow chips on the status line: wait to see whether riders answer the ask.
- Share button: the `?snow` link already covers pasting.
- Mountain camera links: point at the lift company; touches the naming rule.
- Weather pills on the 3D mountain: labels already fight for room at the gondola top.
- Second forecast source (MET Norway): no gusts or snowfall in cm, and it requires a User-Agent naming the site.
- A rider "Clear" overriding the forecast's "In the cloud": wanted, but needs a merge rule.
- Unflag: staff "Keep it" already clears a wrong flag.
- Email snow alerts, a public snow-report page, photos, per-run reports, points, any avalanche rating, powder score.

## 14. Open questions for Dan

1. **Forecast licence.** Open-Meteo's free tier says "non-commercial only" and lists "promotional activities" as commercial. A community front for a business is a grey area. The stated worst case is a block without notice, not a bill, and the box then runs on lifts and riders. Go, or keep `WEATHER_FEED=off` on live until you decide? My recommendation: go.
2. **Breakfast.** May yesterday's last report show until today's first one lands, marked "Yesterday, 3 pm"? It is the best surface clue at 7:30, but it bends "only today's reports show". Left out until you say.
3. **Visitors and names.** Visitors see the taps but not the rider's name or their free line (crew rows excepted). Members see both. Say if you want it more open.
4. **First days.** Launch with the forecast sentences visible to you and Kevin only (`WEATHER_WORDS=staff`) for three riding days, compare them with the hill, then switch on for everyone? Riders get the day rows, lift words and rider reports from day one either way. My recommendation: yes.
5. **Before 9.** The box says nothing about lifts until 09:00, because nobody has checked what the resort page shows before opening. Fine for now, or do you want a line then (and which)?

---

# Build plan

Two builders work at once against sections 9.3 and 9.4, which are fixed. Each task is one behaviour with its own proof. Evidence goes under `C:/Users/Dan/dan_file/.runs/2026-12-24-crew-conditions/evidence/`.

## File ownership

| BACKEND builder | FRONTEND builder |
|---|---|
| `app/models/conditions.py` (new) | `app/templates/mountain_map.html` |
| `app/models/__init__.py` | `app/templates/privacy.html` |
| `app/services/conditions.py` (new) | `app/static/css/mountain-map.css` |
| `app/services/tricks.py` | `app/static/js/mountain-map.js` |
| `app/services/crew.py` | `app/static/js/mountain-snow.js` (new) |
| `app/routes/main.py` (incl. the module's `v=` string, bumped on request) | `tests/test_page_map.py` |
| `app/routes/admin.py` | `tests/test_map_gestures.py` |
| `app/templates/admin/members.html` | run folder `tools/snowshot.mjs` (new, from `tools/mapshot.mjs`) |
| `app/templates/admin/crew_map.html` | |
| `env.example` | |
| `tests/test_conditions.py` (new, incl. the J1 page test) | |
| `tests/fixtures/weather.json` (new) | |
| `tests/test_members.py` | |
| run folder `tools/serve_fixed.py` (new) | |

Neither builder edits the other's files. The seam is the `snow` template variable and `cfg.conditions`; the template guards for `snow` and the import guards for `cfg.conditions`.

Working side by side: FRONTEND starts after B0. If both share one worktree, each leaves only importable, test-passing states on disk, because `check_wording.py` and the page tests render `/map` and import `conditions.py`. If that proves fragile, FRONTEND takes its own worktree cut from B0, sharing the venv at `white-rabbit/.venv` (check free disk space first).

## BACKEND tasks (in order)

| # | Task | Proof |
|---|---|---|
| B0 | Contract stub: `conditions.py` with `FORM`, `WORDS`, a `now()` that returns the 9.3 example, a no-op `refresh_if_old()`; both routes; `config['conditions']`; `snow=`; `signin=None` on `?snow`. | `test_conditions_json_shape_for_visitor` (shape only), `test_snow_link_gets_no_sign_in_box`; whole suite still green. |
| B1 | Models: `WeatherRead`, `SnowReport`, `SnowBack`, `WindLog`; import line in `app/models/__init__.py`. | `test_the_four_tables_exist`. |
| B2 | Fixture: one request to the section 5 URL with the generic User-Agent, saved to `tests/fixtures/weather.json`. `clock()`, `utc()`, `key()`, `read()` with the gate. | the four `test_read_*` tests, `test_keys_hold_across_the_march_clock_change`. |
| B3 | `refresh()` with the conditional stamp, `refresh_if_old()`, `body()` with the 24 h and coverage rule. | the six refresh and retry tests, `test_forecast_shows_to_24_hours_...`, `test_values_follow_the_clock_...`. |
| B4 | Sentences: rounding, `lifts()`, `clauses()`, `days()`, the `WEATHER_WORDS` switch. | all tests under "Sentences". |
| B5 | Reports: `post`, `same`, `off`, `live`, shelf lives, the chip ladder. | all tests under "Reports". |
| B6 | Flags and ban: `FLAGGED` in `tricks.py`, `flag`, `staff_set`, `sweep`, `on_ban`, the call in `crew.ban`. | tests under "Flags, staff, ban" except the admin one. |
| B7 | The real `now()` with its three guarded parts, replacing the stub; `tests/test_members.py` list. | `test_now_survives_a_broken_body`, `test_visitor_post_is_403_with_join`, `test_visitor_page_still_lacks_staff_words`. |
| B8 | Admin: actions, sweep call, flagged branch, the crew-map sentence and its `weather=` keyword. Tier C: the "Today on the hill" panel. | `test_admin_pull_and_keep_snow`, `test_put_back_only_from_hidden_or_pulled`; `tests/test_admin_only_dec13.py` still passes. |
| B9 | `env.example` (`WEATHER_FEED`, `WEATHER_WORDS`, `LIFT_FEED`). Tier C: the wind log. | `env.example` diff; `test_wind_log_row_on_good_read`. |
| B10 | Page watch, on a riding day, not blocking the build: save the resort lifts page at 08:20, 08:50 and 16:20 Bansko time (generic User-Agent, three requests) and write down what each shows for open and closed. Only then may the 6.4 gate be widened. | three saved pages and a note in `EVIDENCE.md`. |

`tools/serve_fixed.py` (BACKEND, needed by J2):
- takes a site folder, port, database folder and a Bansko clock time;
- imports `serve_prod.py`, replaces `conditions.clock` with that fixed time;
- loads the fixture into `weather_reads` with `read_at` at that clock;
- calls `lift_status.save({...})` with the gondola open and Todorka closed, then sets the stamp's `updated_at` to the fixed clock;
- runs the app.

The fixed clock is a day and hour the fixture covers (09:30 for the day states, 17:00 for the tomorrow state).

## FRONTEND tasks (in order)

Develop against B0's stub payload. For the other states, `tools/snowshot.mjs` answers `/map/conditions.json` through Playwright `page.route` from JSON files in the run folder's `scratch/`: empty day (`said: []`), no forecast (`days: []`, `read: null`, `hints: []`), nothing at all (`chip.text: ""`), tomorrow, stale rows.

| # | Task | Proof |
|---|---|---|
| F1 | Template: chip, box, note sentences, version bumps; `privacy.html` sentence; `MAP_IDS`; the `map-18` pin. | `tests/test_page_map.py`, `tests/test_map_gestures.py`, `tests/test_mountain_map.py`, `tests/test_home_signin.py` pass; `check_wording.py` exit 0. |
| F2 | CSS: chip skin, dot, open state, the two-line clamp, heading, chips, rows, day rows, height rows. | a script asserting `isascii()` on the css; shot of the chip at 390x844 and 1440x900. |
| F3 | `mountain-map.js`: the early import, the join line, `boxes`, the `size()` selector. | shot: run names next to the chip on first paint; opening the box shuts the others and leaves full screen; the chip opens the box before `window.__map.ready`. |
| F4 | Module: chip, open and close, heading, hints, chairs sentence, day rows, foot with the credit link, ages ticking, the no-signal line. | shots of the stub states, phone and laptop. |
| F5 | Module: rider rows (crew, mine, visitor), `Earlier today`, Still true, It has changed, Flag it, Take it down, Pull it. | shots as member, visitor and staff. |
| F6 | Module: the form view, place preset, the line opener, messages, visitor sign-in block, the 403 path, `crew.on` loads. | shot of the form at 390x844 with no scroll and a preset place. |
| F7 | Module: the load schedule, `?snow`, the ask (observer, short-phone order, once a day). | shot of `/map?snow` as a visitor with no pop-up; the ask in the status line after "Where am I?"; a second visit the same day shows no ask. |

## JOIN tasks (both sides landed)

| # | Task | Proof |
|---|---|---|
| J1 | `test_map_carries_conditions_config_chip_and_box` (BACKEND writes it); whole suite; wording script. | suite log with its exit code (baseline 661 plus the new tests); wording log, exit 0. |
| J2 | Production-mode serve with `LIFT_FEED=off WEATHER_FEED=off GOOGLE_CLIENT_ID=""` through `tools/serve_fixed.py`, at 09:30 and at 17:00. Shoot visitor, member and staff at 390x844 and 1440x900: chip closed, box open, form, empty day, old forecast, no forecast, nothing at all, crew row, gondola shut, tomorrow. One real post, Still true, flag and pull through the page (proves the `X-CSRFToken` header). Record the time from first paint to a working chip with the network throttled to slow 3G. | shots folder; server log; zero console errors with the content policy on; the timing figure. |
| J3 | Small phones and layout, checked by eye on shots with what was seen written down. Sizes 360x640 and 375x667 as well as 390x844. Check: chip against the tool row; chip plus a clamped status line above the arrow pad on a 420 px stage; the longest heading (`Very strong wind up top, gusts near 85 km/h.`) and the longest chip (`Tomorrow: big snow forecast up top`, `Flat light mid mountain · 59 min ago`); chip in full screen; chip in the no-3D state over the fallback sentence; the fixed social dock against the stage's right edge; the box at 320 px wide; tap spacing between the two row chips and `Flag it`; computed style of the chip (that `public.css` did not restyle it). | notes in `EVIDENCE.md` beside each shot. |
| J4 | After the branch is on a preview, not a builder task: Dan or Kevin walk it once on a real iPhone in Safari and one Android phone (toolbars, gloves, the ask on the hill). | their notes. |

## Known unknowns the builders must settle, not assume

- What the resort page shows for lifts before opening and after closing (B10). The gate stays 09:00 to 15:45 until then.
- `Europe/Sofia` on the live host: `tzdata` is not in `requirements.txt`; meetups already rely on it.
- The Vercel function time limit. The worst case here is a 5 s outside read on top of a cold start; the repo cannot answer whether that fits.
- Whether the edge caches the visitor `/map` page. If it does, the server-rendered chip can be stale until the module's first load lands, which is immediate now that the module starts early.
- All character budgets (34 for a forecast chip, 23 for a rider phrase, 46 for the heading, 50 for a day summary) come from font-size estimates. J3 measures them; change the caps in the tests if the shots say so.
- `-webkit-line-clamp` on the status line with its absolute close mark: read from the CSS, not seen.
- Never send a request to the live site, and keep the generic User-Agent on every outside call.

---

# Critic points not taken (or taken with a change)

- **Bind the chip beside the run-list handlers (`mountain-map.js:206-216`).** Those lines run after the top-level `await` at line 16, so they are no earlier than the 3D build. Taken in spirit: the module is imported before line 16 and reads without the crew module.
- **"Say nothing about lifts when every chair is marked closed."** Taken for the chairs sentence. The gondola sentence still shows inside 09:00 to 15:45: a shut gondola at 11:00 is real whatever the chairs say, and "not open yet" cannot apply in those hours.
- **"L1 and L2 take the chip only when gusts are 55 or more."** L2 is gone as a clause (the other critic's fix). L1 always takes the chip: a shut gondola is the go-or-stay fact in any wind.
- **The ask as a link at the end of the status line, with the date stored when shown.** Taken with two changes forced by the code: the link is put back after each GPS rewrite of the status text for that one page visit, and on short viewports it goes first because the two-line clamp would cut it.
- **Heading capped "near 40 characters".** The cap is 46, because the honest wind head with a unit is 44 (`Very strong wind up top, gusts near 85 km/h.`). At `max-width:28ch` that is two lines.
- **Chip phrases `Groomed runs mid mountain`, and a hard 34-character cap on the whole chip.** `Groomed runs mid mountain` plus an age is 38 characters. Kept `Groomed mid mountain`. The cap is 34 for forecast chips. A rider chip is a phrase of 23 or fewer plus an age that is never cut; `Flat light mid mountain · 59 min ago` is 36, so on a 360 px phone the phrase may lose a letter, by estimate.
- **Chip text for a queue away from the gondola (`Lift queues about 15 min, mid mountain`).** Too long for one line. Those reports never take the chip; they show in the box.
- **Form place label `Mid`.** The same critic's last point asks for one name, `Mid mountain`, everywhere. The place row wraps to two lines at 350 px with either label, so the full name stays.
- **Skip expired snow flags inside `tricks.waiting_reports()` and sweep in `today_rows()`.** Done as one function, `conditions.sweep()`, called by the admin page before it lists. Same result, no write hidden in a read, and it does not depend on the tier C table.
- **Lead figures from the highest open height when the top chairs are shut.** Parked (section 13): with the gate opening at 09:00 the chip would change place names mid-morning. Revisit after B10.
- **Forecast sentences staff-only for the first week.** Built as a switch (`WEATHER_WORDS=staff`), default off, and put to Dan as question 4. Whether the launch waits is his call.

---

# Changed after the review round (25 Dec 2026)

Five reviewers read the finished build. These rules replace the ones above where they differ; the code and tests follow this list.

- **Forecast snow is never said as falling.** The three snow-only place sentences are "Snow forecast all the way down to town." / "Snow forecast from the gondola top up." / "Snow forecast up top." (chips "Snow forecast to town", "Snow forecast above town", "Snow forecast up top"). A height row no longer says "Snowing."; its amount ("About 5 cm forecast.") says it. "Snow forecast up top." is left out when the amount sentence for the day is there.
- **Rain before a little snow.** A height is "rain" when it has 1 mm or more of rain and more of its water is rain than snow; otherwise "snow" from 1 cm.
- **Wind that is two hours or more away says when.** "Strong wind up top from around 1 pm." with the rest "Gusts near 60 km/h. The top chairs may stop."; chip "Windy from 1 pm" / "Very windy from 1 pm" / "Storm winds from 1 pm". It does not hold the chip against a rider's word until it is here. The separate "Wind picks up around ..." hint is gone.
- **One snow figure per screen.** Today's height rows and today's line count only the riding hours still to come. The night before is said once, by the heading. Later days keep night plus day.
- **The night that has passed is in the past tense.** From 06:00 on the day: "About 10 cm was forecast up top overnight."
- **"25 cm or more"**, not "30 cm or more" (the row starts at 25).
- **Icy first thing** needs a real thaw the day before (4° or more at mid mountain) and shows 06:00 to 10:00 only.
- **Slush** from 13:00 reads "Likely slush lower down." (chip "Slush likely lower down").
- **Wind under 25 km/h says nothing** in a row or a day's line.
- **Heading with no forecast sentence:** the rider's fresh word, else the temperature up top, else the no-reports line, else "Nothing new from the hill since 9:30." The foot with no forecast reads "No forecast just now. A report is one rider's view. Follow the resort's signs and ski patrol."
- **Bans:** a ban closes the flags that member left open, and "Keep it" cannot put back a banned member's report.
- **Privacy words** say a snow report shows the part of the mountain picked, and that posting one shares where you are.
- **A forecast reply with a clock offset beyond 14 hours is refused**; a failed read logs why.
- **Page:** a tap gives up after 15 seconds and the box dims while it waits; a failed read is tried again on coming back to the page or back on line; a late read cannot overwrite a newer answer; the first crew state no longer causes a second read; the chip stays while its box is open and hides if its script did not load; focus follows a change of view; the status-line cut leaves the staff "Add a spot here" line whole; "Earlier today" has an arrow.

Looked at and left: short links without "http" in a rider's line (flags and Pull it cover them), a gust figure in a hint under "The gondola is shut right now." (no reason is given for the closure), flags on a report its rider took down (cleared at midnight), `tzdata` (meet-ups already use the same zone on the live host), Google's button reloading on the minute redraw for a visitor.
