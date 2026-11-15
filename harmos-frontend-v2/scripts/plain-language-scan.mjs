#!/usr/bin/env node
// HARMOS plain-language gate.
//
// A backstop, not a fix: the source text gets corrected, and this exists so a
// mistake cannot reach a screen. Every way of doing nothing is exit 2.
//
//   node scripts/plain-language-scan.mjs src
//   node scripts/plain-language-scan.mjs src --strict --max-warnings 0
//   node scripts/plain-language-scan.mjs src --changed          (git diff HEAD)
//   node scripts/plain-language-scan.mjs src --write-baseline scripts/scan-baseline.json
//   node scripts/plain-language-scan.mjs src --baseline scripts/scan-baseline.json
//   node scripts/plain-language-scan.mjs src --sarif > scan.sarif
//   node scripts/plain-language-scan.mjs --self-test
//   node scripts/plain-language-scan.mjs --list-rules
import { readdir, readFile, writeFile } from 'node:fs/promises';
import { execFileSync } from 'node:child_process';
import { join, extname, resolve, relative, sep } from 'node:path';
import { pathToFileURL } from 'node:url';

const EXIT_CLEAN = 0;
const EXIT_FINDINGS = 1;
const EXIT_BROKEN = 2;

const SCANNED_EXT = new Set(['.svelte', '.ts', '.js', '.mjs']);
const SKIP_DIRS = new Set([
  'node_modules', 'dist', 'coverage', 'vendor', '.svelte-kit', '.git', '.vite', 'backend', 'staging',
]);

const RULE_META = {
  'retired-claim': 'error',
  unsupported: 'error',
  'missing-status': 'error',
  'numeral-in-prose': 'error',
  'pq-on-zk': 'error',
  'zk-covers-fees': 'error',
  'gated-slogan': 'error',
  'inline-english': 'warning',
};

const RULE_HELP = {
  'retired-claim': 'A claim the product has retired reached a screen. Correct the source text.',
  unsupported: 'A claim the system cannot currently support.',
  'missing-status': 'An IN BUILD capability is shown without its status word.',
  'numeral-in-prose': 'A count was typed into prose instead of read from plane_count().',
  'pq-on-zk': 'Post-quantum wording attached to the conservation proof, which records post_quantum false.',
  'zk-covers-fees': 'The shipped proof is a two-input total; the three-flow model is IN BUILD.',
  'gated-slogan': 'The final slogan rendered or imported before a block height exists.',
  'inline-english': 'User-visible English written outside copy.ts.',
};

// Hardware custody, the WASM sandbox, the PUF binding, the SLH-DSA second
// signature and the three-flow model are IN BUILD. None may read as working.
const RETIRED = [
  [/\bHSMs?\b/, 'hardware-backed key custody is IN BUILD; Citadel runs software keys'],
  [/HSM-backed/i, 'say "hardware-backed key custody, IN BUILD"'],
  [/hardware[- ]attested/i, 'nothing on this host is attested'],
  [/\bSEV-SNP\b/i, 'no confidential VM is running'],
  [/\bTEE\b/, 'no trusted execution environment exists'],
  [/WASM sandbox/i, 'WASM is IN BUILD; say process-isolated today'],
  [/\bsandboxed\b/i, 'say process-isolated today, WASM in build'],
  [/\bdual signature\b/i, 'the SLH-DSA second signature is IN BUILD'],
  [/qualified timestamp/i, 'not a capability we hold'],
  [/\breplicated\b/i, 'not a capability we hold'],
  [/Hamzista/i, 'retired display claim'],
  [/\bForbes\b/i, 'data-room status only, never a page'],
  [/1M pre-qualified/i, 'retired display claim'],
];

const UNSUPPORTED = [
  [/\bforever\b/i, 'no anchored checkpoint exists'],
  [/live exchange/i, 'no exchange carries volume'],
  [/settle in milliseconds/i, 'no rail settles in ms'],
  [/every receipt is permanent/i, 'the root is not on Bitcoin'],
  [/\bdeferred\b/i, 'DEFERRED is a retired word: use CURRENT, IN BUILD or RETIRED'],
];

