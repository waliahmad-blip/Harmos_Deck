#!/usr/bin/env node
// HARMOS motion-registry gate. Runs as the last step of `npm run check`, so
// `npm run build` stops on any violation.
//
//   node scripts/motion-registry-check.mjs [path/to/motionRegistry.ts]
//
// It loads src/lib/motionRegistry.ts directly with Node's TypeScript type
// stripping (Node >= 22.18), then calls findRegistryViolations(). That
// function owns the rules: unique ids, unique keyframes, no known collision,
// every entry used somewhere and justified, and at most one emphasis or
// celebration animation per view. This script only reports and sets the exit
// code. It cannot disagree with the registry about what a rule is.
//
// Exit 0 = clean. Exit 1 = violations. Exit 2 = the gate could not run, which
// fails the build too: a gate that cannot load is not a pass.
import { pathToFileURL } from 'node:url';
import { resolve } from 'node:path';

const EXIT_CLEAN = 0;
const EXIT_FINDINGS = 1;
const EXIT_BROKEN = 2;

const target = resolve(process.argv[2] ?? 'src/lib/motionRegistry.ts');

let registry;
try {
  registry = await import(pathToFileURL(target).href);
} catch (err) {
  console.error(`motion-registry-check: cannot load ${target}`);
  console.error(`  ${err?.message ?? err}`);
  console.error('  (needs Node >= 22.18 for TypeScript type stripping)');
  process.exit(EXIT_BROKEN);
}

if (typeof registry.findRegistryViolations !== 'function'
    || !Array.isArray(registry.MOTION_REGISTRY)) {
  console.error(`motion-registry-check: ${target} does not export `
    + 'findRegistryViolations() and MOTION_REGISTRY');
  process.exit(EXIT_BROKEN);
}

const problems = registry.findRegistryViolations();
const total = registry.MOTION_REGISTRY.length;
if (problems.length > 0) {
  console.error(`motion-registry-check: ${problems.length} violation(s) `
    + `in ${total} entries`);
  for (const p of problems) console.error(`  - ${p}`);
  process.exit(EXIT_FINDINGS);
}
console.log(`motion-registry-check: ${total} entries, 0 violations`);
process.exit(EXIT_CLEAN);
