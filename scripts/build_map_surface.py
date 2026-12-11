"""Paint the mountain map's surface from the elevation grid and OpenStreetMap land cover.

  python scripts/build_map_surface.py saved-overpass-detail.json

Needs numpy and Pillow (a build-time tool only; the site does not import it).
The saved file is an Overpass "out geom tags" answer holding woods, scrub, rock,
scree, water, roads, streams, buildings, residential land and peaks for the
terrain's bounding box. Writes, next to the elevation grid:

  bansko-surface-2048.webp / -1024.webp  the painted ground: snow, rock, forest
        floor, frozen lakes, town, roads, contour lines, sunlight and shadow
  bansko-forest.png   where trees stand (white = forest, grey = dwarf pine)
  bansko-places.json  named peaks and every building as a small box

Map data (c) OpenStreetMap contributors, ODbL: https://www.openstreetmap.org/copyright
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
TERRAIN = ROOT / 'app/static/experience/terrain'
S = 2048                      # painted size, about 5.3 m a pixel
SUN_AZ, SUN_EL = 62.0, 34.0   # where the light comes from: degrees from north, degrees up
EXAG = 1.3                    # the 3D view stretches heights by this much
CYRILLIC = dict(zip('абвгдежзийклмнопрстуфхцчшщъьюя',
                    ['a', 'b', 'v', 'g', 'd', 'e', 'zh', 'z', 'i', 'y', 'k', 'l', 'm', 'n', 'o', 'p', 'r', 's', 't',
                     'u', 'f', 'h', 'ts', 'ch', 'sh', 'sht', 'a', '', 'yu', 'ya']))


def latin(text):
    out = ''.join(CYRILLIC.get(ch.lower(), ch) for ch in text)
    return ' '.join(word[:1].upper() + word[1:] for word in out.split())


def smooth(lo, hi, x):
    t = np.clip((x - lo) / (hi - lo), 0, 1)
    return t * t * (3 - 2 * t)


def noise(rng, size, cells):
    """Soft random field in 0..1: a small random grid stretched up."""
    small = Image.fromarray((rng.random((cells, cells)) * 255).astype(np.uint8))
    return np.asarray(small.resize((size, size), Image.Resampling.BICUBIC), dtype=np.float32) / 255


def blur(a, radius):
    img = Image.fromarray(np.clip(a * 255, 0, 255).astype(np.uint8))
    return np.asarray(img.filter(ImageFilter.GaussianBlur(radius)), dtype=np.float32) / 255


def main(source_path):
    meta = json.loads((TERRAIN / 'bansko-height.json').read_text(encoding='utf-8'))
    west, south, east, north = meta['bbox']
    n = meta['width']
    grid = np.frombuffer((TERRAIN / 'bansko-height.bin').read_bytes(), dtype=np.uint16).reshape(n, n).astype(np.float32)
    height = np.asarray(Image.fromarray(grid).resize((S, S), Image.Resampling.BICUBIC), dtype=np.float32)
    mid = math.radians((south + north) / 2)
    px_x = (east - west) * 111320 * math.cos(mid) / S   # metres a pixel, west to east
    px_y = (north - south) * 110540 / S                 # metres a pixel, north to south
    elements = json.loads(Path(source_path).read_text(encoding='utf-8'))['elements']
    xy = lambda g: ((g['lon'] - west) / (east - west) * S, (north - g['lat']) / (north - south) * S)

    # ---- land cover, drawn from the map data --------------------------------
    def layer():
        return Image.new('L', (S, S), 0)

    def rings(el):
        """(outer rings, inner rings) of a way or a multipolygon relation."""
        if el['type'] == 'way':
            return [[xy(g) for g in el.get('geometry', [])]], []
        outer, inner = [], []
        for member in el.get('members', []):
            if member.get('geometry'):
                (inner if member.get('role') == 'inner' else outer).append([xy(g) for g in member['geometry']])
        return outer, inner

    def fill(img, el):
        outer, inner = rings(el)
        draw = ImageDraw.Draw(img)
        for ring in outer:
            if len(ring) >= 3:
                draw.polygon(ring, fill=255)
        for ring in inner:
            if len(ring) >= 3:
                draw.polygon(ring, fill=0)

    wood, scrub, scree, rock, water, town, built, roads, streams, grass, resort = (layer() for _ in range(11))
    buildings, peaks, towns = [], [], []
    road_width = {'secondary': 3.2, 'tertiary': 2.8, 'unclassified': 2.2, 'residential': 2.0, 'service': 1.4, 'track': 1.1}
    for el in elements:
        tags = el.get('tags', {})
        if el['type'] == 'node':
            if tags.get('natural') == 'peak' and tags.get('name') and tags.get('ele'):
                name = tags.get('name:en') or latin(tags['name'])
                if not any(p['name'] == name for p in peaks):
                    peaks.append({'name': name, 'm': round(float(tags['ele'])), 'at': [round(el['lon'], 5), round(el['lat'], 5)]})
            if tags.get('place') == 'town' and tags.get('name'):
                towns.append({'name': tags.get('name:en') or latin(tags['name']), 'at': [round(el['lon'], 5), round(el['lat'], 5)]})
            continue
        kind = tags.get('natural') or tags.get('landuse')
        if kind in ('wood', 'forest'):
            fill(wood, el)
        elif kind == 'scrub':
            fill(scrub, el)
        elif kind == 'scree':
            fill(scree, el)
        elif kind == 'bare_rock':
            fill(rock, el)
        elif kind == 'water':
            fill(water, el)
        elif kind == 'residential':
            fill(town, el)
        elif kind in ('grassland', 'meadow', 'heath'):
            fill(grass, el)
        elif kind == 'winter_sports':
            fill(resort, el)
        if el['type'] != 'way' or not el.get('geometry'):
            continue
        line = [xy(g) for g in el['geometry']]
        if 'building' in tags and len(line) >= 4:
            ImageDraw.Draw(built).polygon(line, fill=255)
            lon = [g['lon'] for g in el['geometry'][:-1]]
            lat = [g['lat'] for g in el['geometry'][:-1]]
            kx = 111320 * math.cos(mid)
            pts = [((a - lon[0]) * kx, (b - lat[0]) * 110540) for a, b in zip(lon, lat)]
            # The longest wall gives the way the building faces.
            walls = [(math.hypot(q[0] - p[0], q[1] - p[1]), math.atan2(q[1] - p[1], q[0] - p[0])) for p, q in zip(pts, pts[1:] + pts[:1])]
            turn = max(walls)[1]
            along = [p[0] * math.cos(turn) + p[1] * math.sin(turn) for p in pts]
            across = [-p[0] * math.sin(turn) + p[1] * math.cos(turn) for p in pts]
            wide, deep = max(along) - min(along), max(across) - min(across)
            if 4 <= wide <= 160 and 4 <= deep <= 160:
                levels = tags.get('building:levels', '')
                tall = float(levels) * 3.2 if levels.replace('.', '', 1).isdigit() else min(18, max(6, math.sqrt(wide * deep) * .45))
                buildings += [round(sum(lon) / len(lon), 5), round(sum(lat) / len(lat), 5), round(wide), round(deep), round(math.degrees(turn)), round(min(tall, 40))]
        elif tags.get('highway') in road_width:
            ImageDraw.Draw(roads).line(line, fill=255, width=max(1, round(road_width[tags['highway']])))
        elif tags.get('waterway') in ('river', 'stream'):
            ImageDraw.Draw(streams).line(line, fill=255, width=2 if tags['waterway'] == 'river' else 1)

    # The runs cut clear corridors through the forest.
    runs = json.loads((TERRAIN / 'bansko-runs.json').read_text(encoding='utf-8'))
    corridor = layer()
    to_px = lambda p: ((p[0] - west) / (east - west) * S, (north - p[1]) / (north - south) * S)
    for run in runs['runs']:
        for part in run['parts']:
            ImageDraw.Draw(corridor).line([to_px(p) for p in part['pts']], fill=255, width=11, joint='curve')
    for link in runs['links']:
        ImageDraw.Draw(corridor).line([to_px(p) for p in link['pts']], fill=255, width=6, joint='curve')
    for lift in runs['lifts']:
        ImageDraw.Draw(corridor).line([to_px(p) for p in lift['pts']], fill=150, width=4)

    as_f = lambda img, r=1.0: np.asarray(img.filter(ImageFilter.GaussianBlur(r)), dtype=np.float32) / 255
    wood, scrub, scree, rock, water, town = (as_f(x, 1.4) for x in (wood, scrub, scree, rock, water, town))
    grass, resort = as_f(grass, 6), as_f(resort, 10)
    built, roads, streams, corridor = as_f(built, .7), as_f(roads, .8), as_f(streams, .7), as_f(corridor, 1.6)

    # ---- sunlight ------------------------------------------------------------
    gy, gx = np.gradient(height * EXAG)
    gx, gy = gx / px_x, gy / px_y                     # rise per metre, east and south
    slope = np.degrees(np.arctan(np.hypot(gx, gy) / EXAG))
    az, el = math.radians(SUN_AZ), math.radians(SUN_EL)
    sun = np.array([math.sin(az) * math.cos(el), math.cos(el) * -math.cos(az), math.sin(el)])  # east, south, up
    norm = np.sqrt(gx * gx + gy * gy + 1)
    lit = np.clip((-gx * sun[0] - gy * sun[1] + sun[2]) / norm, 0, 1)

    # Cast shadows: walk from every point towards the sun and see if the ground gets in the way.
    q = 1024
    small = np.asarray(Image.fromarray(height).resize((q, q), Image.Resampling.BILINEAR), dtype=np.float32) * EXAG
    cell = px_x * S / q
    ys, xs = np.mgrid[0:q, 0:q].astype(np.float32)
    clear = np.full((q, q), 9.0, dtype=np.float32)
    step_x, step_y = sun[0] / math.hypot(sun[0], sun[1]), sun[1] / math.hypot(sun[0], sun[1])
    for k in range(1, 220):
        d = k * 1.25
        sx = np.clip(np.rint(xs + step_x * d), 0, q - 1).astype(np.int32)
        sy = np.clip(np.rint(ys + step_y * d), 0, q - 1).astype(np.int32)
        ray = small + d * cell * math.tan(el)
        clear = np.minimum(clear, (ray - small[sy, sx]) / (d * cell) * 14 + .5)
    shadow = np.asarray(Image.fromarray(np.clip(clear, 0, 1)).resize((S, S), Image.Resampling.BICUBIC), dtype=np.float32)
    shadow = blur(np.clip(shadow, 0, 1), 2.2)

    # Hollows are a little darker than ridges.
    wide = blur((height - height.min()) / (height.max() - height.min()), 14)
    here = (height - height.min()) / (height.max() - height.min())
    hollow = np.clip(1 + (here - wide) * 9, .72, 1.12)

    rng = np.random.default_rng(7)
    fine, grain, patch = noise(rng, S, 512), rng.random((S, S)).astype(np.float32), noise(rng, S, 48)
    light = lit * (.25 + .75 * shadow)

    # ---- colour --------------------------------------------------------------
    def tone(dark, bright, t):
        return np.stack([dark[i] + (bright[i] - dark[i]) * t for i in range(3)], axis=-1)

    snow = tone((.47, .57, .80), (.965, .955, .93), smooth(.05, .9, light)) * (hollow[..., None] * .5 + .5) * (.975 + .05 * fine[..., None])
    stone = tone((.19, .20, .25), (.66, .62, .58), smooth(.0, .9, light)) * (.82 + .36 * fine[..., None])
    trees = tone((.045, .085, .10), (.20, .32, .25), smooth(.0, .9, light)) * (.7 + .6 * fine[..., None])
    ice = tone((.46, .62, .78), (.80, .91, .96), smooth(.0, .8, light))

    steep = smooth(34, 47, slope + (fine - .5) * 10)
    rocky = np.clip(steep + rock * smooth(22, 36, slope) * .8 + scree * smooth(.62, .78, grain * .6 + fine * .4) * .55, 0, 1)
    rocky *= 1 - corridor
    # The open map stops drawing woods in places (it leaves square holes). Outside the
    # resort, where nothing else is mapped, the slopes between about 1,050 and 2,050 m are forest.
    ragged = height + (patch - .5) * 260 + (fine - .5) * 60
    belt = smooth(1040, 1120, ragged) * (1 - smooth(1960, 2110, ragged)) * (1 - smooth(38, 46, slope))
    mapped = np.clip(grass + scrub + scree + rock + town * 1.5 + water + resort, 0, 1)
    wood = np.clip(np.maximum(wood, belt * (1 - mapped)), 0, 1)
    forest = np.clip(wood * (1 - corridor) * (1 - built) * (1 - water), 0, 1)
    dusting = smooth(.55, .9, grain * .45 + fine * .55)        # snow sitting on the branches
    forest_cover = forest * (1 - .5 * dusting) * (.86 + .14 * patch)
    bushes = scrub * (1 - forest) * (1 - corridor) * smooth(.5, .68, grain * .5 + fine * .5) * .75

    rgb = snow * (1 - rocky[..., None]) + stone * rocky[..., None]
    rgb = rgb * (1 - bushes[..., None]) + trees * 1.25 * bushes[..., None]
    rgb = rgb * (1 - forest_cover[..., None]) + trees * forest_cover[..., None]
    groomed = corridor[..., None] * .5                         # pistes read as clean, bright snow
    rgb = rgb * (1 - groomed) + snow * 1.03 * groomed
    rgb = rgb * (1 - water[..., None]) + ice * water[..., None]
    rgb *= (1 - .10 * town * (1 - built))[..., None]
    rgb *= (1 - .22 * streams * (1 - water))[..., None]
    rgb = rgb * (1 - .55 * roads[..., None]) + np.array([.47, .49, .54]) * (.5 + .5 * light[..., None]) * .55 * roads[..., None]
    roof = tone((.30, .27, .27), (.78, .70, .64), smooth(.0, .9, light))
    rgb = rgb * (1 - built[..., None]) + roof * built[..., None]

    # Contour lines every 100 m, a stronger one every 500 m.
    rise = np.hypot(*np.gradient(height)) + 1e-3
    for every, strength in ((100, .10), (500, .16)):
        off = np.abs((height + every / 2) % every - every / 2) / rise
        rgb *= (1 - strength * (1 - smooth(.45, 1.25, off)) * (1 - built) * (1 - .6 * forest))[..., None]

    rgb = np.clip(rgb, 0, 1) ** (1 / 1.06)
    surface = Image.fromarray((rgb * 255 + .5).astype(np.uint8), 'RGB')
    for size in (2048, 1024):
        out = TERRAIN / f'bansko-surface-{size}.webp'
        (surface if size == S else surface.resize((size, size), Image.Resampling.LANCZOS)).save(out, 'WEBP', quality=82, method=6)
        print(f'{out}: {out.stat().st_size} bytes')

    stand = np.clip(forest * 255, 0, 255)
    stand = np.maximum(stand, scrub * (1 - corridor) * (1 - forest) * 110)
    stand *= (1 - np.clip(roads * 2, 0, 1)) * (1 - steep * .8)
    mask = Image.fromarray(stand.astype(np.uint8)).resize((512, 512), Image.Resampling.BILINEAR)
    mask.save(TERRAIN / 'bansko-forest.png', optimize=True)
    print(f'{TERRAIN / "bansko-forest.png"}: {(TERRAIN / "bansko-forest.png").stat().st_size} bytes')

    peaks.sort(key=lambda p: -p['m'])
    places = {'peaks': peaks, 'towns': towns, 'buildings': buildings, 'sun': [SUN_AZ, SUN_EL],
              'credit': 'Land cover, buildings and peaks: (c) OpenStreetMap contributors (ODbL).'}
    out = TERRAIN / 'bansko-places.json'
    out.write_text(json.dumps(places, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    print(f'{out}: {out.stat().st_size} bytes, {len(peaks)} peaks, {len(buildings) // 6} buildings')
    for peak in peaks:
        print(f'  {peak["m"]} m  {peak["name"]}')
    print(f'  forest {wood.mean():.1%} of the map, dwarf pine {scrub.mean():.1%}, rock and scree {rocky.mean():.1%}, '
          f'in shadow {(shadow < .5).mean():.1%}')


if __name__ == '__main__':
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    main(sys.argv[1])
