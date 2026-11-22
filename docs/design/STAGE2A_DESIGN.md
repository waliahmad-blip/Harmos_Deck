# Stage 2A design — checkpoints, validator chain, ask binding, crypto facade

Status: DESIGN. Built in one wave, tests first.

## #7 Checkpoints and freshness
- epoch.py already has checkpoint_leaf and CHECKPOINT_DOMAIN.
- Add: SLH-DSA-SHA2-256s co-sign (liboqs) alongside ML-DSA-87, AND-policy.
- Add: freshness field on the checkpoint record. Until a checkpoint exists,
  freshness is "unestablished". A checkpoint makes it "established at <day>".
- The checkpoint keypair is separate custody (offline/HSM), per doctrine.

## #21 Validator chain and key class
- validator_chain.py already has verify_chain and load_into_engine.
- Add: wire verify_chain into gateway startup, fail closed when missing.
- Add: key-class check where the receipt signer is built (declared_key_class).

## #22 Ask binding
- The ask receipt has a binding path but no plane/label/epoch fields.
- Add: plane="ask", evidence_label, and epoch to the ask receipt binding.
- Legacy receipts stay NONE; new receipts carry the fields.

## #25 Crypto facade
- No facade exists. Create SealEngine and VerifyEngine.
- SealEngine wraps CryptographicEngine.sign_pqc_message and PQCSigner.
- VerifyEngine wraps verify_pqc_signature and PQCSigner.verify_message.
- Both fail closed: missing digest_algorithm or key class is refused.
