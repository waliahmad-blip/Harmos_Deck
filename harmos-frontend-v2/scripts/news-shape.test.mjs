import test from "node:test";
import assert from "node:assert/strict";
import { newsDate, ago, feedTier, stanceTone, publisher, itemId, headline } from "../src/lib/newsFormat.ts";

const NOW = Date.parse("2026-11-29T12:00:00Z");

test("epoch seconds, including fractional, become real dates", () => {
  const d = newsDate(1795955568.6);
  assert.ok(d instanceof Date && Number.isFinite(d.getTime()));
  assert.equal(d.getTime(), Math.round(1795955568.6 * 1000));
});

test("an ISO string still parses, and junk yields null rather than Invalid Date", () => {
  assert.ok(newsDate("2026-11-29T00:00:00Z"));
  assert.equal(newsDate("not a date"), null);
  assert.equal(newsDate(undefined), null);
  assert.equal(newsDate(""), null);
});

test("relative age never goes negative for a future timestamp", () => {
  const future = (NOW + 60000) / 1000;
  assert.equal(ago(future, NOW), "0s ago");
});

test("age scales through seconds, minutes, hours, days", () => {
  const at = (s) => ago((NOW - s * 1000) / 1000, NOW);
  assert.equal(at(30), "30s ago");
  assert.equal(at(120), "2m ago");
  assert.equal(at(7200), "2h ago");
  assert.equal(at(172800), "2d ago");
  assert.equal(ago(undefined, NOW), "");
});

test("only a live feed is called LIVE; anything unknown stays a warning", () => {
  assert.deepEqual(feedTier("live"), { label: "LIVE", tier: "good" });
  assert.deepEqual(feedTier("seed"), { label: "SEED", tier: "warn" });
  assert.deepEqual(feedTier("cached"), { label: "CACHED", tier: "info" });
  assert.equal(feedTier("weird").tier, "warn");
  assert.equal(feedTier("").label, "UNKNOWN");
});

test("stance maps to a tone without inventing sentiment", () => {
  assert.equal(stanceTone("bullish"), "pos");
  assert.equal(stanceTone("bearish"), "neg");
  assert.equal(stanceTone("neutral"), "neutral");
  assert.equal(stanceTone(undefined), "neutral");
  assert.equal(stanceTone("something-new"), "neutral");
});

test("publisher falls back across the served and legacy field names", () => {
  assert.equal(publisher({ publisher: "Reuters" }), "Reuters");
  assert.equal(publisher({ source: "AP" }), "AP");
  assert.equal(publisher({ source_name: "BBC" }), "BBC");
  assert.equal(publisher({}), "");
});

test("id and headline tolerate both spellings and never render undefined", () => {
  assert.equal(itemId({ item_id: "nws_1" }), "nws_1");
  assert.equal(itemId({ id: "x" }), "x");
  assert.equal(headline({}), "(untitled)");
});
