# Unified LCSE theory-to-engineering architecture

Status: canonical integration draft; each implementation claim remains bounded by its cited version, test scope and evidence class.

## 1. Non-interchangeable system identities

### 1.1 LCSE Theory — the overarching ontology

`逻辑迫使性结构存在论` is the overall theoretical system. It contains multiple research branches and is not reducible to the structure-computation branch, AI middleware, chip design or a software repository.

### 1.2 Logic-compulsive structural reduction — the meta-logical foundation

`逻辑迫使性结构还原体系` supplies the structural reduction and boundary-identification basis: anchor the referent and category, derive candidate necessary elements, test them through negation/reductio and category-boundary checks, establish non-substitutability, and lock the structure only after the relevant proof obligations are met. Candidate generation is not itself proof of P(S).

### 1.3 Logic Structure Computation — the computational model

`逻辑结构运算体系` is the structure-native computation model developed within LCSE. Its core deconstruction V1.0 has seven complete parts. Part 1 contains deconstructions 1–8; parts 2–7 are distinct and must all be retained. The seventh part is the further argument on uniqueness, completeness, determinacy and minimality.

### 1.4 Middleware — a current engineering application

LCSE Middleware is the current practical entry point for bringing selected structure-computation semantics into existing AI/software systems. It is a governed control and execution-validation layer, not the whole ontology or the complete structure-computation system.

## 2. Integrated architecture and dependency direction

```text
LCSE Theory / ontology
  └─ Logic-compulsive structural reduction (common meta-logical basis)
       └─ Logic Structure Computation (typed structures, P(S), relations, operations)
            ├─ AI computing / semantic candidate generation
            ├─ DSL + four-valued evidence + EAG-PS + finite P(S) solver/checkers
            ├─ RuleProtocol (governed operation/task contract)
            └─ SIR (typed, backend-neutral semantic intermediate representation)
                 └─ Middleware runtime (validation, authorization, execution, readback, audit)
                      └─ Software compiler/backend (database, workflow, provider, etc.)
                           └─ Future physical backend (photonic hardware; separately validated)
```

AI semantic generation is an untrusted candidate-producing plane that interacts with this stack; it does not own or override the formal rules, proof checker, authorization or execution facts.

## 3. Do not confuse architecture layers with rule hierarchy

- V0.2 `L0–L4` are a **rule-authority hierarchy**: formal logic, meta-rules, core operations, domain rules and task rules.
- The GA engineering document's `L0–L7` are a **system/implementation layer mapping** from structural reduction through physical execution.
- They are different classification axes. A same-looking `L0` label does not make the two schemes identical.

## 4. Mathematical and computational contract

### 4.1 Structure and constraints

Use typed structure objects with explicit identity, type, scope, attributes, relations, time, evidence, version and lifecycle. Keep the following distinct:

- `P_id(S)`: identity invariants for the structure under a declared identity policy;
- `P_exec(S,O,C)`: execution constraints for operation O in environment C;
- `P_task(S,Goal,C)`: constraints imposed by the current task goal.

Type identity, instance continuity and observational/operational equivalence are separate relations. A property change is not automatically identity destruction; a task failure is not automatically an identity change.

### 4.2 P(S) and minimality

Finite P(S) minimization is relative to a frozen `W/T/L/C/M/Gamma/Cost/EvidenceSnapshot`. A certificate can establish exactness/completeness/minimality only within that declared finite model and candidate language. Inclusion-minimality is not cardinality-minimality; multiple minimum solutions may coexist; set cover is generally NP-hard.

An open-domain workflow must not silently turn unknown or conflicting evidence into false exclusion witnesses. If the domain or candidate language is incomplete, the result must remain incomplete/unknown or explicitly bounded.

### 4.3 Four-valued evidence versus M3

Preserve TRUE, FALSE, UNKNOWN and CONFLICT as **epistemic evidence states**: what the system can currently establish from available, scoped, provenance-bearing evidence. They are not four ontological truth values for a fully anchored structure property. In the source's ordinary reduction mode, M3 remains bivalent for the proposition within its fixed logic layer, semantic boundary and parameter scope; UNKNOWN means the engine lacks sufficient admissible evidence to determine which side obtains, and CONFLICT means the evidence set contains incompatible support that has not been resolved. Neither may be silently converted to FALSE or TRUE.

The source permits a narrowly defined protocol switch for non-deterministic reduction scenarios to suspend M3's *whole-domain category classification* temporarily, while retaining M3's force in core-element verification and categorical-alienation checks. This is not a general license for the runtime to treat an unanchored or incomplete domain as a four-valued ontology. The switch requires explicit trigger validation, scope, expiry and failure conditions.

A binary solver may run only after its declared scope is closed and all relevant inputs have passed source, freshness, revocation, independence and consistency checks. A hash proves payload integrity, not source truth.

### 4.4 Computation boundary

