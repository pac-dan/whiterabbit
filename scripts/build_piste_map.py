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
         'way["aerialway"]({s},{w},{n},{e}););out geom tags;')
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
        if tags.get('piste:type') != 'downhill' or tags.get('area') == 'yes':
            continue
        pts = [point(g) for g in way['geometry']]
        if len(pts) < 2:
            continue
        ref = (tags.get('piste:ref') or tags.get('ref') or '').replace('а', 'a').strip()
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
        lifts.append({'name': tags.get('name:en') or latin(tags.get('name', '')) or LIFT_KIND[tags['aerialway']],
                      'kind': LIFT_KIND[tags['aerialway']], 'pts': pts,
                      'bottom': ends[0], 'top': ends[1],
                      'bottomM': round(heights.at(*ends[0])), 'topM': round(heights.at(*ends[1]))})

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
            by_colour[part['colour']] = by_colour.get(part['colour'], 0) + sum(
                metres(a, b) for a, b in zip(part['pts'], part['pts'][1:]))
        colour = max(by_colour, key=by_colour.get)
        hardest = max(by_colour, key=RANK.index)
        near = sorted((metres(lift['top'], top), lift['name']) for lift in lifts if lift['kind'] in ('Gondola', 'Chairlift'))
        out.append({'ref': ref, 'name': ' / '.join(run['names'][:2]) or 'Run', 'colour': colour, 'hardest': hardest,
                    'lengthM': round(length / 10) * 10, 'topM': round(heights.at(*top)), 'bottomM': round(heights.at(*bottom)),
                    'top': top, 'lift': near[0][1] if near and near[0][0] < 450 else '',
                    'parts': run['parts']})
    return {'bbox': heights.meta['bbox'], 'runs': out, 'links': links, 'lifts': lifts,
            'credit': 'Runs and lifts: (c) OpenStreetMap contributors (ODbL).'}


if __name__ == '__main__':
    heights_bbox = json.loads((TERRAIN / 'bansko-height.json').read_text(encoding='utf-8'))['bbox']
    raw = json.loads(Path(sys.argv[1]).read_text(encoding='utf-8')) if len(sys.argv) > 1 else fetch(heights_bbox)
    data = build(raw)
    OUT.write_text(json.dumps(data, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    print(f'{OUT}: {OUT.stat().st_size} bytes, {len(data["runs"])} runs, {len(data["links"])} link trails, {len(data["lifts"])} lifts')
    for run in data['runs']:
        print(f'  Run {run["ref"]:>3} {run["colour"]:<6} (hardest {run["hardest"]:<5}) {run["lengthM"]:>5} m  '
              f'{run["topM"]} -> {run["bottomM"]} m  lift: {run["lift"] or "-"}  {run["name"]}')
    for lift in data['lifts']:
        print(f'  {lift["kind"]:<12} {lift["name"]}  {lift["bottomM"]} -> {lift["topM"]} m')
