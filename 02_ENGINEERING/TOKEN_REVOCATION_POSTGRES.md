# PostgreSQL Token Revocation Registry

`PostgresTokenRevocationChecker` implements the OIDC TokenRevocationChecker port using migration 031.

The registry is keyed by `(issuer_ref, token_id)`, not by tenant. JWT issuer + JTI is the revocation identity, and JWT signature/issuer/audience verification occurs before the token's tenant claim is trusted. The runtime role can SELECT only. Revocation insertion is an administrative control-plane action; UPDATE and DELETE are blocked by an immutability trigger.

The checker is fail-closed: database errors raise `TOKEN_REVOCATION_CHECK_UNAVAILABLE`, which the principal verifier maps to authentication denial. A future-dated revocation becomes effective at `revoked_at`; the checker returns true only when `revoked_at <= now`.

Production still needs a privileged revocation provisioning workflow, dual control, emergency revocation SLA, external audit/WORM anchoring, and monitoring of checker availability and stale-cache behavior. The checker itself does not cache revocation decisions.