LCSE computation requires typed structure inputs, anchored target/scope/precision, versioned semantics, explicit evidence status, typed operations with pre/postconditions and identity policy, and replayable outputs/certificates. General open-world reasoning, unrestricted recursive languages and unbounded searches do not inherit finite-model decidability.

## 5. Open-domain local-structure mechanism

An open domain is not made safe by pretending it is closed. The engineering strategy is to construct bounded local scopes and preserve the distinction between local proof and global truth.

A local scope should bind at least:

- tenant and subject/target identity;
- scope ID and semantic-domain version;
- object-domain membership and relation constraints;
- target contract and precision;
- evidence snapshot and rule snapshot;
- relevant structure/P(S) versions;
- proof/certificate dependencies and validity windows;
- resource budgets, search limits and checker trust profile.

Every result is local to that complete scope tuple. Scope expansion, evidence change, rule change, target-contract expiry/revocation or relation change must trigger explicit impact analysis and proof invalidation/revalidation. Historical proofs are not automatically valid in a new scope.

The normal serial workflow first completes each participant's single-structure reduction and P(S) proof, then enters the source's advanced relation-analysis step (step 8) to derive R and R(Sn). The source also defines a separate multi-structure synchronous-reduction branch for cases where the initial semantic anchor already contains several structures with an internally necessary relation; this is not the same as arbitrarily skipping participant identity proof. The runtime must represent the selected workflow branch explicitly.

### 5.1 Relation semantics

A named relation type is not a proven relation. A relation assignment must bind the exact participants, direction/cardinality, relation-specific rule profile, required proof obligations, evidence/rule snapshots, target contract and proof artifacts. For an ecological relation, the checker must verify the proof closure, not merely the presence of `required_proof_refs` strings.

### 5.2 Admission states

- `SATISFIED`: all relation-specific obligations and dependency proofs independently verified for the exact current scope.
- `FALSE`: only an explicit independently verified refutation under an approved relation-specific rule profile.
- `UNKNOWN/INCONCLUSIVE`: missing evidence, missing dependencies, stale/revoked inputs, unavailable checker, budget exhaustion or incomplete closure.
- `CONFLICT`: explicit positive and negative support under configured four-valued semantics.

Unknown, conflict and incomplete proof closure must block candidate admission and downstream execution.

### 5.3 Current blocker

The existing proof replay bundle v3 transports one proof/certificate and one ecological artifact bound to the relation-root certificate. It does not yet provide a verified executable multi-proof dependency closure when required proofs have distinct certificates. Bundle v4 must either transport each independently replayed dependency certificate or represent a compositional certificate DAG that explicitly proves every required proof reference. Opaque assumption strings are insufficient.

## 6. RuleProtocol and SIR relationship

RuleProtocol is a governed task/operation contract: it binds structure identity/version, task goal, constraints, rules, evidence policy, process, permissions, risk, pre/postconditions, expiry, idempotency and audit. It is not merely JSON, and a frozen protocol is not an authorization grant or execution result.

SIR is a typed, canonical, versioned and backend-neutral representation of structure semantics, evidence, relations, operation DAG, pre/postconditions, identity policy, proof obligations, backend capabilities, resource bounds and error model. RuleProtocol may supply task-level intent and execution policy to SIR construction; it must not be treated as identical to SIR or as an executable program.

Compiler lowering must preserve declared observable semantics or carry explicit approximation/error bounds. Compilation success is not execution success.

## 7. AI computing and virtual consciousness fitting

The AI computing architecture is a higher-level reasoning/structure-information processing and scheduling model. Its candidate generation, instantaneous/non-instantaneous reasoning, event/intent lifecycle, multi-dimensional integration and feedback must remain subordinate to the formal constraints and evidence plane.

Virtual consciousness fitting is a separate high-order subject-model research direction involving self-model, subject boundary, continuity, memory, endogenous causal organization and ethical constraints. It must not be conflated with tool-use middleware, nor described as proof of real subjective experience or consciousness.

## 8. Photonic structured computation and Genesis Compiler

Section 3.7 separates logical basis, physical computation and scheduling. The fifth Genesis Compiler chapter describes a staged front-end/logic compilation/logic-to-physical mapping/drive/verification/feedback/extension architecture. SIR is the necessary bridge between semantic structure and a backend.

Logical/topological structure is not automatically identical to physical photonic topology. The chip source itself warns that many parameters and new-paradigm claims are preliminary estimates/drafts. Classical coherent-light/topological photonic simulation is not equivalent to quantum computation. Any physical claim requires device-level mapping, calibration, noise/error analysis, readout, reproducible measurements and independent validation.

## 9. Middleware runtime invariants

