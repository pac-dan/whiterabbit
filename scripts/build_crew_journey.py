"""Cut the owners' upright Bansko film into the seekable scroll film and its stop posters.

Usage: FFMPEG=<ffmpeg.exe> python scripts/build_crew_journey.py "<Kevin and Dan Bansko 3 Mar 2026 - 4K60 HDR.mp4>"

The source is upright (2160x3840), 60 frames a second and HDR (HLG). The web film is normal
colour, so every frame is tone-mapped. The source holds about 1080 wide of real detail
(measured 13 Dec 2026), so 1080 wide is the largest file. The opening title and the end card
are left out; the KEVIN and DAN name tags stay. SHOTS is in page order and the printed table
gives every stop's start and end in the new file for content.py.
"""
import json, os, shutil, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MEDIA = ROOT / 'app/static/experience/media'
FILMS = ROOT / 'public/media'
FF = os.getenv('FFMPEG') or shutil.which('ffmpeg')
SOURCE = Path(sys.argv[1])
FPS = 60
# (stop id, [(source in, source out), ...]) in seconds of the source. A stop plays its shots in order.
SHOTS = [
    ('crew', [(4.70, 9.40), (21.12, 23.48)]),
    ('ride', [(9.40, 14.00)]),
    ('film', [(14.00, 21.12)]),
    ('meet-up', [(23.48, 26.00)]),
    ('music', [(26.00, 28.25)]),
]
# HLG HDR to normal (bt709) colour.
SDR = ('zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,tonemap=tonemap=hable:desat=0,'
       'zscale=t=bt709:m=bt709:r=tv,format=yuv420p')
# (file, width, crf). A keyframe every 12 frames is one every fifth of a second, as before.
VARIANTS = [('crew-film-1080-v1.mp4', 1080, 23), ('crew-film-720-v1.mp4', 720, 23), ('crew-film-540-v1.mp4', 540, 25)]
GOP = 12


def run(cmd):
    subprocess.run([str(c) for c in cmd], check=True)


def main():
    cuts = [cut for _, shots in SHOTS for cut in shots]
    # Each shot is its own input, read from its own start. One input with out-of-order trims makes
    # ffmpeg hold every 4K frame in between in memory, and the decoder then drops frames.
    inputs, parts, labels = [], [], []
    for i, (a, b) in enumerate(cuts):
        inputs += ['-ss', a, '-t', round(b - a, 3), '-i', SOURCE]
        parts.append(f'[{i}:v]setpts=PTS-STARTPTS,fps={FPS},scale=1080:1920:flags=lanczos[s{i}]')
        labels.append(f'[s{i}]')
    graph = ';'.join(parts) + f";{''.join(labels)}concat=n={len(cuts)}:v=1:a=0[cat]"
    report = {'source': SOURCE.name, 'fps': FPS, 'stops': [], 'files': []}
    t = 0.0
    for stop, shots in SHOTS:
        length = round(sum(b - a for a, b in shots), 2)
        report['stops'].append({'id': stop, 'start': round(t + .04, 2), 'end': round(t + length - .06, 2)})
        t += length
    report['duration'] = round(t, 2)
    with tempfile.TemporaryDirectory() as tmp:
        # One near-lossless 1080-wide master in normal colour; the three site files are cut from it.
        master = Path(tmp) / 'master.mp4'
        run([FF, '-hide_banner', '-loglevel', 'error', '-y', *inputs, '-filter_complex',
             graph + f';[cat]{SDR}[v]', '-map', '[v]', '-an',
             '-c:v', 'libx264', '-preset', 'veryfast', '-crf', 8, '-pix_fmt', 'yuv420p', master])
        for name, width, crf in VARIANTS:
            out = FILMS / name
            run([FF, '-hide_banner', '-loglevel', 'error', '-y', '-i', master,
                 '-vf', f'scale={width}:-2:flags=lanczos,unsharp=5:5:0.5:5:5:0', '-an', '-c:v', 'libx264',
                 '-preset', 'slow', '-crf', crf, '-g', GOP, '-keyint_min', GOP, '-sc_threshold', 0, '-bf', 0,
                 '-pix_fmt', 'yuv420p', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709',
                 '-movflags', '+faststart', out])
            raw = out.read_bytes()
            assert raw.index(b'moov') < raw.index(b'mdat'), name
            frames = subprocess.run([str(FF), '-hide_banner', '-i', str(out), '-map', '0:v', '-c', 'copy', '-f', 'null', '-'],
                                    capture_output=True, text=True).stderr.rsplit('frame=', 1)[1].split()[0]
            assert abs(int(frames) - round(t * FPS)) <= len(cuts), (name, frames, round(t * FPS))
            report['files'].append({'file': name, 'bytes': len(raw)})
        if not os.getenv('FILMS_ONLY'):
            # Posters: the first frame of each stop, so a still and the film line up exactly.
            for i, stop in enumerate(report['stops']):
                out = MEDIA / f'crew-film-stop-{i + 1}.webp'
                run([FF, '-hide_banner', '-loglevel', 'error', '-y', '-ss', stop['start'], '-i', master,
                     '-frames:v', 1, '-vf', 'scale=900:-2', '-c:v', 'libwebp', '-quality', 80, out])
                assert out.stat().st_size > 0, out.name
                report['files'].append({'file': out.name, 'bytes': out.stat().st_size})
    print(json.dumps(report, indent=1))


if __name__ == '__main__':
    main()
