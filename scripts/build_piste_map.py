"""Build the mountain map data from OpenStreetMap ski runs and lifts (no runtime API).

  python scripts/build_piste_map.py [saved-overpass.json]

Without a file it asks the public Overpass API. Writes
app/static/experience/terrain/bansko-runs.json: every run grouped by its piste
number, with a plain English name, colour, length and height, and every lift.
Heights come from the committed elevation grid (bansko-height.bin).

Map data (c) OpenStreetMap contributors, ODbL: https://www.openstreetmap.org/copyright
"""
import array
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TERRAIN = ROOT / 'app/static/experience/terrain'
OUT = TERRAIN / 'bansko-runs.json'
QUERY = ('[out:json][timeout:90];(way["piste:type"="downhill"]({s},{w},{n},{e});'
         'way["aerialway"]({s},{w},{n},{e});way(id:72664157,1211660346););out geom tags;')
COLOUR = {'novice': 'green', 'easy': 'blue', 'intermediate': 'red', 'advanced': 'black', 'expert': 'black'}
RANK = ['green', 'blue', 'red', 'black']
LIFT_KIND = {'gondola': 'Gondola', 'chair_lift': 'Chairlift', 'drag_lift': 'Drag lift', 'platter': 'Drag lift',
             'rope_tow': 'Rope tow', 'magic_carpet': 'Magic carpet', 't-bar': 'Drag lift'}
CYRILLIC = dict(zip('абвгдежзийклмнопрстуфхцчшщъьюя',
                    ['a', 'b', 'v', 'g', 'd', 'e', 'zh', 'z', 'i', 'y', 'k', 'l', 'm', 'n', 'o', 'p', 'r', 's', 't',
                     'u', 'f', 'h', 'ts', 'ch', 'sh', 'sht', 'a', '', 'yu', 'ya']))
# Plain English for the names the resort uses (the rest are spelt out letter by letter).
ENGLISH = {'Ски път': 'Ski Road', 'Старата писта': 'The Old Run', 'Банско': 'Ski Road', 'Плато': 'Plateau',
           'Плато 1': 'Plateau 1', 'Плато 2': 'Plateau 2', 'Алберто Томба': 'Tomba', 'Banderitza': 'Banderitsa'}


# The resort's own numbered list (banskoski.com, Lifts and ski slopes): number -> name and colour.
# OpenStreetMap's names for these runs are mixed up (five runs carry "Shiligarnik 1"), so the resort's list wins.
OFFICIAL = {'1': ('Kolarski', 'blue'), '2': ('Banderitsa', 'red'), '3': ('Plato 1', 'blue'), '4': ('Balkaniada', 'red'),
            '4a': ('Link to Todorka', 'red'), '5': ('Shiligarnik 1', 'blue'), '5a': ('Link to Shiligarnik 2', 'blue'),
            '6': ('Todorka', 'red'), '7': ('Stara pista', 'red'), '8': ('Ulen', 'red'), '9': ('Tomba', 'black'),
            '9a': ("Tomba's sleeve", 'black'), '10': ('Shiligarnik 2', 'blue'), '11': ('Plato 2', 'red'),
            '12': ('Strazhite', 'red'), '15': ('Chalin Valog 2', 'red'), '16': ('Chalin Valog 1', 'red'),
            '17': ('Ski road 1', 'green'), '18': ('Ski road 2', 'green')}
# OpenStreetMap still uses the old numbers for the two ski roads (1a and part of 2), and leaves some of the road unnumbered.
OLD_REF = {'1a': '17'}
WAY_REF = {945029795: '17', 605934726: '17', 605934727: '17', 945029796: '17', 472694162: '17', 28007931: '18'}
# Run 17 goes all the way to the gondola station in town, but OpenStreetMap has no piste tagged on two stretches of it.
# These two ways lie on the road's line: way id -> (run, from, to), and only the stretch between the two points is used.
# 72664157 is the lit, groomed track (piste:difficulty easy) across the break above Chalin Valog. 1211660346 is the path
# from the bottom of the drawn road down to the gondola base; the map tags it for mountain bikes, closed to them in winter.
EXTRA = {72664157: ('17', [23.4557, 41.7974], [23.4565, 41.7999]),
         1211660346: ('17', [23.46317, 41.81188], [23.47701, 41.82682])}
