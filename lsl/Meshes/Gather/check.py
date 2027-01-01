"""Checks every finished scene: names, sizes, textures, paths. python check.py"""
import re, os, glob, struct
bad = 0
for f in sorted(glob.glob('*/*.dae')):
    d = os.path.dirname(f); t = open(f, encoding='utf-8').read(); err = []
    names = re.findall(r'<node id="[^"]+" name="([^"]+)"', t)
    tex = [x for x in re.findall(r'<init_from>([^<]+)</init_from>', t) if x.endswith('.png')]
    for x in tex:
        if '/' in x: err.append('path ' + x); x = os.path.basename(x)
        p = os.path.join(d, x)
        if not os.path.exists(p): err.append('missing ' + x); continue
        w, h = struct.unpack('>II', open(p, 'rb').read(24)[16:24])
        if max(w, h) > 1024 or w & (w-1) or h & (h-1): err.append(f'{x} {w}x{h}')
    tris = {}
    for g in re.findall(r'<geometry .*?</geometry>', t, re.S):
        n = re.search(r'name="([^"]+)"', g).group(1); c = [int(x) for x in re.findall(r'<triangles material="[^"]*" count="(\d+)"', g)]
        tris[n] = sum(c)
        if max(c) > 21000: err.append(f'{n}: a face of {max(c)} triangles')
        if len(c) > 8: err.append(f'{n}: {len(c)} faces')
    if 'Base' not in names and not {'Trowel', 'Tool'} & set(names): err.append('no Base')
    if re.search(r'\bnan\b', t, re.I): err.append('nan')
    bad += bool(err); print(f'{d:20} {sum(tris.values()):6} tris  {len(tex)} textures  {", ".join(sorted(names))}', '  PROBLEM: ' + '; '.join(err) if err else '')
print('problems:', bad)
