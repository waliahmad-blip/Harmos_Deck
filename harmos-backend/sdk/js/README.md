# Harmos SDK — JavaScript / TypeScript

Two operations. No trust in Harmos required for verification.

## Install

    npm install @harmos/sdk

## Register a marketplace

    import { HarmosClient } from "@harmos/sdk";

    const client = new HarmosClient({ apiKey: "harmos_live_..." });

    const result = await client.registerMarketplace({
      slug: "my-market",
      name: "My Market",
      realmType: "B2B",
    });

    console.log(result.realm_id);
    console.log(result.signer.public_key_hex);
    console.log(result.seed_hex);   // shown ONCE — store it

The server stores only `public_key_hex`. The private key derived from
`seed_hex` never leaves your machine.

## Verify a signature

    import { HarmosClient } from "@harmos/sdk";

    const client = new HarmosClient();   // no apiKey needed

    const result = await client.verify({
      keyId: "key_abc123",
      payload: '{"order":42}',
      signatureHex: "9a4f...",
    });

    if (result.verified) {
      console.log("valid");
    } else {
      console.log("invalid:", result.reason_code);
    }

`verified: false` is a result, not an error. The HTTP status is 200 either
way, and `reason_code` names why.

## Errors

| Class | Status | Meaning |
|---|---|---|
| `HarmosAuthError` | 401/403 | credential missing, invalid, or lacks scope |
| `HarmosConflictError` | 409 | resource already exists |
| `HarmosValidationError` | 422 | request body failed validation |
| `HarmosUnavailableError` | 503 | signer unavailable; see `retryAfterS` |
| `HarmosError` | other | base class, carries status and body |

## Runtime

Node 20+ or any browser with `fetch`. Pass `options.fetch` if your runtime
needs a polyfill.