RUN_LIFT = {'12': 'Shiligarnik', '17': '', '18': ''}
# Lift names spelt the way the resort spells them.
LIFT_NAME = {'Banderitza 1': 'Banderitsa 1', 'Banderitza 2': 'Banderitsa 2', 'Chalin valog': 'Chalin Valog',
             'Stare kotva': 'Stara kotva', 'Lift Chalin': 'Vlek Chalin', 'Panica A': 'Panitsa A', 'Panica B': 'Panitsa B',
             'Panica C': 'Panitsa C', 'Panica D': 'Panitsa D', 'Banderischka Polyana': 'Banderishka Polyana',
             'Bansko-Chalin Valog': 'Bansko to Chalin Valog', 'Chalin Valog-Bunderishka Polyana': 'Chalin Valog to Banderishka Polyana'}
# Seats, from the resort's lift table.
SEATS = {'Kolarski': 6, 'Todorka': 6, 'Mosta': 4, 'Banderitsa 1': 4, 'Banderitsa 2': 4, 'Shiligarnik': 4, 'Chalin Valog': 4,
         'Plato': 4, 'Tsarna Mogila': 2}


def latin(text):
    out = ''.join(CYRILLIC.get(ch.lower(), ch) if ch.lower() in CYRILLIC else ch for ch in text)
    return ' '.join(word[:1].upper() + word[1:] for word in out.split())


def english(tags):
    name = tags.get('name')
    if not name:
        return ''
    return ENGLISH.get(name) or tags.get('name:en') or latin(name)


def metres(a, b):
    """Distance on the ground between two [lon, lat] points."""
    kx = 111320 * math.cos(math.radians((a[1] + b[1]) / 2))
    return math.hypot((a[0] - b[0]) * kx, (a[1] - b[1]) * 110540)


def off_line(p, pts):
    """How far a point is from a line, in metres, and the place on the line nearest to it."""
    best = (1e9, pts[0])
    kx = 111320 * math.cos(math.radians(p[1]))
    for a, b in zip(pts, pts[1:]):
        ax, ay, bx, by = (a[0] - p[0]) * kx, (a[1] - p[1]) * 110540, (b[0] - p[0]) * kx, (b[1] - p[1]) * 110540
        dx, dy = bx - ax, by - ay
        t = 0 if dx == dy == 0 else max(0, min(1, -(ax * dx + ay * dy) / (dx * dx + dy * dy)))
        d = math.hypot(ax + t * dx, ay + t * dy)
        if d < best[0]:
            best = (d, [round(a[0] + (b[0] - a[0]) * t, 6), round(a[1] + (b[1] - a[1]) * t, 6)])
    return best


def stretch(pts, start, end):
    """The piece of a line between the corners nearest two places."""
    i, j = (min(range(len(pts)), key=lambda k: metres(pts[k], at)) for at in (start, end))
    return pts[i:j + 1] if i <= j else pts[j:i + 1][::-1]


def stitch(runs, lifts, reach=150, close=15):
    """Join up loose ends. OpenStreetMap draws a run as several pieces whose ends do not always meet; an end left
    hanging within reach of its own run, a run beside it, or a lift station is carried on to that place."""
    stations = [lift[end] for lift in lifts for end in ('bottom', 'top')]
    joined = 0
    for run in runs:
        for i, part in enumerate(run['parts']):
            for at in (0, -1):
                p = part['pts'][at]
                own = [off_line(p, other['pts']) for j, other in enumerate(run['parts']) if j != i]
                others = [off_line(p, other['pts']) for r in runs if r is not run for other in r['parts']]
                huts = [(metres(p, s), s) for s in stations]
                if min((d for d, _ in own + others + huts), default=1e9) <= close:
                    continue
                # its own run first, then whatever else is nearest (a neighbour or a station), never further than reach
                target = min(own, default=(1e9, None))
                if target[0] > reach:
                    target = min(others + huts, default=(1e9, None))
                if target[0] <= reach and target[1] != p:
                    part['pts'].insert(0 if at == 0 else len(part['pts']), target[1])
                    joined += 1
    return joined


