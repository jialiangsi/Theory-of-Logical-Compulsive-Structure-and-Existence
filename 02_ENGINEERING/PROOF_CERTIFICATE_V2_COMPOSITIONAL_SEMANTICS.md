# Proof Certificate V2 — compositional finite-rule replay semantics

Status: engineering design draft v0.1; not implemented and not an acceptance claim.

## 1. Purpose and boundary

The current `lcse-proof-cert/1` model can encode a topologically ordered DAG, but the implemented `FiniteRuleCertificateChecker` deliberately accepts only one finite-rule/1 instance node. A graph edge alone does not define how a parent result participates in a child operation. V2 therefore specifies typed, deterministic composition before any multi-node certificate can return PASS.

V2 is a bounded proof-replay format, not a claim of general theorem proving, open-world completeness, or global structural minimality. Unsupported semantics return INCONCLUSIVE. Malformed bindings or a contradicted derivation return FAIL. Resource exhaustion never becomes PASS or FAIL-by-assumption.

The semantic layers remain distinct:
- a proof certificate records a derivation artifact;
- the checker independently replays the declared rule applications;
- evidence verification authenticates source attestations;
- the target contract decides whether the root result meets the requested output;
- the receipt signer attests the checker's exact decision, not the truth of unverified external reality.

## 2. Certificate schema

V2 uses `schema_version = "lcse-proof-cert/2"`. Each node contains:

- `node_ref`: immutable node identity;
- `rule_ref`, `rule_version`, `rule_digest`: exact RuleRecord binding;
- `input_node_refs`: ordered references to prior nodes;
- `input_slot_refs`: ordered slot references, one-to-one with input_node_refs;
- `claim_ref`: the claim whose subject/semantics/scope the node output asserts;
- `evidence_refs`, `assumption_refs`: canonical premise references;
- `output_structure`, `output_digest`: canonical result object and its digest.

Certificate-level evidence_refs and assumption_refs are exactly the sorted unions of the node-level references. Internal DAG edges are not external proof dependencies. V2 initially rejects non-empty external `dependency_refs`; recursive external dependency resolution requires a separately versioned ProofRegistry closure protocol.

The certificate is content-addressed over the schema version, scope digest, root, ordered nodes, all bindings, evidence/assumption sets, rule aggregate digest and creation time. Node order is a topological execution order; the root is last; every node must be reachable from the root; cycles, duplicate edges, duplicate slots and disconnected nodes are invalid.

## 3. finite-rule/2 expression language

A RuleRecord may reference a content-addressed `finite-rule/2` expression document:

```json
{
  "schema_version": "finite-rule/2",
  "input_slots": [
    {"slot_ref": "slot:source", "required_effect": "ALLOW"}
  ],
  "domains": [
    ["amount", [0, 50, 100, 200]],
    ["region", ["EU", "US"]]
  ],
  "structure_ref_binding": {
    "op": "input",
    "slot_ref": "slot:source",
    "path": "structure_ref"
  },
  "output_bindings": [
    {
      "field": "amount",
      "source": {"op": "input", "slot_ref": "slot:source", "path": "assignment.amount"}
    },
    {
      "field": "region",
      "source": {"op": "const", "value": "EU"}
    }
  ],
  "condition": {
    "op": "and",
    "args": [
      {"op": "gt", "field": "amount", "value": 100},
      {"op": "eq", "field": "region", "value": "EU"}
    ]
  },
  "effect": "ALLOW"
}
```

Normative rules:

1. `input_slots` may be empty for a leaf rule; otherwise it is a uniquely named, lexically sorted tuple. Its length and order must exactly match the node's `input_slot_refs` and `input_node_refs`. A leaf rule must have no input node or slot references.
2. Each input slot is bound to exactly one predecessor node. A slot's `required_effect` and optional `required_structure_ref` must match that predecessor's independently replayed output.
3. `structure_ref_binding` is either a constant structure reference or a copy from an input slot's `structure_ref`. Arbitrary expressions and runtime lookups are unsupported in v2.0.
4. Every output assignment field is defined exactly once by `output_bindings`. A source is either a JSON scalar constant or a copy from one of the fixed input paths `structure_ref`, `effect`, or `assignment.<declared-field>`. Dynamic paths, code, callbacks and unbounded lookups are forbidden.
5. The computed output assignment must contain exactly the declared domain fields, with values of the exact declared scalar types and inside the finite domains.
6. The existing bounded boolean AST (`const`, `and`, `or`, `not`, `eq/ne/lt/lte/gt/gte`, `in/not_in`) is evaluated over the computed output assignment. Unsupported operators, unbounded domains, non-finite values, type coercion and assignment-budget overflow return INCONCLUSIVE.
7. The output object is exactly `{structure_ref, assignment, effect}`; its values must equal the deterministically recomputed values. The certificate cannot choose an output inconsistent with the rule's bindings.
8. RuleRecord formal_expression_hash must equal the resolved finite-rule/2 document digest. RuleRecord authority, active interval, version, tenant and scope are checked independently for every node.

