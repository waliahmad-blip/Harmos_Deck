# THEME CONTRACT

Extracted from the existing frontend on 2026-11-08. These are the values the
code already uses, by frequency. This file records them; it does not invent them.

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

### 6.5 · Still not extracted

| Token group | Status |
|---|---|
| z-index layers | **UNVERIFIED — not extracted.** A layer stack guessed wrong causes bugs that look like logic errors |

No new screen may set a z-index until that is measured. Command is in §7,
extended below.

## 7 · Extraction commands — re-derive any row above
cd "/data/Omen/AI_Projects/Harmos AI/harmos-frontend-v2"

1 colours by frequency
grep -rhoE '#[0-9a-fA-F]{6}\b' src --include='.svelte' --include='.css'
| sort | uniq -c | sort -rn | head -25

2 fonts
grep -rhoE 'font-family:[^;]+' src --include='.svelte' --include='.css' | sort -u

3 durations
grep -rhoE '[0-9.]+m?s\b' src --include='*.svelte' | sort | uniq -c | sort -rn | head -15

4 easing
grep -rhoE 'cubic-bezier([^)]+)' src --include='.svelte' --include='.css' | sort | uniq -c | sort -rn

5 spacing
grep -rhoE '(padding|gap|margin)[^:]:[^;]+' src --include='.svelte' | sort | uniq -c | sort -rn | head -25

6 radius and shadow
grep -rhoE 'border-radius:[^;]+' src --include='.svelte' | sort | uniq -c | sort -rn | head -15
grep -rhoE 'box-shadow:[^;]+' src --include='.svelte' | sort | uniq -c | sort -rn | head -15
# z-index layers
grep -rhoE 'z-index:[^;]+' src --include='*.svelte' | sort | uniq -c | sort -rn | head -15


---

## 8 · What this file does not do

It does not refactor the existing 250 uses of `#22c55e` into `var(--c-pass)`.
That is a separate, reviewable change per file. Naming the tokens is what makes
new screens consistent; migrating old ones is cleanup, not a prerequisite.