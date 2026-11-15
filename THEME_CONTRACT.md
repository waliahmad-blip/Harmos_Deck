# THEME CONTRACT

> STATUS 2026-11-16: colour values here predate D158 §8 (generated light palette in palette.css) and D158 §10 (AA text variants --noorix-ink and --bz-gold-lo). Not re-checked against palette.css or app.css in this pass: UNVERIFIED. The ledger governs.

Extracted from the existing frontend on 2026-11-08. Spacing, radius and shadow
were extracted that day; z-index was extracted the same day from an untruncated
census. These are the values the code already uses, by frequency. This file
records them; it does not invent them.

Ledger: §29, D110, C15. Every new screen uses these and no others.

---

## 1 · Rule

A new file may use only the tokens below. If a value is genuinely missing, this
file is amended first, and the amendment is the reviewed change — not the screen
that needed it.

Extraction commands are in §7 so any value here can be re-derived.

---

## 2 · Colour — eight canonical, by usage count

| Token | Value | Uses | Role |
|---|---|---|---|
| `--c-pass` | `#22c55e` | 250 | USE verdict, LIVE state, success |
| `--c-caution` | `#f59e0b` | 201 | CHECK verdict, warning, pending |
| `--c-brand` | `#00e5ff` | 157 | primary accent, brand, links |
| `--c-fail` | `#ef4444` | 125 | DO NOT USE verdict, error, breaker tripped |
| `--c-accent-2` | `#a855f7` | 92 | secondary accent |
| `--c-accent-2-soft` | `#c084fc` | 35 | secondary accent, muted |
| `--c-text` | `#e8e8e8` | 26 | body text |
| `--c-bg` | `#020406` | 22 | page background |

Supporting, in frequency order: `#f5f5f5` (21), `#fbbf24` (20), `#38bdf8` (16),
`#14b8a6` (15), `#e8ecf1` (14), `#fb7185` (13), `#6b6b6b` (13), `#ffffff` (12),
`#3080ff` (11), `#10b981` (10).

### The finding this table carries

The four most-used colours **already are** the four ASK verdict colours. ASK needs
no new palette, only the existing one named:

| Verdict | Token | Existing use |
|---|---|---|
| USE | `--c-pass` | 250 uses, the dominant success colour |
| CHECK | `--c-caution` | 201 uses, the dominant warning colour |
| DO NOT USE | `--c-fail` | 125 uses, the dominant error colour |
| UNKNOWN | `--c-text` muted, or `#6b6b6b` | 13 uses, the neutral grey |

That is why the verdict UI can ship without a design change: the semantics were
already there.

---

## 3 · Typography

| Token | Value |
|---|---|
| `--font-mono` | `"JetBrains Mono", monospace` |
| `--font-display` | `"Orbitron", sans-serif` |
| `--font-body` | system stack, `inherit` in most components |

Usage rule from the deck design system (§11 of the ledger): **monospace for
machine output, humanist for human words.** Receipt ids, hashes, verdicts,
fingerprints are mono. Prose is body.

`--font-display` (Orbitron) is reserved for titles and brand. It must not be used
for data.

---

## 4 · Duration — nine values, by usage count

| Token | Value | Uses |
|---|---|---|
| `--d-1` | `0.15s` | 37 |
| `--d-2` | `0.2s` | 88 |
| `--d-3` | `0.22s` | 22 |
| `--d-4` | `0.25s` | 33 |
| `--d-5` | `0.3s` | 53 |
| `--d-6` | `0.35s` | 18 |
| `--d-7` | `0.4s` | 43 |
| `--d-8` | `0.5s` | 51 |
| `--d-9` | `0.6s` | 35 |

Long: `1s` (17), `1.2s` (17), `2s` (18) for ambient loops; `15s` (23) for
background cycles.

The codebase already aliases these as `--silk-1` through `--silk-4` with
fallbacks, e.g. `var(--silk-1, 160ms)`. Those aliases are the intended
interface and are preferred over the literals.

---

## 5 · Easing

Named variables already in use, in preference order:

| Token | Seen as |
|---|---|
| `--ease-out` | the dominant curve, ~40 uses |
| `--ease-spring` | overshoot, for entries and stamps |
| `--ease-beat` | ambient pulsing |
| `--ease-in-out` | loops |
| `--silk-out` / `--silk-spring` / `--silk-in` / `--silk-in-out` | aliases with fallbacks |

