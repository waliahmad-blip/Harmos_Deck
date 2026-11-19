import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { toSpeechText } from "../src/lib/speechText.js";

test("headings and emphasis become plain prose", () => {
  const out = toSpeechText("# Title\n**bold** and _italic_");
  assert.match(out, /Title bold and italic/);
  assert.doesNotMatch(out, /[#*_]/);
});

test("links and images keep labels, not URLs or syntax", () => {
  const out = toSpeechText("[Harmos](https://harmos.ai) ![seal](seal.png)");
  assert.match(out, /Harmos/);
  assert.match(out, /image: seal/);
  assert.doesNotMatch(out, /https:|\]\(|!\[/);
});

test("tables become comma-separated prose without pipes or separator rows", () => {
  const out = toSpeechText("| A | B |\n|---|---|\n| 1 | 2 |");
  assert.match(out, /A, B/);
  assert.match(out, /1, 2/);
  assert.doesNotMatch(out, /\||---/);
});

test("fenced code is omitted from voice, not read as syntax", () => {
  const out = toSpeechText("Before\n```js\nconst x = 1;\n```\nAfter");
  assert.match(out, /code block omitted from voice/);
  assert.doesNotMatch(out, /```|const x/);
});

test("bullets, blockquotes, and symbols are naturalized", () => {
  const out = toSpeechText("> quote\n- one\n- two\nA & B @ C 50%");
  assert.match(out, /quote one two/);
  assert.match(out, /A and B at C 50 percent/);
  assert.doesNotMatch(out, />|&|@|%/);
});

test("HarmosAgent sends normalized speech text to presenter TTS", () => {
  const t = fs.readFileSync("src/components/HarmosAgent.svelte", "utf8");
  assert.match(t, /toSpeechText/);
  assert.match(t, /JSON\.stringify\(\{ text: toSpeechText\(text\) \}\)/);
});
