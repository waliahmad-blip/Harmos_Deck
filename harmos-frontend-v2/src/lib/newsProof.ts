// The news proof endpoint serves a leaf and empty day/checkpoint legs. It does
// not serve an audit path, so inclusion cannot be recomputed — the UI must say
// that instead of implying a verification it never performed.
import { leafHash } from "./trees";
import { missingLegFields, anchorNote, leafCheckNote, type LegFacts, type LeafCheck } from "./proofVerdict";

export const NEWS_LEAF_DOMAIN = "harmos/merkle/leaf/v2-sha512";

export interface NewsProofShape {
  leaf?: { receipt_id?: string; leaf_hash?: string; content_hash?: string };
  day?: Record<string, unknown>;
  checkpoint?: Record<string, unknown>;
  anchor?: { status?: string; bitcoin_height?: number | null };
}

export interface NewsProofVerdict {
  leaf: LeafCheck; leafNote: string;
  day: LegFacts; checkpoint: LegFacts;
  anchor: string;
  inclusionPossible: boolean;
  headline: string; detail: string;
}

function legFacts(step: Record<string, unknown> | undefined): LegFacts {
  const missing = missingLegFields(step);
  const path = Array.isArray(step?.path) ? (step!.path as string[]) : [];
  return {
    present: missing.length === 0, ok: false,
    reason: missing.join(", ") || "nothing",
    size: Number(step?.size ?? 0) || 0, hops: path.length,
  };
}

export async function verifyNewsProof(
  p: NewsProofShape, item?: { content_hash?: string; leaf_hash?: string },
): Promise<NewsProofVerdict> {
  const content = p.leaf?.content_hash ?? item?.content_hash;
  const served = p.leaf?.leaf_hash ?? item?.leaf_hash;
  let leaf: LeafCheck = "uncomputable";
  if (content && served) leaf = (await leafHash(content)) === served ? "match" : "differs";
  const day = legFacts(p.day);
  const checkpoint = legFacts(p.checkpoint);
  const inclusionPossible = day.present && checkpoint.present;
  return {
    leaf, leafNote: leafCheckNote(leaf, NEWS_LEAF_DOMAIN),
    day, checkpoint,
    anchor: anchorNote(p.anchor?.status, p.anchor?.bitcoin_height),
    inclusionPossible,
    headline: inclusionPossible ? "PATH SERVED" : "INCOMPLETE",
    detail: inclusionPossible
      ? "An audit path was served for both legs."
      : `No audit path was served (${[!day.present ? `day: ${day.reason}` : "", !checkpoint.present ? `checkpoint: ${checkpoint.reason}` : ""].filter(Boolean).join("; ")}). Inclusion in the day tree cannot be recomputed in this browser.`,
  };
}
