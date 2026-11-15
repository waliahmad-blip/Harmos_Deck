"""Scripted manual patches applied after codemod.py (each asserts it applied)."""
import re, sys, pathlib
SRC = pathlib.Path(sys.argv[1])
def edit(rel, pairs, regex=False):
    p = SRC / rel; s = p.read_text(encoding="utf-8")
    for a, b in pairs:
        n = len(re.findall(a, s)) if regex else s.count(a)
        assert n >= 1, (rel, a[:80]); s = re.sub(a, b, s) if regex else s.replace(a, b)
    p.write_text(s, encoding="utf-8")
def ensure_import(rel, spec):
    p = SRC / rel; s = p.read_text()
    if "import { pal }" in s: return
    m = re.search(r'<script(?![^>]*context=)[^>]*>', s); p.write_text(s[:m.end()] + f'\n  import {{ pal }} from "{spec}";' + s[m.end():])
# 1. pre-existing bug: style attribute without braces never rendered its colour (deliberate visual fix)
edit("routes/FleetModule.svelte", [('style="color:avgLoad>80?pal("ef4444"):avgLoad>60?pal("f59e0b"):pal("22c55e")"',
      'style="color:{avgLoad>80?pal("ef4444"):avgLoad>60?pal("f59e0b"):pal("22c55e")}"')])
# 2. module constants evaluated once: getters (SVG stroke) / CSS var form (style only)
edit("lib/revenue.ts", [('    color: pal("00e5ff"),', '    get color() { return pal("00e5ff"); },  // getter: follows the theme on every read'),
                        ('    color: pal("a855f7"),', '    get color() { return pal("a855f7"); },'),
                        ('    color: pal("f59e0b"),', '    get color() { return pal("f59e0b"); },')])
edit("lib/bazar.svelte.ts", [('critical: pal("ff2d55"),', 'critical: "rgb(var(--pal-ff2d55))",')])
p = SRC / "lib/bazar.svelte.ts"; s = p.read_text()
if s.count("pal(") == 0: p.write_text(s.replace('import { pal } from "./palette.svelte";\n', ''))
# 3. template-literal colours with a dynamic alpha (invisible to the literal regex)
edit("routes/ask/AskHome.svelte", [("ctx.fillStyle = `rgba(74, 239, 247, ${twinkle * 0.5})`;", 'ctx.fillStyle = pal("4aeff7", twinkle * 0.5);')])
edit("routes/SynodModule.svelte", [("return `rgba(34,197,94,${0.15 + v * 0.75})`;", 'return pal("22c55e", 0.15 + v * 0.75);'),
                                   ("return `rgba(239,68,68,${0.15 + -v * 0.75})`;", 'return pal("ef4444", 0.15 + -v * 0.75);')])
edit("routes/bazar/w/MerkleRain.svelte", [("ctx!.strokeStyle = `rgba(255, 255, 255, ${a.toFixed(3)})`;", 'ctx!.strokeStyle = pal("ffffff", Number(a.toFixed(3)));')])
ensure_import("routes/ask/AskHome.svelte", "../../lib/palette.svelte")
ensure_import("routes/bazar/w/MerkleRain.svelte", "../../../lib/palette.svelte")
# 4. main.ts: palette tokens and theme module load before every stylesheet
edit("main.ts", [('import "./app.css";', 'import "./styles/palette.css";\nimport "./lib/palette.svelte";\nimport "./app.css";')])
print("post patches applied")
