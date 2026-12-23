# NGM deployment identity Alpha slice

## Local deterministic demonstration

From the repository root:

```bash
PYTHONPATH=src python -m examples.nextgen.deployment_identity_open_domain_demo
```

The demo freezes its clock and uses fixed demo-only Ed25519/HMAC keys. It creates an ephemeral SQLite evidence/candidate database and in-memory identity, contract, proof-certificate and run-journal stores. It prints a JSON result containing:

- the four-object witness universe and twelve evidence-backed claims;
- the three-predicate EAG-PS minimum (cardinality 3);
- the three independent negative witnesses;
- the signed P_id receipt and typed `P_ID_IDENTITY` compositional certificate;
- OpenDomain candidate admission and idempotent recovery evidence.

The local script is a deterministic demonstration harness, not a production persistence setup. The fixed signing keys are public demo fixtures and must never be reused outside this example.

## Automated verification

Run the deterministic demo test with the normal Python test suite:

```bash
PYTHONPATH=src pytest -q tests/nextgen/test_deployment_identity_alpha_demo.py
```

For the PostgreSQL 16 end-to-end persistence/RLS/recovery verification, configure `LCSE_TEST_POSTGRES_DSN` for a disposable PostgreSQL database and run:

```bash
PYTHONPATH=src pytest -q tests/nextgen/test_postgres_migrations.py::test_postgres_open_domain_executes_three_predicate_deployment_p_id_and_recovers
```

That test applies the repository's PostgreSQL migrations in an isolated schema, creates a non-owner runtime role, and exercises the evidence, identity-record, identity-contract, compositional proof-certificate and OpenDomain run-journal stores under tenant RLS.

## Scope boundary

The P_id result is a finite, local proof for the explicitly frozen witness universe, candidate grammar, evidence snapshot, rule snapshot, scope and budgets. This slice does not yet demonstrate P_task/P_exec operation execution, every ecological relation semantic, arbitrary open-world ontology completeness or Production GA.


## P_task / P_exec structural admission

The JSON output also contains `operation_admission`. The demo binds the P_id receipt and typed compositional proof into the structural runtime, independently replays the P_id node, then verifies a signed operation definition and separate P_task/P_exec constraints.

Expected boundaries:
- identity-preserving operation proposal: accepted as a candidate;
- task constraint failure: rejected;
- execution-environment constraint failure: rejected;
- identity-breaking output under PRESERVE: rejected;
- `executable=false`, `authorization=NOT_GRANTED` for the accepted candidate.

No external provider is called and no side effect is executed. Real provider execution and independent readback remain later production gates.