const IN_BUILD_ONLY = /HSM|hardware-backed|PUF|SLH-DSA|three-flow|WASM/i;
const STATUS_WORD = /\bIN BUILD\b/;
const SLOGAN = 'AI spends. Bitcoin remembers. HARMOS proves it.';
const NUMBER_WORDS = 'one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty';
const NUMERAL = new RegExp(
  `\\b(?:\\d{1,4}|${NUMBER_WORDS})\\s+(?:sovereigns?|modules?|planes?|surfaces?)\\b` +
    `|\\b\\d{1,4}\\s+(?:operators?|nodes?|receipts?|agents?)\\b`,
  'i',
);

function skipped(name) {
  return SKIP_DIRS.has(name) || name.includes('.bak');
}

export function lineStarts(text) {
  const starts = [0];
  for (let i = 0; i < text.length; i += 1) if (text[i] === '\n') starts.push(i + 1);
  return starts;
}

export function lineOf(starts, offset) {
  let low = 0;
  let high = starts.length - 1;
  while (low < high) {
    const mid = (low + high + 1) >> 1;
    if (starts[mid] <= offset) low = mid;
    else high = mid - 1;
  }
  return low + 1;
}

// Every transform below keeps the string the same length, so one offset map
// serves the whole file and line numbers never drift.
function blankMatch(text, re) {
  return text.replace(re, (block) => block.replace(/[^\n]/g, ' '));
}

export function blankFences(text) {
  return blankMatch(blankMatch(text, /<script\b[\s\S]*?<\/script>/gi), /<style\b[\s\S]*?<\/style>/gi);
}

export function blankComments(text) {
  return blankMatch(text, /<!--[\s\S]*?-->/g);
}

// A brace scanner rather than a regex: {a ? {b} : c} and a {"}"} literal both
// have to survive without eating the text around them.
export function stripExpressions(text) {
  const out = text.split('');
  let depth = 0;
  let quote = null;
  let i = 0;
  while (i < text.length) {
    const ch = text[i];
    if (depth === 0) {
      if (ch === '{') {
        depth = 1;
        out[i] = ' ';
      }
      i += 1;
      continue;
    }
    out[i] = ' ';
    if (quote !== null) {
      if (ch === '\\') {
        if (i + 1 < text.length) out[i + 1] = ' ';
        i += 2;
        continue;
      }
      if (ch === quote) quote = null;
      i += 1;
      continue;
    }
    if (ch === '"' || ch === "'" || ch === '`') quote = ch;
    else if (ch === '{') depth += 1;
    else if (ch === '}') depth -= 1;
    i += 1;
  }
  return out.join('');
}

function wordCount(text) {
  return text.trim().split(/\s+/).filter((word) => /[A-Za-z]{2}/.test(word)).length;
}

export function readableChunks(markup) {
  const chunks = [];
  const re = /(?:^|>)([^<]+)/g;
  let match;
  while ((match = re.exec(markup)) !== null) {
    const text = stripExpressions(match[1]).trim();
    if (wordCount(text) >= 3) {
      chunks.push({ offset: match.index + match[0].length - match[1].length, text });
    }
  }
  return chunks;
}

export function attributeValues(markup) {
  const found = [];
  const re = /\b(aria-label|title|placeholder|alt)\s*=\s*"([^"]*)"/g;
  let match;
  while ((match = re.exec(markup)) !== null) {
    if (wordCount(match[2]) >= 3) {
      found.push({ offset: match.index, text: `${match[1]}: ${match[2].trim()}` });
    }
  }
  return found;
}

