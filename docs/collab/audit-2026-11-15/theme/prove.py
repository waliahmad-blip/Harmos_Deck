import json, re, sys, pathlib
rep = json.load(open('/tmp/theme-codemod/report.json'))
ts = pathlib.Path('/tmp/fe-cm/src/lib/palette.svelte.ts').read_text()
PAL = json.loads(re.search(r'const PALETTE[^=]*= (\{.*?\});', ts, re.S).group(1))
def tup(lit):
    lit = lit.strip().lower()
    if lit.startswith('#'):
        h = lit[1:]; h = ''.join(c*2 for c in h) if len(h) in (3,4) else h
        a = int(h[6:8],16)/255 if len(h)==8 else 1.0
        return (int(h[0:2],16), int(h[2:4],16), int(h[4:6],16), round(a,3))
    n = re.findall(r'[\d.]+%?', lit)
    a = 1.0 if len(n) < 4 else (float(n[3][:-1])/100 if n[3].endswith('%') else float(n[3]))
    return (int(float(n[0])), int(float(n[1])), int(float(n[2])), round(a,3))
bad = 0; n = 0
for f, sites in rep['files'].items():
    for s in sites:
        n += 1
        r, g, b = PAL[s['hex']]['dark']
        a = 1.0 if s['alpha'] is None else (float(s['alpha'][:-1])/100 if str(s['alpha']).endswith('%') else float(s['alpha']))
        if (r, g, b, round(a,3)) != tup(s['from']): bad += 1; print('MISMATCH', f, s)
print(f'source-level: {n} sites, {bad} mismatches')
