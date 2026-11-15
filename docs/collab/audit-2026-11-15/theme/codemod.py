"""Light-theme step 1: tokenize every hard-coded colour in harmos-frontend-v2/src.

Usage: python3 codemod.py <frontend-root> <out-report.json>

Rules (each replacement is reversible: the dark palette value IS the original):
  * CSS contexts (.css, <style>, style="..." attributes, style: directives):
        #rrggbb / rgb(...)   -> rgb(var(--pal-<hex>))
        #rrggbbaa / rgba(...)-> rgb(var(--pal-<hex>) / <alpha as written>)
  * JS/TS contexts and SVG presentation attributes (var() is not valid there):
        a string that IS one colour  -> pal("<hex>"[, alpha])  (palette.ts)
        a colour inside a longer string -> the CSS var() form (that string is CSS)
        fill="#..." on an SVG element    -> fill={pal("<hex>")}
Files whose colours go to a canvas are listed in the report for manual review.
"""
import colorsys, json, math, pathlib, re, sys

ROOT = pathlib.Path(sys.argv[1]); SRC = ROOT / "src"; REPORT = pathlib.Path(sys.argv[2])
HEX = r'(?<!&)#(?:[0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{4}|[0-9a-fA-F]{3})(?![0-9a-zA-Z_-])'
RGB = r'rgba?\(\s*(\d{1,3})\s*[, ]\s*(\d{1,3})\s*[, ]\s*(\d{1,3})\s*(?:[,/]\s*([\d.]+%?)\s*)?\)'
LIT = re.compile(f'({HEX})|({RGB})')
SVG_ATTRS = ("fill", "stroke", "stop-color", "flood-color", "lighting-color", "color")
CANVAS_FILES = set()


def parse(lit: str):
    """-> (hex6, alpha_text or None) ; None if not a plain sRGB literal we own."""
    if lit.startswith("#"):
        h = lit[1:].lower()
        if len(h) in (3, 4): h = "".join(c * 2 for c in h)
        a = None
        if len(h) == 8:
            aa = int(h[6:], 16)
            a = None if aa == 255 else f"{aa / 255:.4f}".rstrip("0").rstrip(".")
            if a == "0": a = "0"
        return h[:6], a
    m = re.fullmatch(RGB, lit)
    if not m: return None
    r, g, b = (int(m.group(i)) for i in (1, 2, 3))
    if max(r, g, b) > 255: return None
    a = m.group(4)
    if a is not None and a.strip() in ("1", "1.0", "100%"): a = None
    return f"{r:02x}{g:02x}{b:02x}", a


def css_form(h, a):
    return f"rgb(var(--pal-{h}))" if a is None else f"rgb(var(--pal-{h}) / {a})"


def js_form(h, a):
    return f'pal("{h}")' if a is None else f'pal("{h}", {a if not a.endswith("%") else float(a[:-1]) / 100})'


def spans(text, suffix):
    """[(kind, start, end)] for a .svelte file's style/script blocks."""
    out = []
    if suffix == ".svelte":
        for m in re.finditer(r'(<style[^>]*>)(.*?)</style>', text, re.S): out.append(("style", m.start(2), m.end(2)))
        for m in re.finditer(r'(<script[^>]*>)(.*?)</script>', text, re.S): out.append(("script", m.start(2), m.end(2)))
    return out


def markup_context(text, pos):
    """Inside a markup attribute? -> ('style-attr'|'svg-attr'|'expr'|'other', attr)."""
    tag_open = text.rfind("<", 0, pos); tag_close = text.rfind(">", 0, pos)
    brace_depth = text.count("{", text.rfind("\n", 0, pos), pos) - text.count("}", text.rfind("\n", 0, pos), pos)
    if tag_open > tag_close:  # inside a tag
        seg = text[tag_open:pos]
        m = re.search(r'([\w:-]+)\s*=\s*(["\']?)([^"\']*)$', seg)
        if m:
            attr = m.group(1)
            if attr == "style" or attr.startswith("style:"): return "style-attr", attr
            if attr in SVG_ATTRS and m.group(2): return "svg-attr", attr
            if m.group(2) == "" or "{" in m.group(3) or brace_depth > 0: return "expr", attr
            return "other-attr", attr
    if brace_depth > 0: return "expr", None
    return "other", None


def is_whole_string(text, s, e):
    if s == 0 or e >= len(text): return False
    q = text[s - 1]
    return q in "\"'`" and text[e] == q


ATTR = re.compile(r'(\s)([A-Za-z_:][\w:.-]*)=(["\'])([^"\'{}]*?)\3')


