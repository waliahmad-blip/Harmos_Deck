import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
const root = fileURLToPath(new URL("../src", import.meta.url));
function walk(d){return readdirSync(d,{withFileTypes:true}).flatMap(e=>e.isDirectory()?walk(join(d,e.name)):(e.name.endsWith(".svelte")?[join(d,e.name)]:[]));}
function tagEnd(s,i){let q=null,depth=0;
  for(let j=i;j<s.length;j++){const c=s[j];
    if(q){if(c==="\\"){j++;continue;}if(c===q)q=null;continue;}
    if(c==='"'||c==="'"||c==="`"){q=c;continue;}
    if(c==="{"){depth++;continue;}
    if(c==="}"){depth=Math.max(0,depth-1);continue;}
    if(c===">"&&depth===0)return j;}
  return -1;}
test("RATCHET: every go() navigation control is exempt from the observer lock", () => {
  const bad = [];
  for (const f of walk(root)) {
    const s = readFileSync(f, "utf8");
    let i = 0;
    while (true) {
      const m = s.slice(i).search(/<(button|a|div|span|li)\b/);
      if (m < 0) break;
      const st = i + m, en = tagEnd(s, st);
      if (en < 0) break;
      const tag = s.slice(st, en + 1);
      if (/\bgo\s*\(/.test(tag) && /onclick|on:click/.test(tag) && !/data-nav/.test(tag))
        bad.push(f.slice(root.length + 1));
      i = en + 1;
    }
  }
  assert.deepEqual(bad, [], "these navigation controls are swallowed by the observer gate");
});
test("RETURN TO DECK is reachable", () => {
  const d = readFileSync(join(root, "components", "DeckDock.svelte"), "utf8");
  assert.match(d, /go\("\/cockpit"\)/);
  assert.match(d, /data-nav/);
});
