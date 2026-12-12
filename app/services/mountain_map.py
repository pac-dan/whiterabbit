"""The mountain map's run list, read once from the built data file."""
import json
from functools import lru_cache
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / 'static/experience/terrain/bansko-runs.json'
LEVEL = {'green': 'Green', 'blue': 'Blue', 'red': 'Red', 'black': 'Black'}


@lru_cache(maxsize=1)
def map_data():
    return json.loads(DATA.read_text(encoding='utf-8'))


def runs():
    return [{'ref': r['ref'], 'name': r['name'], 'colour': r['colour'], 'level': LEVEL[r['colour']],
             'km': round(r['lengthM'] / 1000, 1), 'lift': r['lift']} for r in map_data()['runs']]


def on_the_map(lon, lat):
    west, south, east, north = map_data()['bbox']
    return west <= lon <= east and south <= lat <= north


def run_refs():
    return {r['ref'] for r in map_data()['runs']}