## 4. Evidence and claim binding per node

For every node:
- `claim_ref` resolves to exactly one ClaimRecord in the frozen tenant snapshot;
- ClaimRecord.scope_id equals the new LocalScope.scope_id;
- ClaimRecord.semantics_version equals the new LocalScope.semantic_version;
- ClaimRecord.subject_ref equals the recomputed output.structure_ref;
- every evidence reference resolves to a record with the exact claim_ref and scope;
- every supporting premise has SUPPORTS polarity and a payload `lcse_fact` exactly equal to the recomputed node output;
- the independent EvidenceVerifier verifies the source receipt at the checker's trusted clock time, including issuer, payload digest, provenance, scope and validity;
- active verified contradictory evidence in the same claim/scope makes the node FAIL; unresolved contradictory evidence makes it INCONCLUSIVE;
- every assumption reference is present in the new LocalScope assumptions.

The EvidenceStore's event hash chain and snapshot digest are storage-integrity checks only. They do not replace independent source-signature verification. A stored `VERIFIED` enum or a caller-provided evidence index is never sufficient.

## 5. Root target contract

A structurally valid derivation is not yet a successful task result. PASS also requires an independently resolved target contract pinned by `LocalScope.target_contract_ref`. The contract must bind:
- tenant, scope, target and semantic version;
- expected root structure identity/type;
- required output fields/effect or an explicit target predicate;
- accepted assumptions and evidence policy;
- version and content digest.

The root node's recomputed output must satisfy that contract exactly. If no trusted target-contract resolver is configured, the checker returns INCONCLUSIVE. A rule result must not silently define its own success target.

## 6. Bounded resource and termination policy

The initial V2 checker profile is deliberately bounded:
- maximum 256 nodes;
- maximum DAG depth 64;
- maximum fan-in 16 per node;
- maximum 32 input slots per rule;
- maximum 10,000 finite assignments per rule;
- maximum 16 MiB canonical certificate payload;
- maximum 8 MiB evidence payload projection per task;
- wall-clock, CPU, memory, process and output limits enforced by the parent process/container boundary;
- heartbeat/lease renewal while replay is active.

The checker must process nodes in certificate topological order and charge deterministic per-node cost. A budget breach returns INCONCLUSIVE with a stable resource-limit code. The checker may not truncate nodes, premises, evidence or candidate sets and then claim PASS.

## 7. Decision and receipt rules

- PASS: every node is replayed; all claims/evidence/rules/assumptions are bound; root target contract is satisfied; the complete certificate digest and exact premise closure are included in the decision.
- FAIL: a well-formed supported derivation contradicts its rule, source fact, input binding, target contract or trusted verified evidence.
- INCONCLUSIVE: unsupported schema/operator, unavailable trust source, unknown/conflicting evidence, unresolved external dependency, missing target contract, or resource/time limit.

The parent executor must require a content-addressed certificate for PASS and bind the signed receipt to the exact certificate digest and exact dependency/evidence/assumption closure. New evidence references cannot be promoted into a new proof unless a new certificate is produced and content-addressed. A child process cannot choose its own checker identity, signer, scope, task, proof or certificate identity.

## 8. Required independent tests before implementation is accepted

- valid single-node v2 replay;
- valid two-node chain and multi-input join;
- input-slot reorder, parent substitution, missing slot, duplicate slot and wrong predecessor type;
- output-binding substitution, undeclared output field, wrong scalar type and out-of-domain value;
- rule version/body digest tampering and inactive/expired/foreign-tenant rule;
- wrong claim subject, semantic version, claim scope and target-contract digest;
- forged, missing, expired, future-dated, revoked and wrong-scope evidence receipts;
- REFUTES premise used as support and verified contradictory evidence;
- unknown/unverified contradiction yields INCONCLUSIVE rather than false FAIL;
- disconnected DAG, cycle, root mismatch, depth/fan-in/node-budget overflow;
- deterministic replay across Python versions and independent checker implementations;
- crash, timeout, heartbeat loss, lease expiry/fencing, signer substitution and receipt replay;
- differential tests against a second independently implemented evaluator.

## 9. Current implementation status

Implemented today: content-addressed v1 certificates, topological DAG shape validation, immutable certificate stores, subprocess transport, lease-aware worker, signer adapter, and a single-node finite-rule/1 checker with independent evidence receipt verification.

Not implemented: the v2 node schema, finite-rule/2 input-slot language, multi-node semantic replay, trusted target-contract resolver, external dependency closure, and production signing/sandbox services. Until those are implemented and independently tested, multi-node certificates remain INCONCLUSIVE and no v2 capability is advertised as available.