Literal curves present, and permitted: `cubic-bezier(0.22,1,0.36,1)` (ease-out
strong), `cubic-bezier(0.3,1.2,0.3,1)` and `cubic-bezier(0.3,1.1,0.4,1)`
(spring), `cubic-bezier(0.6,0,0.9,0.4)` (accelerate).

---

## 6 · Spacing, radius, shadow — extracted 2026-11-08

These are measured counts, not a designed scale. The vocabulary is ACCRUED: 30+
components were built independently and the values converged without a system.
Recording that honestly is the point; inventing a clean scale now would touch
500+ lines and is a separate decision.

### 6.1 · Gap — nine values in active use

| Value | Uses | Note |
|---|---|---|
| `8px` | 228 | de facto base unit |
| `10px` | 143 | |
| `6px` | 140 | |
| `12px` | 102 | |
| `5px` | 69 | |
| `4px` | 58 | |
| `3px` | 57 | tightest rhythm in use |
| `14px` | 54 | |
| `16px` | 49 | |

Rule for new code: use `8px`, `6px`, `12px` or `4px`. Those four carry 528 of
the 900 uses and form a coherent 2px grid. A new `7px` or `9px` is how this
table got to nine rows.

### 6.2 · Border radius — eight values, one of them a smell

| Value | Uses | Note |
|---|---|---|
| `6px` | 96 | dominant panel radius |
| `50%` | 93 | circles and pills — a shape, not a size |
| `4px` | 83 | small controls |
| `8px` | 81 | |
| `2px` | 75 | hairline |
| `3px` | 70 | |
| `7px` | 51 | **between 6 and 8 with no rationale** |
| `10px` | 44 | |

Rule for new code: `4px` for controls, `6px` for panels, `50%` for circular.
Do not add `7px` to a new file. It exists 51 times already and is the clearest
single sign that these were chosen per-component rather than derived.

### 6.3 · Padding — the three dominant patterns

| Value | Uses |
|---|---|
| `10px 12px` | 43 |
| `8px 10px` | 39 |
| `3px 8px` | 37 |

Rule for new code: pick one of these three. They cover 119 uses and are the
closest thing to a convention the codebase has.

### 6.4 · Shadow — three real patterns plus glow overlays

| Value | Uses | Role |
|---|---|---|
| `none` | 19 | flat by default; most surfaces carry no shadow |
| `inset 0 0 40px rgba(0,0,0,0.25), 0 4px 16px rgba(0,0,0,0.25)` | 10 | large panel |
| `inset 0 0 30px rgba(0,0,0,0.3), 0 2px 8px rgba(0,0,0,0.2)` | 9 | medium panel |
| `0 0 8px #22c55e` | 4 | pass-state glow |
| `0 0 6px rgba(245,158,11,0.7)` | 3 | caution-state glow |
| `var(--bz-shadow-gold)`, `var(--bz-shadow-gold-hi)`, `var(--proof-glow)` | 8 | named, already tokenised |

Rule for new code: use the large or medium panel shadow, or none. Glow is
reserved for STATE — pass, caution, proof — and a glow on a neutral surface
dilutes the signal the glow exists to carry.

### 6.5 · z-index — extracted 2026-11-08, untruncated census

Measured with the §7 commands. In `.svelte`: 134 raw matches, one of which is
prose (a comment fragment, `z-index:250 and would otherwise`), so **133
declarations over 34 distinct literal values**. In `.css`: **7 declarations —
5 through the four semantic tokens, 2 hardcoded `z-index: 1`.**

**The intended interface — the semantic tokens, all in `.css`:**

| Token | Uses | Role |
|---|---|---|
| `--z-backdrop` | 2 | behind everything |
| `--z-overlay` | 1 | modal overlay |
| `--z-focus` | 1 | topmost emphasis |
| `--z-toast` | 1 | transient notifications |

**What actually exists — the 133 literals, in six bands:**

