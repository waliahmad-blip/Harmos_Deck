"""Wrap top-level instance-script `const X = <init using pal()>` in $derived(...)."""
import re, pathlib, sys
SRC = pathlib.Path(sys.argv[1]); changed = []
def top_level_consts(code):
    i, n, depth, out = 0, len(code), 0, []
    while i < n:
        c = code[i]
        if code.startswith('//', i): i = code.find('\n', i); i = n if i < 0 else i; continue
        if code.startswith('/*', i): i = code.find('*/', i) + 2; continue
        if c in '"\'`':
            q = c; i += 1
            while i < n and code[i] != q:
                i += 2 if code[i] == '\\' else 1
            i += 1; continue
        if c in '([{': depth += 1
        elif c in ')]}': depth -= 1
        elif depth == 0 and re.match(r'(?:(?<=\n)|^)\s*const\s', code[i:i+12]) and (i == 0 or code[i-1] == '\n'):
            m = re.match(r'(\s*const\s+([A-Za-z_$][\w$]*)\s*(?::\s*[^=]+?)?=\s*)', code[i:])
            if m:
                start = i + m.end(); j, d = start, 0
                while j < n:
                    ch = code[j]
                    if ch in '"\'`':
                        q = ch; j += 1
                        while j < n and code[j] != q: j += 2 if code[j] == '\\' else 1
                    elif ch in '([{': d += 1
                    elif ch in ')]}': d -= 1
                    elif ch == ';' and d == 0: break
                    elif ch == '\n' and d == 0 and not code[start:j].rstrip().endswith((',', '?', ':', '+', '||', '&&', '=')): break
                    j += 1
                out.append((m.group(2), start, j)); i = j; continue
        i += 1
    return out
for p in sorted(SRC.rglob('*.svelte')):
    t = p.read_text()
    m = re.search(r'(<script(?![^>]*context=)[^>]*>)(.*?)(</script>)', t, re.S)
    if not m or 'pal(' not in m.group(2): continue
    code = m.group(2); edits = []
    for name, s, e in top_level_consts(code):
        init = code[s:e]
        if 'pal(' in init and not init.lstrip().startswith(('$derived', '$state', '$props', 'function', '(', 'async')) and '=>' not in init.split('\n')[0][:40]:
            edits.append((s, e, name))
    for s, e, name in reversed(edits):
        code = code[:s] + '$derived(' + code[s:e].rstrip() + ')' + code[s:e][len(code[s:e].rstrip()):] + code[e:]
    if edits:
        p.write_text(t[:m.start(2)] + code + t[m.end(2):]); changed.append((str(p.relative_to(SRC)), [n for _, _, n in edits]))
for f, names in changed: print(f, names)
print('files', len(changed), 'consts wrapped', sum(len(n) for _, n in changed))
