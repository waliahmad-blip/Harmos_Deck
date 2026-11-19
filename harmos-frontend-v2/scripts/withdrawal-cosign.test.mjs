import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";

const comp = fs.readFileSync("src/components/WithdrawalCosign.svelte", "utf8");
const cust = fs.readFileSync("src/routes/CustodianModule.svelte", "utf8");
const api = fs.readFileSync("src/lib/api.ts", "utf8");

test("cosign UI loads registry and fetches backend transcript, never local", () => {
  assert.match(comp, /gateway\.custodian\.cosigners/);
  assert.match(comp, /gateway\.custodian\.withdrawalCosignTranscript/);
  assert.match(comp, /transcript_hex/);
  assert.doesNotMatch(comp, /withdrawal_cosign_message|toBytes\(8|buildTranscript/);
});

test("cosign UI validates 9254-hex signature and sends no public key", () => {
  assert.match(comp, /isMldsaSignatureHex/);
  assert.match(comp, /cosigned_by: selected/);
  assert.match(comp, /signature_hex: sig/);
  assert.doesNotMatch(comp, /public_key_hex|publicKeyHex/);
});

test("cosign UI shows no registered cosign key and exact 409 reason", () => {
  assert.match(comp, /no registered cosign key/);
  assert.match(comp, /HarmosApiError/);
  assert.match(comp, /\$\{e\.status\} — \$\{e\.message\}/);
});

test("Custodian removes name-only approve and fake SIM execution", () => {
  assert.doesNotMatch(cust, /cosigned_by: "harmos-ops"/);
  assert.doesNotMatch(cust, /CO-SIGNED → EXECUTED \(SIM\)/);
  assert.match(cust, /WithdrawalCosign/);
  assert.match(cust, /cosign_signature_hex/);
});

test("gateway wrappers exist and escrow cosign path is conclave-scoped", () => {
  assert.match(api, /\/v1\/custodian\/cosigners/);
  assert.match(api, /cosign-transcript\?cosigned_by=/);
  assert.match(api, /\/v1\/conclave\/escrow\/\$\{escrow_id\}\/cosign/);
});
