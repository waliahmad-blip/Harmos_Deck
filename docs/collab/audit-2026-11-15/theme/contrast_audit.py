"""Contrast audit of harmos-frontend-v2 after tokenization (ledger D158 §10).

usage: python3 contrast_audit.py <frontend-src> [dark|light]

Resolves :root custom properties (palette.css for the chosen theme, app.css,
styles/*.css, lib/polish.css), including var() chains, rgb(var(--pal-x) / a)
and two-colour color-mix(in oklch|oklab|srgb, a p%, b). Three tiers:
  T1  every text-role token x every canvas token        exact
  T2  rules that set BOTH color and background           exact (alpha composited
      over --bg-card when the background is translucent)
  T3  rules that set color only                          background inherited:
      counted, not measured — a rendered DOM is needed
"""
import math, re, sys, pathlib, collections

SRC = pathlib.Path(sys.argv[1]); THEME = sys.argv[2] if len(sys.argv) > 2 else "dark"
def s2l(c): c /= 255; return c/12.92 if c <= 0.04045 else ((c+0.055)/1.055)**2.4
def l2s(c): c = max(0, min(1, c)); v = 12.92*c if c <= 0.0031308 else 1.055*c**(1/2.4)-0.055; return max(0, min(255, round(v*255)))
def oklab(rgb):
    r, g, b = (s2l(x) for x in rgb[:3])
    l = 0.4122214708*r+0.5363325363*g+0.0514459929*b; m = 0.2119034982*r+0.6806995451*g+0.1073969566*b; s = 0.0883024619*r+0.2817188376*g+0.6299787005*b
    l, m, s = (math.copysign(abs(x)**(1/3), x) for x in (l, m, s))
    return (0.2104542553*l+0.7936177850*m-0.0040720468*s, 1.9779984951*l-2.4285922050*m+0.4505937099*s, 0.0259040371*l+0.7827717662*m-0.8086757660*s)
def from_oklab(L, A, B):
    l = (L+0.3963377774*A+0.2158037573*B)**3; m = (L-0.1055613458*A-0.0638541728*B)**3; s = (L-0.0894841775*A-1.2914855480*B)**3
    return tuple(l2s(x) for x in (4.0767416621*l-3.3077115913*m+0.2309699292*s, -1.2684380046*l+2.6097574011*m-0.3413193965*s, -0.0041960863*l-0.7034186147*m+1.7076147010*s))
def lum(c): r, g, b = (s2l(x) for x in c[:3]); return .2126*r+.7152*g+.0722*b
def cr(a, b): x, y = sorted((lum(a), lum(b)), reverse=True); return (x+.05)/(y+.05)
def over(fg, bg): a = fg[3]; return tuple(round(a*x+(1-a)*y) for x, y in zip(fg[:3], bg[:3])) + (1.0,)

def collect():
    props = {}
    pal = (SRC/"styles"/"palette.css").read_text()
    block = re.search(r':root\[data-theme="light"\] \{(.*?)\}', pal, re.S).group(1) if THEME == "light" else re.search(r':root \{(.*?)\}', pal, re.S).group(1)
    for k, v in re.findall(r'(--pal-[0-9a-f]{6}):\s*([^;]+);', block): props[k] = v.strip()
    files = [SRC/"app.css", SRC/"lib"/"polish.css"] + sorted((SRC/"styles").glob("*.css"))
    for f in files:
        if f.name == "palette.css": continue
        text = re.sub(r'/\*.*?\*/', '', f.read_text(), flags=re.S)
        for m in re.finditer(r':root\s*\{(.*?)\}', text, re.S):
            for k, v in re.findall(r'(--[\w-]+)\s*:\s*([^;]+);', m.group(1)):
                if k.startswith("--pal-"): continue
                props[k] = v.strip()   # later declarations win (incl. @supports overrides)
    return props

