import { pal } from "./palette.svelte";
// ═════════════════════════════════════════════════════════════════════
// revenue.ts — THE 70 / 20 / 10 PROTOCOL REVENUE SPLIT · ONE AUTHORITY
// ─────────────────────────────────────────────────────────────────────
// Single source of truth for the protocol revenue split, consumed by
//   MachinaModule §23 (hero orbital ring)
//   EconomyFlow      (compact rail echo)
//
// Wording lifted from the operator's original blueprint, §XV
// (IMMUTABLE 70/20/10 REVENUE SPLIT — "encoded in genesis, unchangeable
// forever"). Percentages are protocol law and do not move.
// USPTO Patent #63/915,788 · Three sovereigns. One quorum.
// ═════════════════════════════════════════════════════════════════════

export interface SplitShare {
  pct: number;          // protocol-fixed percentage
  key: string;          // stable id (α/β/γ)
  label: string;        // who receives this share (blueprint §XV)
  desc: string;         // one-line what/why     (blueprint §XV)
  color: string;        // deck accent
}

export const REVENUE_SPLIT: SplitShare[] = [
  {
    pct: 70,
    key: "α",
    label: "VALIDATOR POOL",
    desc: "Every validator that reached consensus — distributed by accuracy tier, stake tier, geography bonus, and block-proposer bonus. Encoded in genesis: even the founder cannot override it.",
    get color() { return pal("00e5ff"); },  // getter: follows the theme on every read
  },
  {
    pct: 20,
    key: "β",
    label: "CARDINAL OWNER FUND",
    desc: "Creator and curator of the AI architecture, system prompts, training methodology, and industry calibration. Adjustable 15–25% only via governance vote — 67% validator quorum + founder approval.",
    get color() { return pal("a855f7"); },
  },
  {
    pct: 10,
    key: "γ",
    label: "HARMOS TREASURY",
    desc: "Platform operations, sovereign infrastructure, legal compliance, and R&D. Adjustable 5–15% via governance vote — 67% validator quorum. Six-month operating runway held in USDC.",
    get color() { return pal("f59e0b"); },
  },
];

/** Illustrative 24h gross in HCR — same honesty rule as the economy
 *  panel: this is a SPEC figure until the ledger serves a live one. */
export const SPLIT_GROSS_HCR = 1480;

export function shareAmount(pct: number, gross = SPLIT_GROSS_HCR): string {
  return Math.round((pct / 100) * gross).toLocaleString("en-US");
}
