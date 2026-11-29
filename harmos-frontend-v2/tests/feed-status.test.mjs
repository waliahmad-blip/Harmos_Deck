import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { describeFeedMode, describeSignatureStatus, describeFeedHealth } from '../src/lib/feedStatus.ts';

test('live feed: ok tone, honest label, non-empty announcement', () => {
  const d = describeFeedMode('live');
  assert.equal(d.code, 'live');
  assert.equal(d.tone, 'ok');
  assert.equal(d.label, 'Live feed');
  assert.match(d.announce, /Feed mode: live/);
});

test('seed feed: warn tone, never presented as live', () => {
  const d = describeFeedMode('seed');
  assert.equal(d.code, 'seed');
  assert.equal(d.tone, 'warn');
  assert.match(d.detail, /seed/i);
  assert.match(d.announce, /seed/i);
  assert.doesNotMatch(d.label, /live/i);
});

test('seed with server reason surfaces it verbatim (cleaned)', () => {
  const d = describeFeedMode('seed', 'upstream fetch failed: timeout');
  assert.match(d.announce, /upstream fetch failed: timeout/);
  assert.match(d.detail, /Reported reason:/);
});

test('RATCHET: only the exact string "live" earns ok tone', () => {
  for (const m of [undefined, null, '', 'LIVE', 'Live', 'seed', 'live ', ' live', 'live\n', 0, 1, true, {}, [], 'sim', 'mock', 'pending']) {
    const d = describeFeedMode(m);
    assert.notEqual(d.tone, 'ok', `tone ok leaked for ${JSON.stringify(m)}`);
    assert.notEqual(d.code, 'live');
  }
});

test('unknown modes are neutral and say unreported', () => {
  for (const m of [undefined, null, '', 'LIVE', 42, {}]) {
    const d = describeFeedMode(m);
    assert.equal(d.code, 'unknown');
    assert.equal(d.tone, 'neutral');
    assert.match(d.label, /unreported/i);
  }
});

test('reason hardening: non-strings ignored, control chars stripped, length capped', () => {
  assert.doesNotMatch(describeFeedMode('seed', 42).detail, /Reported reason/);
  assert.doesNotMatch(describeFeedMode('seed', '   ').detail, /Reported reason/);
  assert.match(describeFeedMode('seed', 'a\u0000b\u0007c').detail, /a b c/);
  const long = describeFeedMode('seed', 'x'.repeat(5000));
  assert.ok(long.detail.length < 400);
  assert.match(long.detail, /…/);
});

test('signed: ok tone but never claims local verification', () => {
  const d = describeSignatureStatus('signed');
  assert.equal(d.code, 'signed');
  assert.equal(d.tone, 'ok');
  assert.match(d.detail, /not been verified in your browser/);
  assert.doesNotMatch(d.announce, /VERIFIED/);
});

test('unsigned: warn tone, indicative-only language', () => {
  const d = describeSignatureStatus('unsigned');
  assert.equal(d.code, 'unsigned');
  assert.equal(d.tone, 'warn');
  assert.match(d.detail, /indicative only/);
  assert.match(d.announce, /unsigned/);
});

test('RATCHET: nothing but exact "signed" earns ok tone for signatures', () => {
  for (const s of [undefined, null, '', 'SIGNED', 'verified', 'unsigned', 1, true, {}]) {
    const d = describeSignatureStatus(s);
    if (s !== 'signed') assert.notEqual(d.tone, 'ok');
  }
  assert.equal(describeSignatureStatus('verified').code, 'unreported');
});

test('descriptors are frozen and fully announced on every branch', () => {
  const all = [
    describeFeedMode('live'), describeFeedMode('seed'), describeFeedMode(undefined),
    describeSignatureStatus('signed'), describeSignatureStatus('unsigned'), describeSignatureStatus(null),
  ];
  for (const d of all) {
    assert.ok(Object.isFrozen(d));
    assert.ok(typeof d.announce === 'string' && d.announce.length > 0);
    assert.ok(d.detail.length > 0 && d.label.length > 0);
  }
});

test('health: null payload renders honest unknowns', () => {
  const h = describeFeedHealth(null);
  assert.equal(h.badge.code, 'unknown');
  assert.equal(h.count, null);
  assert.equal(h.upstream, null);
  assert.match(h.summary, /unreported/);
  assert.ok(Object.isFrozen(h));
});

test('health: full seed payload keeps mode, count, upstream, reason', () => {
  const h = describeFeedHealth({ feed_mode: 'seed', upstream: 'BBC News', count: 3, reason: 'rss unset' });
  assert.equal(h.badge.code, 'seed');
  assert.equal(h.count, 3);
  assert.equal(h.upstream, 'BBC News');
  assert.match(h.summary, /3 items/);
  assert.match(h.summary, /BBC News/);
  assert.match(h.announce, /rss unset/);
});

test('health: zero count is reported as zero, not hidden (falsy trap)', () => {
  const h = describeFeedHealth({ feed_mode: 'live', count: 0 });
  assert.equal(h.count, 0);
  assert.match(h.summary, /0 items/);
});

test('health: singular item wording', () => {
  const h = describeFeedHealth({ feed_mode: 'live', count: 1 });
  assert.match(h.summary, /1 item(?!s)/);
});

test('health: malformed counts rejected', () => {
  for (const c of [-1, 1.5, '3', NaN, null, undefined]) {
    assert.equal(describeFeedHealth({ feed_mode: 'live', count: c }).count, null);
  }
});

test('health: arrays and primitives are not payloads', () => {
  for (const p of [[], 'x', 7, true]) {
    const h = describeFeedHealth(p);
    assert.equal(h.badge.code, 'unknown');
    assert.equal(h.count, null);
  }
});

test('health: upstream must be a non-empty string', () => {
  for (const u of ['', '   ', 42, { name: 'x' }]) {
    assert.equal(describeFeedHealth({ feed_mode: 'live', upstream: u }).upstream, null);
  }
});

const src = readFileSync(fileURLToPath(new URL('../src/lib/feedStatus.ts', import.meta.url)), 'utf8');
test('RATCHET: module stays dependency-free (plain node --test must load it)', () => {
  assert.ok(!/^\s*import\s/m.test(src), 'import statement crept into feedStatus.ts');
  assert.ok(!/require\(/.test(src));
  assert.ok(!/export\s+(enum|namespace)/.test(src), 'non-strippable TS syntax');
});
test('RATCHET: no hardcoded hex colours — palette lives in CSS tokens only', () => {
  assert.ok(!/#[0-9a-fA-F]{3,8}\b/.test(src));
});
