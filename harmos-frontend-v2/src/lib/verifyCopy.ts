import type { ChainCopy } from './verifyProof';

/**
 * Everything the backend reports for one receipt, in the shape the panel
 * consumes. The browser cannot verify the signature, so signatureOk is
 * the server's verdict; the Merkle path is re-computed locally from
 * receiptDigestHex and pathHex, and compared against root.
 */
export interface ProofPayload {
  digest_algorithm?: string | null;
  signatureHex?: string | null;
  publicKeyHex?: string | null;
  hasReceipt: boolean;
  signatureOk: boolean | null;
  fingerprint: string | null;
  receiptDigestHex: string | null;
  pathHex: readonly string[] | null;
  root: string | null;
  blockHeight: number | null;
}

export interface PanelCopy extends ChainCopy {
  heading: string;
  intro: string;
  empty: string;
  inputLabel: string;
  checkButton: string;
  checking: string;
  backendUnreachable: string;
  pendingNotice: string;
  confirmedNotice: string;
  invalidNotice: string;
}

export const verifyPanelCopy: PanelCopy = {
  heading: 'Receipt check',
  intro:
    'This check follows your receipt from Harmos to Bitcoin, one step at a time. Every step names who checked it — Harmos servers, or your own browser.',
  empty: 'Enter the receipt number printed on your receipt, then choose Check.',
  inputLabel: 'Receipt number',
  checkButton: 'Check',
  checking: 'Checking this receipt…',
  backendUnreachable:
    'Could not check: the Harmos service did not answer. Nothing has been decided about this receipt — please try again in a moment.',
  pendingNotice:
    'Not yet in a Bitcoin block. This is normal — it usually lands within a few hours, and nothing needs to be done.',
  confirmedNotice:
    'Locked into Bitcoin’s public record — permanent, independent of us. Bitcoin block {blockHeight}.',
  invalidNotice:
    'This receipt did not pass the “{step}” check. Please treat it as unverified.',
  stoppedDetail: 'This check stopped because an earlier step did not pass.',
  steps: {
    receipt: {
      label: 'Receipt',
      doneDetail: 'The receipt was found and opened.',
      notYetDetail: 'Waiting for the receipt.',
      failedDetail: 'No receipt was found for this number.',
    },
    signature: {
      label: 'Signature',
      doneDetail:
        'Valid quantum-proof digital signature — a seal even a future computer cannot forge.',
      notYetDetail: 'Harmos servers are still checking the signature.',
      failedDetail:
        'The signature does not verify. This receipt may have been altered.',
    },
    fingerprint: {
      label: 'Signing key',
      doneDetail:
        'Sealed with signing key {fingerprint} — a short code that names the key.',
      notYetDetail: 'Waiting for the signing key’s code.',
      failedDetail: 'The signing key’s code is missing from this receipt.',
    },
    path: {
      label: 'Hash chain',
      doneDetail:
        'Every hash — a short code computed from the data — links up. Your receipt genuinely belongs to this day’s bundle.',
      notYetDetail: 'Your browser will re-compute this next.',
      failedDetail: 'The hash chain does not line up with this day’s bundle.',
    },
    root: {
      label: 'Master fingerprint',
      doneDetail:
        'Tamper-proof master fingerprint: {root}… — one code standing for the whole day’s receipts.',
      notYetDetail:
        'Appears once your browser has re-computed the hash chain.',
      failedDetail: 'The master fingerprint does not match this day’s bundle.',
    },
    block: {
      label: 'Bitcoin anchor',
      doneDetail:
        'Locked into Bitcoin’s public record — permanent, independent of us. Bitcoin block {blockHeight}.',
      notYetDetail:
        'Not yet in a Bitcoin block. This is normal — it usually lands within a few hours.',
      failedDetail: 'The Bitcoin record for this receipt could not be read.',
    },
  },
  stateLabel: {
    done: 'Done',
    'not-yet': 'Not checked yet',
    failed: 'Did not pass',
  },
  provenanceLabel: {
    server: 'checked by Harmos servers',
    local: 're-computed in your browser',
  },
  anchorReasons: {
    noReceipt: 'No receipt was found for this number, so there is nothing to check yet.',
    signatureUnknown: 'Harmos servers have not finished checking the signature.',
    pathNotComputed:
      'The hash chain could not be re-computed in this browser, so the check could not run.',
    rootMissing:
      'The day’s master fingerprint is missing, so the check could not run.',
  },
};