| Band | Values present | Uses | What lives there |
|---|---|---|---|
| base 0–10 | 0 · 1 · 2 · 3 · 4 · 5 · 6 · 7 · 8 · 10 | 99 | stacking inside a component; `0` (22 uses) is a stacking-context reset, not a smell |
| overlay 40–61 | 40 · 41 · 50 · 51 · 60 · 61 | 12 | sticky bars, dropdowns, chips — the +1 pairs (40/41, 50/51, 60/61) are hand-tuned "one above its base" |
| chrome 80 | 80 | 1 | a single nav/header layer |
| popovers 96–119 | 96 · 99 · 100 · 101 · 105 · 110 · 115 · 116 · 118 · 119 | 11 | toasts, menus, dialogs — the densest hand-tuned band |
| high 200 | 200 | 3 | one high modal/drawer |
| topmost 250–400 | 250 · 260 · 270 · 300 · 320 · 400 | 7 | tooltips, celebration, debug overlays |

By frequency, all 34: `1` (45) · `0` (22) · `2` (7) · `10` (7) · `3` (4) ·
`7` (4) · `60` (4) · `4` (3) · `5` (3) · `40` (3) · `200` (3) · `6` (2) ·
`8` (2) · `50` (2) · `100` (2) · `260` (2) · one use each: `41` `51` `61`
`80` `96` `99` `101` `105` `110` `115` `116` `118` `119` `250` `270` `300`
`320` `400`.

**What the values imply.** The same story as §6: **accrued, not designed.**
A semantic layer vocabulary exists and is coherent — but it carries only 5 of
140 declarations (3.6%); 95% of layer decisions are per-component literals. The
bands themselves are orderly — nothing below 0, nothing above 400, no band
interleaving — so the accrued stack is usable today. The fragility is the +1
pairs and the 96–119 cluster: eleven values hand-tuned to sit "one above"
something, which is where z-index conflicts begin when two components meet.

**Rule for new code:**

1. Prefer the four `--z-*` tokens when the layer fits; that is why they exist.
2. A literal is permitted only if it is one of the 34 values above.
3. A NEW value — anything not in the table — requires amending this contract
   first (§1).
4. Nothing may exceed 400. A component needing above-400 is misdesigned, not
   under-layered.
5. `z-index: 0` is a legitimate stacking-context reset.

---

## 7 · Extraction commands — re-derive any row above

```bash
cd "/data/Omen/AI_Projects/Harmos AI/harmos-frontend-v2"

# 1 · colours by frequency
grep -rhoE '#[0-9a-fA-F]{6}\b' src --include='*.svelte' --include='*.css' | sort | uniq -c | sort -rn | head -25

# 2 · fonts
grep -rhoE 'font-family:[^;]+' src --include='*.svelte' --include='*.css' | sort -u

# 3 · durations
grep -rhoE '[0-9.]+m?s\b' src --include='*.svelte' | sort | uniq -c | sort -rn | head -15

# 4 · easing
grep -rhoE 'cubic-bezier\([^)]+\)' src --include='*.svelte' --include='*.css' | sort | uniq -c | sort -rn

# 5 · spacing
grep -rhoE '(padding|gap|margin)[^:]:[^;]+' src --include='*.svelte' | sort | uniq -c | sort -rn | head -25

# 6 · radius and shadow
grep -rhoE 'border-radius:[^;]+' src --include='*.svelte' | sort | uniq -c | sort -rn | head -15
grep -rhoE 'box-shadow:[^;]+' src --include='*.svelte' | sort | uniq -c | sort -rn | head -15

# 7 · z-index, .svelte — UNTRUNCATED: a head cut hides the tail bands
grep -rhoE 'z-index:[^;]+' src --include='*.svelte' | sort | uniq -c | sort -rn

# 8 · z-index, .css — where the semantic tokens live
grep -rhoE 'z-index:[^;]+' src --include='*.css' | sort | uniq -c | sort -rn
```

---

## 8 · What this file does not do

It does not refactor the existing 250 uses of `#22c55e` into `var(--c-pass)`.
That is a separate, reviewable change per file. Naming the tokens is what makes
new screens consistent; migrating old ones is cleanup, not a prerequisite.

---

## 9 · Amendment, 2026-11-15: the binding token layer

Founder ruling, 2026-11-15, made during FRONTEND_POLISH_TASK.md phase 1.

### 9.1 · Finding
The `--c-*` colour names (§2) and the `--d-1`…`--d-9` duration names (§4) are
not defined as CSS custom properties anywhere in `src/`. Measured 2026-11-15:
`grep -rE -- "--(c-pass|d-1)\s*:" src` returns nothing. They are labels for
extracted literals, not tokens a stylesheet can `var()`. `--ease-in-out` (§5)
is not defined either. The `--silk-*` easings are defined only in
`src/styles/bazar-exchange.css`. The existing motionRegistry.ts entries that
reference `--d-*` and `--ease-in-out` therefore name tokens that do not
resolve. This amendment
records that and changes none of them.

