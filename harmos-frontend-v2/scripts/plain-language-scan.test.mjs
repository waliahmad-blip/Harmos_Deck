import test from 'node:test';
import assert from 'node:assert/strict';
import { blankFences, lineStarts, lineOf, readableChunks, scanText, stripExpressions } from './plain-language-scan.mjs';

const rules = (path, text) => scanText(path, text).map((finding) => finding.rule);

test('retired claims are caught on a code line and inside markup', () => {
  assert.deepEqual(rules('src/a.ts', 'const x = "hardware-attested vault";'), ['retired-claim']);
  assert.ok(rules('src/A.svelte', '<p>The agent runs in a WASM sandbox.</p>').includes('retired-claim'));
});

test('status vocabulary is enforced', () => {
  assert.ok(rules('src/lib/copy.ts', 'Hardware-backed key custody is IN BUILD.').length === 0);
  assert.ok(rules('src/lib/copy.ts', 'Hardware-backed key custody is coming.').includes('missing-status'));
  assert.ok(rules('src/lib/copy.ts', 'Proof is deferred.').includes('unsupported'));
});

test('a numeral may not stand for a registry count', () => {
  assert.ok(rules('src/lib/copy.ts', 'Sixteen sovereign modules.').includes('numeral-in-prose'));
  assert.deepEqual(rules('src/lib/copy.ts', 'Leaf 1 is receipt number fifteen.'), []);
});

test('the slogan is gated outside its own file', () => {
  const line = 'AI spends. Bitcoin remembers. HARMOS proves it.';
  assert.ok(rules('src/routes/Landing.svelte', line).includes('gated-slogan'));
  const owned = scanText('src/lib/copy.ts', line).filter((f) => f.rule === 'gated-slogan');
  assert.equal(owned.length, 0);
});

test('expressions are blanked without shifting offsets', () => {
  const source = 'a {b {c} d} e';
  const stripped = stripExpressions(source);
  assert.equal(stripped.length, source.length);
  assert.match(stripped, /^a\s+e$/);
  assert.ok(stripped.endsWith('e'));
});

test('script and style blocks never produce copy findings', () => {
  const source = '<script>const t = "The quick brown fox jumps";</script><style>.a{color:red}</style><p>Hi</p>';
  const blanked = blankFences(source);
  assert.equal(blanked.length, source.length);
  assert.deepEqual(readableChunks(blanked), []);
});

test('text nodes with three or more words are reported', () => {
  const chunks = readableChunks('<p>Every action returns a receipt</p>');
  assert.equal(chunks.length, 1);
  assert.match(chunks[0].text, /Every action/);
});

test('line mapping is binary-searched and stable', () => {
  const starts = lineStarts('one\ntwo\nthree');
  assert.equal(lineOf(starts, 0), 1);
  assert.equal(lineOf(starts, 4), 2);
  assert.equal(lineOf(starts, 8), 3);
});

test('a clean sentence yields no error-level finding', () => {
  const kept = scanText('src/lib/copy.ts', 'Every action returns a receipt.').filter((f) => f.rule !== 'inline-english');
  assert.deepEqual(kept, []);
});