export function scanText(path, text) {
  const findings = [];
  const starts = lineStarts(text);
  const copySurface = path.endsWith('.svelte') || /lib[\\/](?:copy|glossary)\.ts$/.test(path);
  const ownsSlogan = /lib[\\/]copy\.ts$/.test(path);
  const at = (offset) => lineOf(starts, offset);
  const add = (offset, rule, detail) => findings.push({ path, line: at(offset), rule, detail });

  let offset = 0;
  for (const line of text.split('\n')) {
    const trimmed = line.trim();
    const comment = trimmed.startsWith('//') || trimmed.startsWith('*') || trimmed.startsWith('<!--');
    if (!comment) {
      for (const [re, why] of RETIRED) if (re.test(line)) add(offset, 'retired-claim', why);
      for (const [re, why] of UNSUPPORTED) if (re.test(line)) add(offset, 'unsupported', why);
      if (IN_BUILD_ONLY.test(line) && copySurface && !STATUS_WORD.test(line)) {
        add(offset, 'missing-status', 'IN BUILD capability presented without its status word');
      }
      if (NUMERAL.test(line)) add(offset, 'numeral-in-prose', 'read the count from plane_count()');
      if (/quantum-proof|post-quantum/i.test(line) && /conservation|zero-knowledge|\bZK\b/i.test(line)) {
        add(offset, 'pq-on-zk', 'the conservation proof records post_quantum false');
      }
      if (/conservation/i.test(line) && /\bfees?\b/i.test(line)) {
        add(offset, 'zk-covers-fees', 'the three-flow model is IN BUILD; the shipped proof is a two-input total');
      }
      if (!ownsSlogan && line.includes(SLOGAN)) {
        add(offset, 'gated-slogan', 'the final slogan renders only with a block height');
      }
      if (!ownsSlogan && /copy\.slogan/.test(line)) {
        add(offset, 'gated-slogan', 'gate copy.slogan behind a live anchor check');
      }
    }
    offset += line.length + 1;
  }

  if (path.endsWith('.svelte')) {
    const markup = blankComments(blankFences(text));
    for (const chunk of readableChunks(markup)) {
      findings.push({ path, line: at(chunk.offset), rule: 'inline-english', detail: chunk.text.slice(0, 100) });
    }
    for (const attr of attributeValues(markup)) {
      findings.push({ path, line: at(attr.offset), rule: 'inline-english', detail: attr.text.slice(0, 100) });
    }
  }

  return findings.sort((a, b) => a.line - b.line || a.rule.localeCompare(b.rule));
}

async function* walk(dir, seen) {
  const real = resolve(dir);
  if (seen.has(real)) return;
  seen.add(real);
  for (const entry of await readdir(real, { withFileTypes: true })) {
    if (skipped(entry.name)) continue;
    const path = join(dir, entry.name);
    if (entry.isDirectory()) yield* walk(path, seen);
    else if (!entry.isSymbolicLink() && SCANNED_EXT.has(extname(entry.name))) yield path;
  }
}

function changedPaths() {
  const out = execFileSync('git', ['diff', '--name-only', '--diff-filter=ACMR', '-z', 'HEAD'], {
    encoding: 'utf8',
    maxBuffer: 32 * 1024 * 1024,
  });
  return out.split('\0').filter((path) => path !== '' && SCANNED_EXT.has(extname(path)) && !path.includes('.bak'));
}

function toPosix(path) {
  return path.split(sep).join('/');
}

function key(finding) {
  return `${toPosix(finding.path)}:${finding.line}:${finding.rule}`;
}

function sarif(findings) {
  const rules = Object.keys(RULE_META).map((id) => ({
    id,
    shortDescription: { text: RULE_HELP[id] },
    defaultConfiguration: { level: RULE_META[id] },
  }));
  return {
    $schema: 'https://json.schemastore.org/sarif-2.1.0.json',
    version: '2.1.0',
    runs: [
      {
        tool: { driver: { name: 'harmos-plain-language', informationUri: 'https://harmos.ai', rules } },
        results: findings.map((finding) => ({
          ruleId: finding.rule,
          level: RULE_META[finding.rule],
          message: { text: finding.detail },
          locations: [
            {
              physicalLocation: {
                artifactLocation: { uri: toPosix(relative(process.cwd(), finding.path)) },
                region: { startLine: finding.line },
              },
            },
          ],
        })),
      },
    ],
  };
}

