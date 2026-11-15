import re, sys, pathlib
SRC = pathlib.Path(sys.argv[1])
p = SRC / "routes/OracleModule.svelte"; s = p.read_text()
a = '  const V = $derived(pal("a855f7"), VC = pal("c084fc"), VA = "168,85,247");'
assert s.count(a) == 1; s = s.replace(a, '  const V = $derived(pal("a855f7"));\n  const VC = $derived(pal("c084fc"));\n  const VA = "168,85,247";')
s, n = re.subn(r'(label: "(?:sla|breach)", c: )V \}', r'\1pal("a855f7") }', s); assert n == 2
p.write_text(s); print("post-derive patches applied")
