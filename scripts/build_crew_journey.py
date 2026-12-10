"""Cut the owners' Bansko montage into the seekable scroll film and its posters.

Usage: FFMPEG=<ffmpeg.exe> python scripts/build_crew_journey.py "<montage.mp4>"

The montage's title card, name cards and end logo still carry the old brand, so only
clean riding shots are used. SEGMENTS lists every shot that has a poster; IN_FILM names
the ones the homepage stops use, in stop order, and only those go into the film. The
printed table gives each stop's start and end in the new file for content.py.

A sharper source (a 1440p or 4K export) is a drop-in: the 1080, 720 and 540 files are
cut from it the same way. Set FILMS_ONLY=1 to leave the posters alone.
"""
import json, os, shutil, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MEDIA = ROOT / 'app/static/experience/media'
FILMS = ROOT / 'public/media'
FF = os.getenv('FFMPEG') or shutil.which('ffmpeg')
SOURCE = Path(sys.argv[1])
FPS = 30
# (stop id, source in, source out) in seconds of the montage.
SEGMENTS = [
    ('arriving', 36.30, 39.80),
    ('gear', 4.45, 6.20),
    ('ride-up', 21.00, 23.00),
    ('top', 25.20, 29.10),
    ('run', 39.90, 44.00),
    ('back-in-town', 44.07, 46.07),
    ('book', 46.15, 50.05),
]
# The homepage has four stops since 9 Dec 2026; the other three shots are posters only.
IN_FILM = ('arriving', 'top', 'run', 'book')
# v2 (9 Dec 2026): less squeezing and a light sharpen, after the owners found v1 soft.
# v3 (10 Dec 2026): four shots instead of seven. (file, width, crf, frames per keyframe).
# The laptop file is every-frame-a-keyframe: measured in Chrome it shows about 50% more
# pictures while scrolling than a keyframe every 6 (395 against 265 over the journey) and
# answers the first scroll in 150 ms instead of 630 ms. That costs bytes, so crf 18.5 holds
# the picture at least as close to the source as v2's crf 23 was (SSIM 0.976 against 0.975).
# Phones keep the lighter keyframe-every-6 files.
VARIANTS = [('crew-journey-1080-v3.mp4', 1920, 18.5, 1), ('crew-journey-720-v3.mp4', 1280, 23, 6), ('crew-journey-540-v3.mp4', 960, 25, 6)]
# Portrait crops for the film cards: (file, source second, crop x as a share of the spare width).
MOMENTS = [(1, 36.6, .62), (2, 18.0, .42), (3, 22.2, .5), (4, 41.8, .5), (5, 48.6, .78)]


def run(cmd):
    subprocess.run([str(c) for c in cmd], check=True)


def main():
    parts, labels = [], []
    film = sorted((s for s in SEGMENTS if s[0] in IN_FILM), key=lambda s: IN_FILM.index(s[0]))
    for i, (_, a, b) in enumerate(film):
        parts.append(f'[0:v]trim=start={a}:end={b},setpts=PTS-STARTPTS,fps={FPS}[s{i}]')
        labels.append(f'[s{i}]')
    graph = ';'.join(parts) + f";{''.join(labels)}concat=n={len(film)}:v=1:a=0[cat]"
    report = {'source': SOURCE.name, 'fps': FPS, 'stops': [], 'files': []}
    t = 0.0
    for stop, a, b in film:
        length = round(b - a, 2)
        report['stops'].append({'id': stop, 'start': round(t + .04, 2), 'end': round(t + length - .06, 2)})
        t += length
    report['duration'] = round(t, 2)
    for name, width, crf, gop in VARIANTS:
        out = FILMS / name
        run([FF, '-hide_banner', '-loglevel', 'error', '-y', '-i', SOURCE, '-filter_complex',
             graph + f';[cat]scale={width}:-2:flags=lanczos,unsharp=5:5:0.5:5:5:0[v]', '-map', '[v]', '-an', '-c:v', 'libx264', '-preset', 'slow',
             '-crf', crf, '-g', gop, '-keyint_min', gop, '-sc_threshold', 0, '-bf', 0, '-pix_fmt', 'yuv420p',
             '-movflags', '+faststart', out])
        raw = out.read_bytes()
        assert raw.index(b'moov') < raw.index(b'mdat'), name
        report['files'].append({'file': name, 'bytes': len(raw)})
    if os.getenv('FILMS_ONLY'):
        print(json.dumps(report, indent=1))
        return
    # Posters: the first frame of each stop, so a still and the film line up exactly.
    for i, (stop, a, _) in enumerate(SEGMENTS):
        out = MEDIA / f'crew-stop-{i + 1}.webp'
        run([FF, '-hide_banner', '-loglevel', 'error', '-y', '-ss', a + .04, '-i', SOURCE, '-frames:v', 1,
             '-vf', 'scale=1600:-2', '-c:v', 'libwebp', '-quality', 78, out])
        report['files'].append({'file': out.name, 'bytes': out.stat().st_size})
    for n, at, x in MOMENTS:
        out = MEDIA / 'moments' / f'crew-moment-{n}.webp'
        run([FF, '-hide_banner', '-loglevel', 'error', '-y', '-ss', at, '-i', SOURCE, '-frames:v', 1,
             '-vf', f'crop=720:1080:(iw-720)*{x}:0,scale=480:720', '-c:v', 'libwebp', '-quality', 80, out])
        report['files'].append({'file': out.name, 'bytes': out.stat().st_size})
    print(json.dumps(report, indent=1))


if __name__ == '__main__':
    main()