def chain(parts):
    """Pieces of one colour that meet end to end become one line, so the map draws a run without seams.
    A place where three or more ends meet is a fork and is left alone."""
    parts = [dict(part, pts=list(part['pts'])) for part in parts if len(part['pts']) > 1]
    while True:
        ends = {}
        for part in parts:
            if part['pts'][0] == part['pts'][-1]:
                continue                       # a loop stays as it is
            for at in (0, -1):
                ends.setdefault(tuple(part['pts'][at]), []).append((part, at))
        pair = next((v for v in ends.values() if len(v) == 2 and v[0][0] is not v[1][0]
                     and v[0][0]['colour'] == v[1][0]['colour']), None)
        if not pair:
            return parts
        (a, a_at), (b, b_at) = pair
        first = a['pts'] if a_at == -1 else a['pts'][::-1]
        second = b['pts'] if b_at == 0 else b['pts'][::-1]
        a['pts'] = first + second[1:]
        parts = [part for part in parts if part is not b]


class Heights:
    def __init__(self):
        self.meta = json.loads((TERRAIN / 'bansko-height.json').read_text(encoding='utf-8'))
        self.data = array.array('H')
        self.data.frombytes((TERRAIN / 'bansko-height.bin').read_bytes())
        self.w, self.h = self.meta['width'], self.meta['height']

    def at(self, lon, lat):
        west, south, east, north = self.meta['bbox']
        u = min(max((lon - west) / (east - west), 0), 1) * (self.w - 1)
        v = min(max((north - lat) / (north - south), 0), 1) * (self.h - 1)
        a, b = int(u), int(v)
        c, d = min(a + 1, self.w - 1), min(b + 1, self.h - 1)
        top = self.data[b * self.w + a] * (1 - (u - a)) + self.data[b * self.w + c] * (u - a)
        low = self.data[d * self.w + a] * (1 - (u - a)) + self.data[d * self.w + c] * (u - a)
        return top * (1 - (v - b)) + low * (v - b)


def fetch(bbox):
    import requests
    west, south, east, north = bbox
    query = QUERY.format(s=south, w=west, n=north, e=east)
    for url in ('https://overpass-api.de/api/interpreter', 'https://overpass.private.coffee/api/interpreter'):
        try:
            response = requests.post(url, data={'data': query}, timeout=120, headers={'User-Agent': 'map-build/1.0'})
            if response.ok and response.text.lstrip().startswith('{'):
                return response.json()
        except requests.RequestException:
            pass
    raise SystemExit('Overpass did not answer; pass a saved JSON file instead')