function selfTest() {
  const samples = [
    ['The keys live in a hardware-attested vault.', 'retired-claim'],
    ['Signatures are HSM-backed.', 'retired-claim'],
    ['GENESIS runs a WASM sandbox.', 'retired-claim'],
    ['Each agent is sandboxed.', 'retired-claim'],
    ['A dual signature covers the receipt.', 'retired-claim'],
    ['The anchored root lasts forever.', 'unsupported'],
    ['Proof is deferred to a later stage.', 'unsupported'],
    ['Sixteen sovereign modules.', 'numeral-in-prose'],
    ['The quantum-proof conservation proof settles fees.', 'pq-on-zk'],
    ['AI spends. Bitcoin remembers. HARMOS proves it.', 'gated-slogan'],
    ['Wire funds only after the copy.slogan check.', 'gated-slogan'],
  ];
  const clean = [
    'Every action returns a receipt.',
    'Hardware-backed key custody is IN BUILD.',
    'The root is designed to be anchored into Bitcoin, and nothing is anchored yet.',
    'Leaf 1 is receipt number fifteen.',
  ];
  const problems = [];
  const check = (path, text, rule, want) => {
    const rules = scanText(path, text).map((finding) => finding.rule);
    if (want !== rules.includes(rule)) problems.push(`${path}: expected ${rule}=${want} for ${JSON.stringify(text)}`);
  };
  for (const [sample, rule] of samples) {
    check('src/lib/sample.ts', sample, rule, true);
    check('src/lib/sample.ts', `Every action returns a receipt. ${sample}`, rule, true);
  }
  for (const sample of clean) {
    for (const rule of Object.keys(RULE_META)) {
      if (rule === 'inline-english') continue;
      check('src/lib/sample.ts', sample, rule, false);
      check('src/lib/copy.ts', sample, rule, false);
    }
  }
  // A rule that only fires on a bare line is worthless; markup must be seen too.
  check('src/Comp.svelte', '<p>The agent runs in a WASM sandbox.</p>', 'retired-claim', true);
  check('src/Comp.svelte', '<p>{count} receipts</p>', 'inline-english', false);
  check('src/Comp.svelte', '<p>Every action returns a receipt</p>', 'inline-english', true);
  check('src/Comp.svelte', '<script>const s = "HARMOS proves it";</script>', 'gated-slogan', false);
  {
    const source = 'a {b {c} d} e';
    const stripped = stripExpressions(source);
    if (stripped.length !== source.length || !stripped.startsWith('a') || !stripped.endsWith('e')) {
      problems.push('stripExpressions must keep the length and the text either side of a brace');
    }
  }
  if (lineOf([0, 10, 20], 15) !== 2) problems.push('lineOf misplaced an offset');

  if (problems.length > 0) {
    for (const problem of problems) console.error(`self-test: ${problem}`);
    console.error(`self-test FAILED with ${problems.length} problem(s)`);
    return EXIT_BROKEN;
  }
  console.log('self-test: all assertions passed');
  return EXIT_CLEAN;
}

