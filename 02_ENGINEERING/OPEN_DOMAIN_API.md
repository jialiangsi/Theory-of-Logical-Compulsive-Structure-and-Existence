# OpenDomain HTTP API Boundary

The optional FastAPI factory `create_fastapi_app(bundle)` exposes a narrow authenticated service endpoint. Install with `pip install .[api]`; use `uvicorn` or an approved ASGI server in deployment.

## Endpoints

- `GET /health/live`: process liveness only.
- `GET /health/ready`: calls the injected readiness probe; the PostgreSQL bundle defaults to `verify_schema()`.
- `POST /v1/open-domain/runs`: authenticated candidate/evidence/formal-admission pipeline. It does not expose external side-effect execution.

OpenAPI/docs endpoints are disabled by default and CORS is not enabled. Configure TLS termination, trusted proxy headers, network policy and external gateway controls at deployment.

## Request

The POST body contains a `claim` object (claim_id, subject_ref, predicate_ref, object_ref, scope_id, semantics_version), top-level scope_id, prompt and optional max_candidates. The caller supplies:
- `Authorization: Bearer <JWT>`
- `Idempotency-Key: <stable-key>`

The body cannot choose the tenant. The API decodes untrusted JWT claims only to construct a principal candidate; the application service then verifies the JWT signature, issuer, audience, temporal claims, revocation and token binding before using its tenant. The application service binds tenant context, checks claim/scope authorization and consumes the tenant quota.

The API uses the idempotency header as request ID; a body-supplied request ID is never authoritative.

## Failure behavior

- 401: missing/malformed/invalid bearer credential.
- 403: authenticated principal lacks capability or claim/scope authorization.
- 413: request body exceeds configured byte limit.
- 422: malformed request or missing idempotency key.
- 429: tenant quota exhausted.
- 503: schema/readiness or service dependency unavailable.
- 500: unexpected internal error with generic client response.

The app-level body limiter is defense in depth. A production gateway must independently enforce request-size limits, header limits, connection limits, request deadlines, TLS, authentication rate limits and DDoS controls. The API does not implement CORS, a full gateway, TLS or a production server process.

## Deployment boundary

The API does not claim that a candidate is a verified fact or that an external action has been executed. OpenDomain returns scoped admission/presentation results. Any future side-effect endpoint must separately require a validated SIR/RuleProtocol snapshot, independent checker receipt, independent capability authorization, backend execution, external readback and postcondition verification. It must not be added as a generic “execute model output” route.
