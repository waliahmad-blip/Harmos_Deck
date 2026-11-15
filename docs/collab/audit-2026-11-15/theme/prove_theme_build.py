import re, json, pathlib
ts = pathlib.Path('/tmp/fe-cm/src/lib/palette.svelte.ts').read_text()
PAL = json.loads(re.search(r'const PALETTE[^=]*= (\{.*?\});', ts, re.S).group(1))
def css(d): return ''.join(p.read_text() for p in sorted(pathlib.Path(d, 'dist/assets').glob('*.css')))
before, after = css('/tmp/fe-before'), css('/tmp/fe-cm')
# 1. drop the generated palette definitions from AFTER (the only intended additions)
DEFS = r'(?:\s*--pal-[0-9a-f]{6}:\s*\d+ \d+ \d+;?)+\s*'
after = re.sub(r'@media\s*\(prefers-color-scheme:\s*light\)\s*\{\s*:root:not\(\[data-theme="?dark"?\]\)\s*\{' + DEFS + r'\}\s*\}', '', after)
after = re.sub(r':root(?:\[data-theme="?light"?\])?\s*\{' + DEFS + r'\}', '', after)
leftover_defs = len(re.findall(r'--pal-[0-9a-f]{6}:', after))
# 2. resolve every rgb(var(--pal-x) [/ a]) in AFTER to its dark rgba
def res(m):
    r, g, b = PAL[m.group(1)]['dark']; a = m.group(2)
    return f'rgba({r},{g},{b},{a if a else 1})'
after = re.sub(r'rgb\(var\(--pal-([0-9a-f]{6})\)(?:\s*/\s*([\d.]+%?))?\)', res, after)
# 3. canonicalise every colour literal in BOTH to rgba(r,g,b,a)
COLOR = re.compile(r'#([0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{4}|[0-9a-fA-F]{3})(?![0-9a-zA-Z_-])|rgba?\(([\d.\s,/%]+)\)')
def canon(text):
    """One pass: every colour -> rgba(r,g,b,ALPHA_BYTE). Alpha compared at the
    8-bit precision the framebuffer stores (0.35 and #..59 are both 89)."""
    def one(m):
        if m.group(1):
            h = m.group(1).lower(); h = ''.join(c*2 for c in h) if len(h) in (3,4) else h
            r, g, b = int(h[0:2],16), int(h[2:4],16), int(h[4:6],16); a = int(h[6:8],16) if len(h) == 8 else 255
        else:
            n = re.findall(r'[\d.]+%?', m.group(2)); r, g, b = (int(float(x)) for x in n[:3])
            av = n[3] if len(n) > 3 else '1'; av = float(av[:-1])/100 if av.endswith('%') else float(av); a = int(av*255 + 0.5)  # round half up, as browsers quantise alpha
        return f'rgba({r},{g},{b},{a})'
    return COLOR.sub(one, text)
B, A = canon(before), canon(after)
print('palette definitions left in after:', leftover_defs, '| css bytes before', len(before), 'after(resolved)', len(after))
print('IDENTICAL after resolution:', A == B)
if A != B:
    rb, ra = B.split('}'), A.split('}')
    print('rules before', len(rb), 'after', len(ra))
    import itertools
    shown = 0
    for i, (x, y) in enumerate(itertools.zip_longest(rb, ra, fillvalue='<none>')):
        if x != y:
            print('RULE', i); print('  before:', x[-220:]); print('  after :', y[-220:]); shown += 1
            if shown >= 6: break