async function main(argv) {
  if (argv.includes('--help')) {
    console.log('usage: plain-language-scan.mjs <dir> [--strict] [--json] [--sarif] [--changed]');
    console.log('       [--allow <file>] [--baseline <file>] [--write-baseline <file>]');
    console.log('       [--max-warnings <n>] [--concurrency <n>] [--self-test] [--list-rules]');
    return EXIT_CLEAN;
  }
  if (argv.includes('--list-rules')) {
    for (const [id, level] of Object.entries(RULE_META)) console.log(`${level.padEnd(8)} ${id}  ${RULE_HELP[id]}`);
    return EXIT_CLEAN;
  }
  if (argv.includes('--self-test')) return selfTest();

  const flagValue = (name) => {
    const index = argv.indexOf(name);
    return index === -1 ? null : (argv[index + 1] ?? null);
  };
  const target = argv.find((arg, index) => !arg.startsWith('--') && !(argv[index - 1] ?? '').startsWith('--')) ?? 'src';
  const strict = argv.includes('--strict');
  const asJson = argv.includes('--json');
  const asSarif = argv.includes('--sarif');
  const changedOnly = argv.includes('--changed');
  const allowPath = flagValue('--allow');
  const baselinePath = flagValue('--baseline');
  const writeBaseline = flagValue('--write-baseline');
  const maxWarnings = Number(flagValue('--max-warnings') ?? Number.POSITIVE_INFINITY);
  const concurrency = Math.max(1, Number(flagValue('--concurrency') ?? 8));

  if (Number.isNaN(maxWarnings)) {
    console.error('--max-warnings must be a number');
    return EXIT_BROKEN;
  }

  let paths = [];
  try {
    if (changedOnly) {
      paths = changedPaths();
    } else {
      for await (const path of walk(target, new Set())) paths.push(path);
    }
  } catch (error) {
    console.error(`scan could not enumerate files: ${error.message}`);
    return EXIT_BROKEN;
  }

  if (paths.length === 0) {
    console.error(`scan found no source files${changedOnly ? ' changed since HEAD' : ` under ${target}`} — refusing to report clean`);
    return EXIT_BROKEN;
  }

  const findings = [];
  const unreadable = [];
  let cursor = 0;
  const worker = async () => {
    while (cursor < paths.length) {
      const path = paths[cursor];
      cursor += 1;
      try {
        findings.push(...scanText(path, await readFile(path, 'utf8')));
      } catch (error) {
        unreadable.push(`${path}: ${error.message}`);
      }
    }
  };
  await Promise.all(Array.from({ length: Math.min(concurrency, paths.length) }, worker));

  if (unreadable.length > 0) {
    for (const failure of unreadable) console.error(`read failed: ${failure}`);
    return EXIT_BROKEN;
  }

  const allowed = new Set();
  if (allowPath !== null) {
    for (const line of (await readFile(allowPath, 'utf8')).split('\n')) {
      const entry = line.split('#')[0].trim();
      if (entry !== '') allowed.add(entry);
    }
  }
  const baseline = new Set();
  if (baselinePath !== null) {
    const parsed = JSON.parse(await readFile(baselinePath, 'utf8'));
    for (const entry of parsed.findings ?? []) baseline.add(entry);
  }

  const kept = [];
  let suppressed = 0;
  for (const finding of findings) {
    const id = key(finding);
    const pathAndLine = `${toPosix(finding.path)}:${finding.line}`;
    if (allowed.has(id) || allowed.has(pathAndLine) || baseline.has(id)) suppressed += 1;
    else kept.push(finding);
  }
  kept.sort((a, b) => a.path.localeCompare(b.path) || a.line - b.line || a.rule.localeCompare(b.rule));

  const errors = kept.filter((finding) => RULE_META[finding.rule] === 'error').length;
  const warnings = kept.length - errors;

  if (writeBaseline !== null) {
    await writeFile(writeBaseline, `${JSON.stringify({ version: 1, findings: kept.map(key) }, null, 2)}\n`, 'utf8');
    console.log(`baseline written: ${kept.length} finding(s) to ${writeBaseline}`);
  }

  if (asSarif) {
    console.log(JSON.stringify(sarif(kept), null, 2));
  } else if (asJson) {
    console.log(JSON.stringify({ target, files: paths.length, errors, warnings, suppressed, findings: kept }, null, 2));
  } else {
    for (const finding of kept) {
      console.log(`${toPosix(relative(process.cwd(), finding.path))}:${finding.line}  ${finding.rule}  ${finding.detail}`);
    }
    console.log(
      `\nscanned ${paths.length} file(s): ${errors} error(s), ${warnings} warning(s)` +
        `${suppressed > 0 ? `, ${suppressed} suppressed` : ''}`,
    );
  }

  if (errors > 0) return EXIT_FINDINGS;
  if ((strict && warnings > 0) || warnings > maxWarnings) return EXIT_FINDINGS;
  return EXIT_CLEAN;
}

const invokedDirectly =
  process.argv[1] !== undefined && import.meta.url === pathToFileURL(resolve(process.argv[1])).href;
if (invokedDirectly) process.exitCode = await main(process.argv.slice(2));