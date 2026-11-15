"""Fix every T2 pair (rule sets colour AND background) below 4.5:1, in BOTH themes.

usage: python3 fix_t2.py <frontend-src>
Edits only the failing rule's `color:` value:
  1. translucent text  rgb(var(--pal-x) / a)  -> the smallest a (0.05 steps) passing both themes
  2. otherwise          -> color-mix(in oklch, <colour> P%, var(--ink)), the largest P passing both
Each change is printed: file, selector, before -> after, worst ratio after.
"""
import importlib.util, re, sys, pathlib
HERE = pathlib.Path(__file__).parent; SRC = pathlib.Path(sys.argv[1])
def load(theme):
    sys.argv = ["contrast_audit.py", str(SRC), theme]
    spec = importlib.util.spec_from_file_location(f"ca_{theme}", HERE / "contrast_audit.py")
    m = importlib.util.module_from_spec(spec)
    import io, contextlib
    with contextlib.redirect_stdout(io.StringIO()): spec.loader.exec_module(m)
    return m
D, L = load("dark"), load("light")
def ratio(m, fg_expr, bg_expr):
    fc, bc = m.resolve(fg_expr), m.resolve(bg_expr)
    if not fc or not bc: return None
    bc_s = m.over(bc, m.canv["--bg-card"]) if bc[3] < 1 else bc
    fc_s = m.over(fc, bc_s) if fc[3] < 1 else fc
    return m.cr(fc_s, bc_s)
def both(fg, bg):
    r = [ratio(m, fg, bg) for m in (D, L)]
    return None if None in r else min(r)
changes, unresolved = [], []
decl = re.compile(r'([^{}]+)\{([^{}]*)\}')
for f in sorted(SRC.rglob("*")):
    if f.suffix not in (".svelte", ".css") or ".bak" in f.name or f.name == "palette.css": continue
    text = f.read_text(); new = text
    for sel, body in decl.findall(text):
        col = re.search(r'(?<![-\w])color\s*:\s*([^;]+)', body); bg = re.search(r'(?<![-\w])background(?:-color)?\s*:\s*([^;]+)', body)
        if not col or not bg or ":root" in sel: continue
        fg_expr, bg_expr = col.group(1).replace("!important", "").strip(), bg.group(1).replace("!important", "").strip()
        r = both(fg_expr, bg_expr)
        if r is None or r >= 4.5: continue
        fixed = None
        m = re.fullmatch(r'rgb\(var\((--pal-[0-9a-f]{6})\)\s*/\s*([\d.]+)\)', fg_expr)
        if m:
            a = float(m.group(2))
            while a < 1.0:
                a = round(a + 0.05, 2)
                cand = f"rgb(var({m.group(1)}) / {a})" if a < 1 else f"rgb(var({m.group(1)}))"
                if (both(cand, bg_expr) or 0) >= 4.5: fixed = cand; break
            base = f"rgb(var({m.group(1)}))"
        else:
            base = fg_expr
        if fixed is None:
            for p in range(95, 0, -5):
                cand = f"color-mix(in oklch, {base} {p}%, var(--ink))"
                if (both(cand, bg_expr) or 0) >= 4.5: fixed = cand; break
        if fixed is None:
            # dark text on a bright fill (a filled button): the theme's deepest canvas
            # flips with the theme, which a mix toward --ink cannot do
            for cand in ("var(--bg-deep)", "var(--bg)", "var(--ink)"):
                if (both(cand, bg_expr) or 0) >= 4.5: fixed = cand; break
        if fixed is None: unresolved.append((str(f.relative_to(SRC)), sel.strip()[:50], fg_expr)); continue
        old_body = body; new_body = body.replace(col.group(0), col.group(0).replace(col.group(1).strip(), fixed), 1)
        target = sel + "{" + old_body + "}"
        if target not in new: unresolved.append((str(f.relative_to(SRC)), sel.strip()[:50], "rule text not found for replacement")); continue
        new = new.replace(target, sel + "{" + new_body + "}", 1)
        changes.append((str(f.relative_to(SRC)), sel.strip()[:50], fg_expr, fixed, round(both(fixed, bg_expr), 2)))
    if new != text: f.write_text(new)
for c in changes: print("FIX", c)
print(f"fixed {len(changes)}; unresolved {len(unresolved)}"); [print("UNRESOLVED", u) for u in unresolved]