def rewrite_static_attrs(text, blocks, sites):
    """Static markup attributes (not style=) that hold colours -> attr={`...${pal()}...`}."""
    out, last, used = [], 0, False
    for m in ATTR.finditer(text):
        if any(x <= m.start() < y for _, x, y in blocks): continue
        name, value = m.group(2), m.group(4)
        if name == "style" or name.startswith("style:") or not LIT.search(value): continue
        if text.rfind("<", 0, m.start()) <= text.rfind(">", 0, m.start()): continue  # not inside a tag
        parts, pos = [], 0
        for c in LIT.finditer(value):
            parsed = parse(c.group(0))
            if parsed is None: continue
            h, a = parsed
            parts.append(value[pos:c.start()].replace("`", "\\`")); parts.append("${" + js_form(h, a) + "}"); pos = c.end()
            sites.append({"line": text.count("\n", 0, m.start()) + 1, "from": c.group(0), "to": js_form(h, a),
                          "hex": h, "alpha": a, "kind": f"attr:{name}"})
        parts.append(value[pos:].replace("`", "\\`"))
        out.append(text[last:m.start()]); out.append(f"{m.group(1)}{name}={{`{''.join(parts)}`}}"); last = m.end(); used = True
    out.append(text[last:])
    return "".join(out), used


def transform(path: pathlib.Path, report):
    text = path.read_text(encoding="utf-8")
    pre_sites, pre_used = [], False
    if path.suffix == ".svelte":
        text, pre_used = rewrite_static_attrs(text, spans(text, ".svelte"), pre_sites)
    if re.search(r"getContext\(['\"](2d|webgl2?)", text): CANVAS_FILES.add(str(path.relative_to(ROOT)))
    blocks = spans(text, path.suffix)
    out, last, sites, needs_pal = [], 0, list(pre_sites), pre_used
    for m in LIT.finditer(text):
        parsed = parse(m.group(0))
        if parsed is None: continue
        h, a = parsed
        s, e = m.start(), m.end()
        if path.suffix == ".css": kind = "css"
        elif path.suffix == ".ts": kind = "js"
        else:
            kind = next((k for k, x, y in blocks if x <= s < y), None)
            if kind == "style": kind = "css"
            elif kind == "script": kind = "js"
            else:
                ctx, attr = markup_context(text, s)
                kind = {"style-attr": "css", "svg-attr": "svg-attr", "expr": "js"}.get(ctx, "js")
        if kind == "css":
            rep = css_form(h, a)
        elif kind == "svg-attr":
            q = text[s - 1]
            if q in "\"'" and text[e] == q:
                s, e = s - 1, e + 1; rep = "{" + js_form(h, a) + "}"; needs_pal = True
            else:
                rep = css_form(h, a)  # part of a longer attribute value
        else:  # js
            if is_whole_string(text, s, e):
                s, e = s - 1, e + 1; rep = js_form(h, a); needs_pal = True
            else:
                rep = css_form(h, a)
        out.append(text[last:s]); out.append(rep); last = e
        sites.append({"line": text.count("\n", 0, m.start()) + 1, "from": m.group(0), "to": rep,
                      "hex": h, "alpha": a, "kind": kind})
    if not sites: return None
    out.append(text[last:]); new = "".join(out)
    if needs_pal: new = add_import(path, new)
    path.write_text(new, encoding="utf-8")
    report[str(path.relative_to(ROOT))] = sites
    return sites


def add_import(path, text):
    rel = pathlib.Path(*([".."] * (len(path.relative_to(SRC).parts) - 1)))
    spec = (str(rel / "lib" / "palette.svelte") if str(rel) != "." else "./lib/palette.svelte")
    if not spec.startswith("."): spec = "./" + spec
    if path.parent == SRC / "lib": spec = "./palette.svelte"
    line = f'import {{ pal }} from "{spec}";'
    if path.suffix == ".ts":
        if "palette.svelte" in text: return text
        return line + "\n" + text
    m = re.search(r'<script(?![^>]*context=)[^>]*>', text)
    if m:
        return text[:m.end()] + "\n  " + line + text[m.end():]
    return f'<script lang="ts">\n  {line}\n</script>\n' + text


def main():
    report = {}
    for p in sorted(SRC.rglob("*")):
        if p.suffix not in (".svelte", ".css", ".ts") or ".bak" in p.name: continue
        if p.name in ("palette.svelte.ts", "palette.css"): continue
        transform(p, report)
    hexes = sorted({s["hex"] for sites in report.values() for s in sites})
    REPORT.write_text(json.dumps({"files": report, "hexes": hexes, "canvas_files": sorted(CANVAS_FILES)}, indent=1))
    n = sum(len(v) for v in report.values())
    kinds = {}
    for v in report.values():
        for s in v: kinds[s["kind"]] = kinds.get(s["kind"], 0) + 1
    print(f"files changed {len(report)}; sites {n}; unique base colours {len(hexes)}; by kind {kinds}")
    print("canvas files:", sorted(CANVAS_FILES))


if __name__ == "__main__":
    main()