PROPS = collect()
def resolve(expr, depth=0):
    """-> (r,g,b,a) or None"""
    expr = expr.strip()
    if depth > 12: return None
    m = re.fullmatch(r'var\((--[\w-]+)\s*(?:,\s*(.+))?\)', expr)
    if m:
        v = PROPS.get(m.group(1))
        return resolve(v, depth+1) if v is not None else (resolve(m.group(2), depth+1) if m.group(2) else None)
    m = re.fullmatch(r'rgb\(var\((--pal-[0-9a-f]{6})\)(?:\s*/\s*([\d.]+%?))?\)', expr)
    if m:
        ch = PROPS.get(m.group(1));
        if not ch: return None
        r, g, b = map(int, ch.split()); a = m.group(2)
        a = 1.0 if a is None else (float(a[:-1])/100 if a.endswith('%') else float(a))
        return (r, g, b, a)
    m = re.fullmatch(r'#([0-9a-fA-F]{6})', expr)
    if m: h = m.group(1); return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), 1.0)
    m = re.fullmatch(r'color-mix\(in (oklch|oklab|srgb),\s*(.+?)\s+(\d+)%\s*,\s*(.+)\)', expr)
    if m:
        a, b = resolve(m.group(2), depth+1), resolve(m.group(4).rstrip(), depth+1); p = int(m.group(3))/100
        if not a or not b: return None
        if m.group(1) == "srgb": return tuple(round(x*p+y*(1-p)) for x, y in zip(a[:3], b[:3])) + (a[3]*p+b[3]*(1-p),)
        La, Aa, Ba = oklab(a); Lb, Ab, Bb = oklab(b)
        if m.group(1) == "oklab": return from_oklab(La*p+Lb*(1-p), Aa*p+Ab*(1-p), Ba*p+Bb*(1-p)) + (a[3]*p+b[3]*(1-p),)
        Ca, Ha = math.hypot(Aa, Ba), math.atan2(Ba, Aa); Cb, Hb = math.hypot(Ab, Bb), math.atan2(Bb, Ab)
        if Cb < 0.02: Hb = Ha
        if Ca < 0.02: Ha = Hb
        dh = Hb-Ha; dh -= 2*math.pi*round(dh/(2*math.pi)); t = 1-p
        L, C, H = La+(Lb-La)*t, Ca+(Cb-Ca)*t, Ha+dh*t
        return from_oklab(L, C*math.cos(H), C*math.sin(H)) + (a[3]*p+b[3]*(1-p),)
    return None

CANVAS = ["--bg", "--bg-deep", "--bg-raise", "--bg-card", "--bg-card-hi"]
canv = {c: resolve(f"var({c})") for c in CANVAS}
TEXT = ["--ink", "--ink-dim", "--ink-faint", "--intel", "--amber", "--alert", "--proof", "--harmos", "--noorix-ink",
        "--aegis", "--bz-gold", "--bz-gold-lo", "--bz-gold-ink", "--c-text"]
print(f"== theme {THEME}; resolved {sum(1 for k in PROPS if resolve(f'var({k})'))} colour properties")
t1 = [(t, c, cr(resolve(f'var({t})'), canv[c])) for t in TEXT if resolve(f'var({t})') for c in CANVAS]
fails1 = [x for x in t1 if x[2] < 4.5]
print(f"T1 text tokens x canvases: {len(t1)} pairs, {len(fails1)} below 4.5")
for t, c, r in sorted(fails1, key=lambda x: x[2]): print(f"   FAIL {t} on {c}: {r:.2f}")

decl = re.compile(r'([^{}]+)\{([^{}]*)\}')
t2, t2f, t3 = 0, [], 0
for f in sorted(SRC.rglob("*")):
    if f.suffix not in (".svelte", ".css") or ".bak" in f.name or f.name == "palette.css": continue
    text = f.read_text(errors="ignore")
    css = "\n".join(re.findall(r'<style[^>]*>(.*?)</style>', text, re.S)) if f.suffix == ".svelte" else text
    css = re.sub(r'/\*.*?\*/', '', css, flags=re.S)
    for sel, body in decl.findall(css):
        col = re.search(r'(?<![-\w])color\s*:\s*([^;]+)', body)
        if not col or ":root" in sel: continue
        bg = re.search(r'(?<![-\w])background(?:-color)?\s*:\s*([^;]+)', body)
        fc = resolve(col.group(1).replace("!important", ""))
        if not fc: continue
        if not bg: t3 += 1; continue
        bc = resolve(bg.group(1).replace("!important", "").strip())
        if not bc: t3 += 1; continue
        base = canv["--bg-card"] + (() if len(canv["--bg-card"]) == 4 else ())
        bc_s = over(bc, base) if bc[3] < 1 else bc
        fc_s = over(fc, bc_s) if fc[3] < 1 else fc
        r = cr(fc_s, bc_s); t2 += 1
        if r < 4.5: t2f.append((round(r, 2), str(f.relative_to(SRC)), sel.strip()[:60], col.group(1).strip()[:40], bg.group(1).strip()[:40]))
print(f"T2 same-rule colour+background pairs: {t2} measured, {len(t2f)} below 4.5")
for x in sorted(t2f)[:60]: print("   FAIL", x)
print(f"T3 colour-only rules (background inherited, needs a rendered DOM): {t3}")