### 9.2 · Ruling
**`src/app.css :root` is the binding token layer for new code.** The token
families are:

- canvas: `--bg`, `--bg-deep`, `--bg-raise`, `--bg-card`, `--bg-card-hi`
- hairlines: `--line`, `--line-strong`, `--line-plain`
- ink: `--ink`, `--ink-dim`, `--ink-faint`
- signals: `--intel`, `--amber`, `--proof`, `--alert`, with their `-dim` and
  `-glow` forms
- triad: `--harmos`, `--noorix`, `--aegis`
- data viz: `--viz-*`
- spacing, radius, z-index: `--sp-*`, `--r-*`, `--z-*`
- durations and easings: `--dur-*`, `--ease-*`

§2–§5 above remain the historical extraction record.

### 9.3 · Tokens added by polish.css
These are derived only, all prefixed `--pl-`:

- `--pl-{proof,intel,amber,alert,harmos,noorix}-{hover,active}`
- `--pl-focus-ring`, `--pl-surface-hover`
- `--pl-{proof,intel,amber}-glow`
- registered properties `--pl-edge` and `--pl-fill`

Each is a `color-mix` of the §9.2 tokens, or falls back to its base token. No
new palette value is introduced.

**Flag:** the mixes are `in oklab`, not `in oklch`. Measured: OKLCH mixing toward
`--ink` rotates hue by up to 25.7° (amber turns olive), while OKLab stays within
1.1°. Awaiting founder confirmation.

**Usage rule from measured contrast:**

| Variant | Minimum contrast | Use |
|---|---|---|
| `-hover` | ≥ 5.41 | text |
| `-active` | ≥ 3.31 | non-text only |
| `--pl-focus-ring` | ≥ 12.57 | focus ring |

### 9.4 · Later the same day: names defined, `--ink-faint` raised
The founder ordered both fixes.

1. **Names defined.** `app.css` now defines every §2, §4 and §5 name in a
   separate additive `:root` block.
   - The `--c-*` colour names alias the §9.2 tokens: `--c-pass` → `--intel`,
     `--c-caution` → `--amber`, `--c-brand` → `--harmos`, `--c-fail` →
     `--alert`, `--c-accent-2` → `--noorix`, `--c-text` → `--ink`,
     `--c-bg` → `--bg`.
   - `--c-accent-2-soft` is a `color-mix` of `--noorix` toward `--ink`.
   - The aliases render the app.css values, **not** the §2 literals; for
     example `--c-pass` is `#3df08a`, not `#22c55e`.
   - `--d-1`…`--d-9` carry the §4 values exactly.
   - `--ease-in-out` is the `ease-in-out` keyword, which the shell's
     `breathe` and `pulse-glow` animations already use.
   - No file in `src/` used any of these names, so the block changed no
     rendered pixel.
2. **`--ink-faint` raised** from `#56636f` to `#768490`. That is the minimal
   OKLCH lightness raise, with hue and chroma kept, that clears 4.5:1 on all
   four canvases: `--bg` 5.14, `--bg-raise` 4.94, `--bg-card` 4.78,
   `--bg-card-hi` 4.51. It stays below `--ink-dim` on every canvas. This is a
   visible change: 145 `var(--ink-faint)` uses get lighter.
   Measured 2026-11-15, from `harmos-frontend-v2/`:
   `grep -ro 'var(--ink-faint' src --exclude='*.bak*' | wc -l` → 145, in 35
   files, identical file-for-file to `git grep -o 'var(--ink-faint' HEAD -- src`.
   The six gitignored `*.bak*` files under `src/` hold 14 more; they are not
   built and are not counted. (A figure of 159 reported earlier the same day
   counted them, and was wrong.)
   The same day, the five custom properties that were read but never set
   (`--ring-color`, `--reveal-delay`, `--triad-delay`, `--edge-c`,
   `--card-accent-rgb`) were defined or removed. Every consumer of all five
   sits in a class no markup uses, or in `ModuleGrid.svelte`, which nothing
   mounts. No rendered pixel changed.