def build(source):
    heights = Heights()
    elements = source['elements']
    point = lambda g: [round(g['lon'], 6), round(g['lat'], 6)]
    runs, links = {}, []
    for way in elements:
        tags = way['tags']
        extra = EXTRA.get(way['id'])
        if not extra and (tags.get('piste:type') != 'downhill' or tags.get('area') == 'yes'):
            continue
        pts = [point(g) for g in way['geometry']]
        if extra:
            run = runs.setdefault(extra[0], {'ref': extra[0], 'names': [], 'parts': []})
            run['parts'].append({'colour': None, 'pts': stretch(pts, extra[1], extra[2])})   # takes the run's own colour below
            continue
        if len(pts) < 2:
            continue
        ref = (tags.get('piste:ref') or tags.get('ref') or '').replace('а', 'a').strip()
        ref = WAY_REF.get(way['id']) or OLD_REF.get(ref, ref)
        part = {'colour': COLOUR.get(tags.get('piste:difficulty'), 'blue'), 'pts': pts}
        if not ref:
            links.append(part)
            continue
        run = runs.setdefault(ref, {'ref': ref, 'names': [], 'parts': []})
        run['parts'].append(part)
        if english(tags) and english(tags) not in run['names']:
            run['names'].append(english(tags))

    lifts = []
    for way in elements:
        tags = way['tags']
        if tags.get('aerialway') not in LIFT_KIND:
            continue
        pts = [point(g) for g in way['geometry']]
        ends = sorted((pts[0], pts[-1]), key=lambda p: heights.at(*p))
        name = tags.get('name:en') or latin(tags.get('name', '')) or LIFT_KIND[tags['aerialway']]
        name = LIFT_NAME.get(name, name)
        lifts.append({'name': name, 'kind': LIFT_KIND[tags['aerialway']], 'seats': SEATS.get(name, 0), 'pts': pts,
                      'bottom': ends[0], 'top': ends[1],
                      'bottomM': round(heights.at(*ends[0])), 'topM': round(heights.at(*ends[1]))})

    joined = stitch(list(runs.values()), lifts)

    def order(ref):
        digits = ''.join(ch for ch in ref if ch.isdigit())
        return (int(digits) if digits else 999, ref)

    out = []
    for ref in sorted(runs, key=order):
        run = runs[ref]
        every = [p for part in run['parts'] for p in part['pts']]
        ends = sorted(every, key=lambda p: heights.at(*p))
        bottom, top = ends[0], ends[-1]
        length = sum(metres(a, b) for part in run['parts'] for a, b in zip(part['pts'], part['pts'][1:]))
        by_colour = {}
        for part in run['parts']:
            if not part['colour']:
                continue
            by_colour[part['colour']] = by_colour.get(part['colour'], 0) + sum(
                metres(a, b) for a, b in zip(part['pts'], part['pts'][1:]))
        colour = max(by_colour, key=by_colour.get)
        name = ' / '.join(run['names'][:2]) or 'Run'
        if ref in OFFICIAL:
            name, official = OFFICIAL[ref]
            if official != colour:      # the resort's colour wins: the main stretch takes it, easier run-outs keep theirs
                for part in run['parts']:
                    if not part['colour']:
                        continue
                    if part['colour'] == colour or RANK.index(part['colour']) > RANK.index(official):
                        part['colour'] = official
                by_colour = {part['colour']: 1 for part in run['parts'] if part['colour']}
                colour = official
        for part in run['parts']:
            part['colour'] = part['colour'] or colour
        hardest = max(by_colour, key=RANK.index)
        run['parts'] = chain(run['parts'])
        near = sorted((metres(lift['top'], top), lift['name']) for lift in lifts if lift['kind'] in ('Gondola', 'Chairlift'))
        lift = RUN_LIFT[ref] if ref in RUN_LIFT else near[0][1] if near and near[0][0] < 450 else ''
        out.append({'ref': ref, 'name': name, 'colour': colour, 'hardest': hardest,
                    'lengthM': round(length / 10) * 10, 'topM': round(heights.at(*top)), 'bottomM': round(heights.at(*bottom)),
                    'top': top, 'lift': lift,
                    'parts': run['parts']})
    return {'bbox': heights.meta['bbox'], 'runs': out, 'links': links, 'lifts': lifts,
            'joined': joined, 'credit': 'Runs and lifts: (c) OpenStreetMap contributors (ODbL).'}


if __name__ == '__main__':
    heights_bbox = json.loads((TERRAIN / 'bansko-height.json').read_text(encoding='utf-8'))['bbox']
    raw = json.loads(Path(sys.argv[1]).read_text(encoding='utf-8')) if len(sys.argv) > 1 else fetch(heights_bbox)
    data = build(raw)
    OUT.write_text(json.dumps(data, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    print(f'{OUT}: {OUT.stat().st_size} bytes, {len(data["runs"])} runs, {len(data["links"])} link trails, {len(data["lifts"])} lifts, '
          f'{data["joined"]} loose ends joined')
    for run in data['runs']:
        print(f'  Run {run["ref"]:>3} {run["colour"]:<6} (hardest {run["hardest"]:<5}) {run["lengthM"]:>5} m  '
              f'{run["topM"]} -> {run["bottomM"]} m  lift: {run["lift"] or "-"}  {run["name"]}')
    for lift in data['lifts']:
        print(f'  {lift["kind"]:<12} {lift["name"]}  {lift["bottomM"]} -> {lift["topM"]} m')
