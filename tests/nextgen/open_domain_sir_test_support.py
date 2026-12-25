from dataclasses import asdict, fields, is_dataclass, replace
from datetime import timedelta

from lcse_nextgen.eag_ps import digest
from lcse_nextgen.model import FourValue, StructureSnapshot
from lcse_nextgen.operations import (
    HMACOperationAuthorityVerifier, OperationDefinitionRecord, OperationRegistry,
)
from lcse_nextgen.plan_context_registry import (
    HMACPlanContextAuthorityVerifier, PlanContextDefinitionRecord, PlanContextRegistry,
)
from lcse_nextgen.planning_contracts import ResourceBudgetSnapshot, TerminationSnapshot
from lcse_nextgen.sir import ConstraintKind
from test_sir_v2_backend import admissible_context
from test_sir_v2_compiler import SCHEMA, binding, compile_dsl_constraint, fragments, program


class PostgresOpenDomainSIRAssemblyProvider:
    """Test-only trusted template provider, bound to one OpenDomain scope."""

    def _rebind(self, value, build_input, field_name=""):
        scope_id = build_input.result.scope_id
        tenant_ref = build_input.principal.tenant_ref
        target_ref = build_input.identity_binding.target_structure_ref
        identity_contract_ref = build_input.identity_binding.identity_contract_ref
        evidence_refs = tuple(sorted(build_input.evidence_graph.records))
        if is_dataclass(value):
            updates = {}
            for field in fields(value):
                current = getattr(value, field.name)
                updates[field.name] = self._rebind(current, build_input, field.name)
            if isinstance(value, StructureSnapshot) and (
                not value.evidence_refs or set(value.evidence_refs) == {"evidence:anchor"}
            ):
                updates["evidence_refs"] = evidence_refs
            return replace(value, **updates)
        if isinstance(value, tuple):
            if field_name in {"evidence_refs", "positive_evidence_refs"} and value and (
                set(value) == {"evidence:anchor"}
            ):
                return evidence_refs
            return tuple(self._rebind(item, build_input, field_name) for item in value)
        if isinstance(value, list):
            return [self._rebind(item, build_input, field_name) for item in value]
        if isinstance(value, dict):
            return {
                key: self._rebind(item, build_input, str(key))
                for key, item in value.items()
            }
        if isinstance(value, str):
            if field_name == "scope_id" and value == "tenant-a":
                return scope_id
            if field_name == "tenant_ref" and value == "tenant-a":
                return tenant_ref
            if field_name in {
                "structure_id", "reference_ref", "target_structure_ref",
                "target_ref", "owner_ref", "subject_ref", "output_structure_refs",
                "source_structure_refs", "target_structure_refs", "structure_refs",
            } and value == "account-1":
                return target_ref
            if field_name == "identity_contract_ref" and value == "acct-id-v1":
                return identity_contract_ref
            return value
        return value

    def build_context(self, build_input):
        context = self._rebind(admissible_context(), build_input)
        now = build_input.now
        operation = context.think_graph.nodes[0].operation
        operation_authority = HMACOperationAuthorityVerifier(
            b"open-domain-sir-operation-authority-key-32bytes",
            "open-domain-sir-operation:v1",
        )
        created_at = (now - timedelta(minutes=2)).isoformat()
        effective_at = (now - timedelta(minutes=1)).isoformat()
        expires_at = (now + timedelta(hours=1)).isoformat()
        operation_record = OperationDefinitionRecord(
            operation, "issuer:open-domain-operation", "role:operation-authority",
            "approval:open-domain-operation", "source:open-domain-operation",
            digest(asdict(operation)), created_at, effective_at, expires_at,
        )
        operation_registry = OperationRegistry(operation_authority)
        operation_registry.register(
            operation_record,
            operation_authority.sign(
                operation_record, action="PUBLISH",
                issued_at=effective_at, expires_at=expires_at,
            ),
            now=now,
        )

        plan_authority = HMACPlanContextAuthorityVerifier(
            b"open-domain-sir-plan-context-authority-key-32bytes",
            "open-domain-sir-plan-context:v1",
        )
        budget = ResourceBudgetSnapshot(
            "budget:1", build_input.result.scope_id, 10, 2, 10, 60000, 10, "1.0",
        )
        termination = TerminationSnapshot(
            "termination:1", build_input.result.scope_id, 10,
            "proof:termination", "1.0",
        )
        plan_body_digest = digest({
            "budget": asdict(budget), "termination": asdict(termination),
        })
        plan_record = PlanContextDefinitionRecord(
            budget, termination, (), (("resource:sir-v2", 1),),
            "issuer:open-domain-planner", "role:planner",
            "approval:open-domain-plan", "source:open-domain-plan",
            plan_body_digest, created_at, effective_at, expires_at,
        )
        plan_context_resolver = PlanContextRegistry(plan_authority)
        plan_context_resolver.register(
            plan_record,
            plan_authority.sign(
                plan_record, issued_at=effective_at, expires_at=expires_at,
            ),
            now=now,
        )

        evidence_refs = tuple(sorted(build_input.evidence_graph.records))
        anchor = replace(
            context.anchor,
            reference_ref=build_input.identity_binding.target_structure_ref,
            scope_id=build_input.result.scope_id,
            version=context.target_structure_version,
            positive_evidence_refs=evidence_refs,
            context_ref=(
                "open-domain-scope-sha256:" + build_input.result.result_scope_digest
            ),
            status=FourValue.TRUE,
        )
        context = replace(
            context,
            sir_id="sir:open-domain:" + build_input.result.request_id,
            scope_id=build_input.result.scope_id,
            anchor=anchor,
            evidence_graph_ref="evidence-graph-sha256:" + build_input.evidence_graph.snapshot_digest,
            target_structure_ref=build_input.identity_binding.target_structure_ref,
            identity_contract_ref=build_input.identity_binding.identity_contract_ref,
            evidence_snapshot_ref="evidence-snapshot-sha256:" + build_input.evidence_snapshot.snapshot_digest,
            evidence_snapshot_digest=build_input.evidence_snapshot.snapshot_digest,
            evidence_graph=build_input.evidence_graph,
            operation_registry=operation_registry,
            plan_context_resolver=plan_context_resolver,
            now=now,
        )
        self.last_context = context
        return context

    def build_fragments(self, build_input):
        evidence_refs = tuple(sorted(build_input.evidence_graph.records))
        context = self.build_context(build_input)
        operation_refs = tuple(sorted({
            node.operation.operation_id for node in context.think_graph.nodes
        }))
        if not operation_refs:
            raise ValueError("OPEN_DOMAIN_SIR_TEST_CONTEXT_HAS_NO_EXECUTABLE_OPERATION")
        execution_fragment = compile_dsl_constraint(
            program({
                "op": "GE",
                "args": [{"field": "cpu"}, {"const": 2, "type": "Int"}],
            }),
            SCHEMA,
            binding(
                "constraint:execution", ConstraintKind.P_EXEC, "source:execution",
            ),
        )
        result = []
        for fragment in (*fragments(), execution_fragment):
            fragment = self._rebind(fragment, build_input)
            owner_ref = fragment.constraint.owner_ref
            if fragment.constraint.kind is ConstraintKind.P_ID:
                owner_ref = build_input.identity_binding.target_structure_ref
            elif fragment.constraint.kind is ConstraintKind.P_TASK:
                owner_ref = build_input.result.claim_id
            elif fragment.constraint.kind is ConstraintKind.P_EXEC:
                owner_ref = operation_refs[0]
            constraint = replace(
                fragment.constraint,
                owner_ref=owner_ref,
                scope_id=build_input.result.scope_id,
                evidence_refs=evidence_refs,
            )
            source_map = replace(
                fragment.source_map,
                source_ref=build_input.candidate_id,
                content_hash=build_input.candidate_digest,
            )
            obligations = tuple(
                replace(item, scope_id=build_input.result.scope_id)
                for item in fragment.proof_obligations
            )
            result.append(replace(
                fragment, constraint=constraint, source_map=source_map,
                proof_obligations=obligations,
            ))
        return tuple(result)
