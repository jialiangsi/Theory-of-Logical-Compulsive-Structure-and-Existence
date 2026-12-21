# Asymmetric P(S) Trust Receipts

NGM now includes an Ed25519 implementation of the existing PSTrustVerifier protocol:

- `Ed25519PSTrustSigner` issues signed P(S) trust receipts.
- `Ed25519PSTrustVerifier` verifies receipts against a pinned public key.
- The signer accepts any signing object exposing `sign(bytes) -> bytes`, allowing a KMS/HSM adapter to keep private key material outside the application process.
- The verifier checks the exact target, identity contract, scope, semantic version and evidence snapshot binding, issuer/checker identity, validity window and Ed25519 signature.

The HMAC implementation remains a reference/test adapter and is not the production trust mode.

## Deployment requirements

- Use an independently controlled issuer/checker key; do not let the semantic model or application request mint trust receipts.
- Store the private key in KMS/HSM or a separately isolated signing service; the application should receive only a narrow signing capability.
- Pin verifier IDs to public keys through an authenticated key registry; support key rotation, revocation, expiry and audit.
- Keep the checker service operationally independent from the application being checked. Asymmetric signatures do not themselves prove checker independence or checker correctness.
- Bind the receipt to the exact P(S) certificate digest, target identity contract, scope, semantic version and evidence snapshot digest. Any mismatch fails closed.

This adds an asymmetric trust primitive, not a complete PKI, KMS integration, independent checker deployment or formal proof of P(S) soundness.