1. AI candidate generation never writes trusted rules, grants permits or marks execution complete.
2. Formal Core and independent checker do not depend on LLM SDKs or backend-specific business logic.
3. Rule hierarchy and scope are validated independently of semantic generation.
4. Authorization is a separate service and binds principal, action, resource, scope, version, expiry, nonce and revocation.
5. Execution Gateway accepts only validated SIR plus a valid permit.
6. Provider adapters enforce idempotency, expected state version and fencing at the provider boundary; DB leases alone cannot fence already-sent network requests.
7. Execution state, provider acceptance, success, readback and verified commit remain distinct.
8. Readback comes from the authoritative target system, not the model or executor's own success message.
9. Evidence, receipts, certificates, plans and audit records are immutable/versioned and replayable.
10. Any UNKNOWN, CONFLICT, stale scope, trust failure, checker failure or incomplete proof closure fails closed.

## 10. Maturity and evidence ledger

| Capability | Current defensible state | Not established by that state |
|---|---|---|
| Core theory / reduction | Defined in source texts; proofs/claims require per-proposition review | Universal validity of every open-world proposition |
| P(S) finite minimization | Formal finite-model definitions; research implementations and bounded tests | Global minimum over an unbounded language or real-world domain |
| DSL / four-valued semantics | Defined; partial implementations and conformance tests | Complete production interpreter for every specified atom/formula |
| RuleProtocol | Defined; V4/V5 references and validators | Permit, execution or readback solely from protocol freeze |
| SIR | Defined and partially implemented in software form | Full Genesis Compiler and multi-backend semantic preservation |
| Middleware DEV-0.17 | Synthetic baseline candidate; documented bounded tests | Strict simulated GA or production GA |
| NGM open-domain kernel | Advanced research modules, PostgreSQL-backed stores and passing CI lanes | Complete open-domain proof composition/admission |
| Ecological relation gate | Fail-closed prototype and design contract on research branch | End-to-end executable proof-closure v4 and production wiring |
| AI computing architecture | Architecture/research specification and partial schedulers | Full autonomous structure cognition |
| Virtual consciousness fitting | Research model/specification | Real subjective consciousness |
| Photonic chip | Architecture proposal and preliminary mappings | Device-level performance, production readiness or quantum advantage |

## 11. Release discipline

Keep `DEFINED`, `IMPLEMENTED`, `UNIT_TESTED`, `DIFFERENTIALLY_TESTED`, `FORMALLY_PROVED`, `EMPIRICALLY_VALIDATED` and `NOT_ESTABLISHED` separate from environment tags such as `SYNTHETIC`, `LOCAL_POSTGRES`, `CI_POSTGRES`, `PROVIDER_FAKE`, `PROVIDER_SANDBOX` and `PRODUCTION`. Environment labels do not upgrade evidence level.

V5.0-GA-SIMULATED requires all declared G0–G7 simulated gates. Production GA additionally requires target PostgreSQL/RLS, real KMS/PKI, real provider fencing/readback, canary/rollback, DR, performance, security and operations signoff. NGM research CI passing does not close these release gates.

## 12. Proof dependency compatibility blocker

The current `ProofCertificateV2` intentionally rejects external dependency refs and supports internal compositional DAG edges. The ecological artifact v1 currently checks that required proof-ref strings appear in certificate/node `assumption_refs`; this does not establish those proof conclusions. The root LocalProofRecord external-dependency approach is therefore incompatible with V2. The next ecological proof format must map each required proof_ref to an internal, independently checked certificate node/output digest, and relation-obligation nodes must consume those nodes through `input_node_refs`. The target contract must bind this proof-ref set separately from unresolved generic assumptions. Until then, ecological relation admission is not complete.
## 12. P_id identity lock and participant admission

A typed P_id reduction service now bridges a trusted evidence projection, finite EAG-PS minimization, independent certificate checking, an Ed25519 receipt and immutable tenant/RLS persistence. The scope contract can require P_id and enumerate multiple participant targets. The scoped runtime refuses candidate generation until every declared participant has an identity proof bound to the exact scope, participant identity contract, certificate and checker version.

The new service is not a complete production P(S) discovery implementation: the trusted projector, authoritative closure/identity-contract resolver, KMS/HSM key custody, proof-closure v4 and relation-semantic formalization remain open. A successful result is a finite-language/local-scope result only.## 13. Evidence-backed P_id source projection and participant contracts

The P_id layer now includes a separately signed identity contract per participant and a deterministic evidence-backed projection path. It binds object-domain and evidence snapshots, rule snapshot, semantic/precision parameters, target extension, schema/constants, candidate language and generator. The resolver uses the scoped claim set and EvidenceGraph to verify evidence and revocation, checks payload-to-claim bindings, and preserves TRUE/FALSE/UNKNOWN/CONFLICT rather than coercing missing or conflicting data to FALSE.

Participant identity contracts are distinct from task target contracts. The PostgreSQL runtime requires durable P_id result and participant-contract stores. Ecological relation scopes must declare P_id for every participant. These controls establish bounded local admission, not global open-world completeness; relation proof closure v4, formal relation semantics, trusted closure-certificate verification and production key custody remain open.