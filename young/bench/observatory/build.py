"""Compile the bounded search and the offline publication from repository sources."""
import base64
import hashlib
import json
from dataclasses import asdict
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
BENCH = HERE.parent
YOUNG = BENCH.parent
sys.path.insert(0, str(YOUNG))
from landscape import campaign, pixels, rust_status
from admission import Setup, Profile, assess
from campaign_runner import run


def study(rust=True):
    data = campaign(42, 12, rust)
    pairs = []
    for rail in (750, 990, 1500, 3981):
        for d in (180, 248, 400):
            for model in data['candidates'][:4]:
                pairs.append((Setup(rail_mm=rail, centres_um=d), Profile(**model['profile'])))
    decisions = [assess(s, p) for s, p in pairs]
    if rust and rust_status(pairs) != [d.status for d in decisions]:
        raise ValueError('Rust and Python disagree on search admission')
    data['grid'] = [
        dict(id=i, setup=asdict(s), profile=asdict(p), decision=asdict(d),
             prediction=list(pixels(s, p)) if d.status == 'admissible' else None)
        for i, ((s, p), d) in enumerate(zip(pairs, decisions))
    ]
    data['lean'] = {p.name: p.read_text() for p in sorted((YOUNG/'theory').glob('*.lean'))}
    data['sha256']['observatory/build.py'] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    data['sha256']['policy'] = hashlib.sha256((YOUNG/'young_protocol/src/lib.rs').read_bytes()).hexdigest()
    data['reports'] = {name: (YOUNG/name).read_text() for name in (
        'young_protocol/EVIDENCE.md', 'young_execution/stage2_evidence.md',
        'young_dispatch/EVIDENCE.md')}
    for name, text in data['reports'].items():
        data['sha256'][name] = hashlib.sha256(text.encode()).hexdigest()
    data['operations'] = {}
    for file in ['young_execution/src/lib.rs','young_dispatch/src/lib.rs','sweep/src/main.rs','bench/observatory/main.js','bench/observatory/search.mjs']:
        data['sha256'][file] = hashlib.sha256((YOUNG/file).read_bytes()).hexdigest()
    if rust:
        for case in data['candidates'] + data['grid']:
            if case['prediction'] is None:
                continue
            s = case['setup']
            key = json.dumps(s, separators=(',', ':'))
            if key in data['operations']:
                continue
            spec = dict(wave_nm=[s['wave_nm']]*2, distance_mm=[s['rail_mm']]*2,
                        separation_um=[s['centres_um']]*2, pitch_um=[s['pitch_um']]*2,
                        width_um=[s['width_um']]*2, slit_um=s['slit_um'], events=1000)
            traces = {}
            for fault, budget in [('none',1000), ('busy:0',1000), ('interlock:0',1000), ('none',999)]:
                row = run([spec], budget, fault=fault)
                row.pop('observations')
                traces[fault if budget == 1000 else 'budget'] = row
            data['operations'][key] = traces
    return data


def build(rust=True):
    data = study(rust)
    archive = (YOUNG/"benchmarks/replay_trace.json").read_bytes()
    if hashlib.sha256(archive).hexdigest() != "8b785c5d319f46fefbcbacd744860eb22c5679fc917ca99d0a12d3afc69c4ff6":
        raise ValueError("unexpected investigation archive")
    data["discovery"] = json.loads(archive)
    script = subprocess.check_output(['node_modules/.bin/esbuild', 'observatory/main.js',
        '--bundle', '--minify', '--format=iife'], cwd=BENCH, text=True)
    script = script.replace('__STUDIO__', base64.b64encode((HERE/'studio.webp').read_bytes()).decode())
    fonts = (BENCH/'bench.css').read_text().split(':root', 1)[0]
    licenses = [(BENCH/'node_modules/three/LICENSE').read_text()]
    for key, package, weight in [('Plex', '@fontsource-variable/ibm-plex-sans', 'wght'),
                                 ('PlexMono', '@fontsource/ibm-plex-mono', '400')]:
        folder = BENCH/'node_modules'/package
        font = folder/'files'/f'{folder.name}-latin-{weight}-normal.woff2'
        fonts = fonts.replace('__'+key+'__', base64.b64encode(font.read_bytes()).decode())
        licenses.append((folder/'LICENSE').read_text())
    page = (HERE/'template.html').read_text().replace('__FONTS__', fonts)
    page = page.replace('/*ATLAS*/', (HERE/'atlas.css').read_text())
    for asset in ('dome', 'socrates', 'optics'):
        uri = 'data:image/webp;base64,' + base64.b64encode((HERE / (asset+'.webp')).read_bytes()).decode()
        page = page.replace('asset:'+asset, uri)
    page = page.replace('__DATA__', json.dumps(data, separators=(',', ':')).replace('<',r'\u003c'))
    page = page.replace('__BUNDLE__',script.replace('</script',r'<\/script'))
    page += '\n<!--\n'+'\n'.join(licenses)+'\n-->'
    (BENCH/'socrates.html').write_text(page)


if __name__ == '__main__':
    build()
