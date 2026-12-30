"""Tenant-isolated immutable PostgreSQL store for ecological relation proof artifacts."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import json
from typing import Any, Callable, Mapping

from .eag_ps import digest
from .postgres_schema import verify_tenant_rls_schema, verify_named_check_constraints
from .ecological_relation_replay import (
    EcologicalEnvironmentDenialProofBinding,
    EcologicalRelationObligationWitnessManifestV1,
    EcologicalRelationObligationWitnessManifestV2,
    EcologicalRelationSemanticBindingV1,
    EcologicalEnvironmentDerivationArtifactBinding,
    EcologicalProofObligationBinding,
    EcologicalParticipantIdentityProofBinding,
    EcologicalProofReferenceBinding,
    EcologicalRelationProofArtifact,
)
from .relation_semantics import EcologicalRelationKind


def _canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def _aware_text(value: datetime | None) -> str:
    value = value or datetime.now(timezone.utc)
    if not isinstance(value, datetime) or value.tzinfo is None:
        raise ValueError("ECOLOGICAL_PROOF_ARTIFACT_NOW_MUST_BE_TIMEZONE_AWARE")
    return value.astimezone(timezone.utc).isoformat()


@dataclass(frozen=True)
class EcologicalRelationProofArtifactStoreSnapshot:
    artifacts: tuple[EcologicalRelationProofArtifact, ...]
    snapshot_digest: str
    created_at: str


class PostgresEcologicalRelationProofArtifactStore:
    """Append-only, content-addressed artifact store with tenant RLS and audit chain."""

    def __init__(
        self,
        connection_factory: Callable[[], Any] | None = None,
        *,
        dsn: str | None = None,
        tenant_context: Callable[[], str],
        verify_on_startup: bool = True,
        max_artifact_bytes: int = 512 * 1024,
    ):
        if connection_factory is not None and dsn is not None:
            raise ValueError("POSTGRES_ECOLOGICAL_PROOF_ARTIFACT_CONNECTION_AMBIGUOUS")
        if connection_factory is None:
            if not isinstance(dsn, str) or not dsn.strip():
                raise ValueError("POSTGRES_ECOLOGICAL_PROOF_ARTIFACT_CONNECTION_REQUIRED")
            try:
                import psycopg
            except ImportError:
                raise RuntimeError("PSYCOPG3_OPTIONAL_DEPENDENCY_REQUIRED") from None
            connection_factory = lambda: psycopg.connect(dsn)
        elif not callable(connection_factory):
            raise ValueError("POSTGRES_ECOLOGICAL_PROOF_ARTIFACT_CONNECTION_FACTORY_INVALID")
        if not callable(tenant_context):
            raise ValueError("POSTGRES_ECOLOGICAL_PROOF_ARTIFACT_TENANT_CONTEXT_REQUIRED")
        if type(verify_on_startup) is not bool:
            raise ValueError("POSTGRES_ECOLOGICAL_PROOF_ARTIFACT_STARTUP_AUDIT_FLAG_INVALID")
        if type(max_artifact_bytes) is not int or not 1024 <= max_artifact_bytes <= 512 * 1024:
            raise ValueError("POSTGRES_ECOLOGICAL_PROOF_ARTIFACT_SIZE_LIMIT_INVALID")
        self.connection_factory = connection_factory
        self.tenant_context = tenant_context
        self.verify_on_startup = verify_on_startup
        self.max_artifact_bytes = max_artifact_bytes
        if not self.verify_schema():
            raise RuntimeError("POSTGRES_ECOLOGICAL_PROOF_ARTIFACT_SCHEMA_NOT_READY")
        if verify_on_startup and not self.verify_integrity():
            raise RuntimeError("POSTGRES_ECOLOGICAL_PROOF_ARTIFACT_INTEGRITY_CHECK_FAILED")

    def _connect(self):
        connection = self.connection_factory()
        if getattr(connection, "autocommit", False):
            connection.autocommit = False
        return connection

    def _tenant_id(self) -> str:
        value = self.tenant_context()
        if (
            not isinstance(value, str) or not value or value != value.strip()
            or len(value) > 256 or "\x00" in value
        ):
            raise ValueError("POSTGRES_ECOLOGICAL_PROOF_ARTIFACT_TENANT_CONTEXT_INVALID")
        return value

    @staticmethod
    def _set_tenant(cursor, tenant_id: str) -> None:
        cursor.execute("SELECT set_config('lcse.tenant_id', %s, true)", (tenant_id,))

    @staticmethod
    def _row_dict(cursor, row) -> dict[str, Any]:
        if isinstance(row, Mapping):
            return dict(row)
        names = [item.name if hasattr(item, "name") else item[0] for item in cursor.description]
        return dict(zip(names, row))

    @staticmethod
    def _json_object(value: Any) -> dict[str, Any]:
        parsed = json.loads(value) if isinstance(value, str) else value
        if not isinstance(parsed, Mapping):
            raise ValueError("POSTGRES_ECOLOGICAL_PROOF_ARTIFACT_JSON_INVALID")
        return dict(parsed)

    @classmethod
    def _artifact_from_payload(cls, value: Any) -> EcologicalRelationProofArtifact:
        payload = cls._json_object(value)
        payload["relation_kind"] = EcologicalRelationKind(payload["relation_kind"])
        for key in ("participant_refs", "proof_obligation_kinds", "required_proof_refs"):
            payload[key] = tuple(payload[key])
        bindings = []
        participant_bindings = tuple(
            EcologicalParticipantIdentityProofBinding(**dict(item))
            for item in payload["participant_identity_bindings"]
        )
        payload["participant_identity_bindings"] = participant_bindings
        proof_reference_bindings = []
        for item in payload.get("proof_reference_bindings", ()):
            binding_payload = dict(item)
            binding_payload["source_evidence_refs"] = tuple(
                binding_payload.get("source_evidence_refs", ())
            )
            proof_reference_bindings.append(
                EcologicalProofReferenceBinding(**binding_payload)
            )
        payload["proof_reference_bindings"] = tuple(proof_reference_bindings)
        witness_manifest_payload = payload.pop("obligation_witness_manifest", None)
        witness_manifest_digest = payload.pop("obligation_witness_manifest_digest", None)
        witness_manifest = None
        if isinstance(witness_manifest_payload, Mapping):
            manifest_schema = witness_manifest_payload.get("schema_version")
            if manifest_schema == "lcse-ecological-relation-obligation-witness-manifest/2":
                witness_manifest = EcologicalRelationObligationWitnessManifestV2.from_body(
                    witness_manifest_payload,
                )
            else:
                witness_manifest = EcologicalRelationObligationWitnessManifestV1.from_body(
                    witness_manifest_payload,
                )
        if witness_manifest is not None and witness_manifest_digest != witness_manifest.content_digest:
            raise ValueError("POSTGRES_ECOLOGICAL_PROOF_ARTIFACT_WITNESS_MANIFEST_DIGEST_MISMATCH")
        payload["obligation_witness_manifest"] = witness_manifest
        semantic_binding_payload = payload.pop("relation_semantic_binding", None)
        semantic_binding_digest = payload.pop("relation_semantic_binding_digest", None)
        semantic_binding = (
            EcologicalRelationSemanticBindingV1.from_body(semantic_binding_payload)
            if isinstance(semantic_binding_payload, Mapping) else None
        )
        if semantic_binding is not None and semantic_binding_digest != semantic_binding.content_digest:
            raise ValueError("POSTGRES_ECOLOGICAL_PROOF_ARTIFACT_SEMANTIC_BINDING_DIGEST_MISMATCH")
        payload["relation_semantic_binding"] = semantic_binding
        environment_binding_payload = payload.get("environment_derivation_binding")
        if environment_binding_payload is not None:
            environment_binding_payload = dict(environment_binding_payload)
            binding_schema = environment_binding_payload.pop("schema", None)
            parameter_boundary_digest = environment_binding_payload.pop(
                "parameter_boundary_digest", None,
            )
            if (
                binding_schema != "lcse-ecological-environment-derivation-artifact/1"
                or parameter_boundary_digest
                != digest(dict(environment_binding_payload.get("parameter_boundary_body", {})))
            ):
                raise ValueError("POSTGRES_ECOLOGICAL_PROOF_ARTIFACT_R01_BINDING_DIGEST_MISMATCH")
            environment_binding_payload["target_refs"] = tuple(
                environment_binding_payload["target_refs"]
            )
            environment_binding_payload["target_projection_digests"] = tuple(
                tuple(item) for item in environment_binding_payload["target_projection_digests"]
            )
            environment_binding_payload["denial_witness_bindings"] = tuple(
                EcologicalEnvironmentDenialProofBinding(
                    target_ref=item["target_ref"],
                    proof_ref=item["proof_ref"],
                    witness_body=dict(item["witness_body"]),
                )
                for item in environment_binding_payload["denial_witness_bindings"]
            )
            payload["environment_derivation_binding"] = (
                EcologicalEnvironmentDerivationArtifactBinding(**environment_binding_payload)
            )
        for item in payload["obligation_bindings"]:
            item = dict(item)
            for key in (
                "certificate_node_refs", "rule_refs", "rule_versions", "rule_digests",
                "required_proof_refs", "expected_output_digests",
            ):
                item[key] = tuple(item[key])
            bindings.append(EcologicalProofObligationBinding(**item))
        payload["obligation_bindings"] = tuple(bindings)
        return EcologicalRelationProofArtifact(**payload)

    def verify_schema(self) -> bool:
        return (
            verify_tenant_rls_schema(self.connection_factory, {
                "lcse_ecological_relation_proof_artifact": "lcse_ecological_relation_proof_artifact_tenant_policy",
                "lcse_ecological_relation_proof_artifact_event_head": "lcse_ecological_proof_artifact_event_head_tenant_policy",
                "lcse_ecological_relation_proof_artifact_event": "lcse_ecological_relation_proof_artifact_event_tenant_policy",
            })
            and verify_named_check_constraints(
                self.connection_factory,
                "lcse_ecological_relation_proof_artifact",
                {
                    "lcse_ecological_relation_proof_artifact_v3_proof_refs_check": (
                        "proof_reference_bindings", "required_proof_refs",
                        "lcse-ecological-relation-proof/3",
                    ),
                    "lcse_ecological_relation_proof_artifact_v3_scope_digest_check": (
                        "scope_snapshot_digest", "^[0-9a-f]+$",
                    ),
                },
            )
        )

    def _append_event(
        self, cursor, *, tenant_id: str, artifact: EcologicalRelationProofArtifact,
        occurred_at: str,
    ) -> None:
        cursor.execute(
            "INSERT INTO lcse_ecological_relation_proof_artifact_event_head(tenant_id,last_sequence,last_hash) "
            "VALUES(%s,0,'') ON CONFLICT(tenant_id) DO NOTHING", (tenant_id,),
        )
        cursor.execute(
            "SELECT last_sequence,last_hash FROM lcse_ecological_relation_proof_artifact_event_head "
            "WHERE tenant_id=%s FOR UPDATE", (tenant_id,),
        )
        head = self._row_dict(cursor, cursor.fetchone())
        sequence = head["last_sequence"] + 1
        previous_hash = head["last_hash"]
        payload = {
            "artifact_ref": artifact.artifact_ref,
            "content_digest": artifact.content_digest,
            "relation_ref": artifact.relation_ref,
            "certificate_digest": artifact.certificate_digest,
        }
        body = {
            "tenant_id": tenant_id, "sequence": sequence,
            "artifact_ref": artifact.artifact_ref,
            "action": "ECOLOGICAL_RELATION_ARTIFACT_STORED",
            "previous_hash": previous_hash, "payload": payload, "occurred_at": occurred_at,
        }
        event_hash = digest(body)
        cursor.execute(
            "INSERT INTO lcse_ecological_relation_proof_artifact_event "
            "(tenant_id,sequence,artifact_ref,action,previous_hash,event_hash,payload_json,occurred_at) "
            "VALUES(%s,%s,%s,'ECOLOGICAL_RELATION_ARTIFACT_STORED',%s,%s,%s::jsonb,%s)",
            (tenant_id, sequence, artifact.artifact_ref, previous_hash,
             event_hash, _canonical(payload), occurred_at),
        )
        cursor.execute(
            "UPDATE lcse_ecological_relation_proof_artifact_event_head "
            "SET last_sequence=%s,last_hash=%s WHERE tenant_id=%s",
            (sequence, event_hash, tenant_id),
        )

    def put(self, artifact: EcologicalRelationProofArtifact, *, now: datetime | None = None) -> bool:
        if not isinstance(artifact, EcologicalRelationProofArtifact) or artifact.validate():
            raise ValueError("ECOLOGICAL_PROOF_ARTIFACT_STORE_ARTIFACT_INVALID")
        tenant_id = self._tenant_id()
        if artifact.tenant_ref != tenant_id:
            raise ValueError("POSTGRES_ECOLOGICAL_PROOF_ARTIFACT_TENANT_BINDING_MISMATCH")
        payload = {**artifact.body(), "artifact_ref": artifact.artifact_ref}
        canonical = _canonical(payload)
        if len(canonical.encode("utf-8")) > self.max_artifact_bytes:
            raise ValueError("POSTGRES_ECOLOGICAL_PROOF_ARTIFACT_PAYLOAD_TOO_LARGE")
        occurred_at = _aware_text(now)
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                self._set_tenant(cursor, tenant_id)
                cursor.execute(
                    "SELECT pg_advisory_xact_lock(hashtextextended(%s,0))",
                    (tenant_id + ":ecological-proof-artifact:" + artifact.content_digest,),
                )
                cursor.execute(
                    "INSERT INTO lcse_ecological_relation_proof_artifact "
                    "(tenant_id,content_digest,artifact_ref,artifact_json,created_at) "
                    "VALUES(%s,%s,%s,%s::jsonb,%s) ON CONFLICT DO NOTHING",
                    (tenant_id, artifact.content_digest, artifact.artifact_ref, canonical, occurred_at),
                )
                inserted = cursor.rowcount == 1
                if inserted:
                    self._append_event(
                        cursor, tenant_id=tenant_id, artifact=artifact, occurred_at=occurred_at,
                    )
                cursor.execute(
                    "SELECT content_digest,artifact_ref,artifact_json "
                    "FROM lcse_ecological_relation_proof_artifact "
                    "WHERE tenant_id=%s AND content_digest=%s",
                    (tenant_id, artifact.content_digest),
                )
                row = cursor.fetchone()
                if row is None:
                    raise RuntimeError("POSTGRES_ECOLOGICAL_PROOF_ARTIFACT_WRITE_READBACK_MISSING")
                stored = self._row_dict(cursor, row)
                if (
                    stored["content_digest"] != artifact.content_digest
                    or stored["artifact_ref"] != artifact.artifact_ref
                    or _canonical(self._json_object(stored["artifact_json"])) != canonical
                ):
                    raise ValueError("POSTGRES_ECOLOGICAL_PROOF_ARTIFACT_IMMUTABLE_CONFLICT")
            connection.commit()
            return inserted
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def get_by_digest(self, content_digest: str) -> EcologicalRelationProofArtifact | None:
        if (
            not isinstance(content_digest, str) or len(content_digest) != 64
            or any(ch not in "0123456789abcdef" for ch in content_digest)
        ):
            raise ValueError("ECOLOGICAL_PROOF_ARTIFACT_STORE_DIGEST_INVALID")
        tenant_id = self._tenant_id()
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                self._set_tenant(cursor, tenant_id)
                cursor.execute(
                    "SELECT content_digest,artifact_ref,artifact_json "
                    "FROM lcse_ecological_relation_proof_artifact "
                    "WHERE tenant_id=%s AND content_digest=%s",
                    (tenant_id, content_digest),
                )
                row = cursor.fetchone()
                if row is None:
                    connection.commit()
                    return None
                stored = self._row_dict(cursor, row)
                payload = self._json_object(stored["artifact_json"])
                if len(_canonical(payload).encode("utf-8")) > self.max_artifact_bytes:
                    raise ValueError("POSTGRES_ECOLOGICAL_PROOF_ARTIFACT_READBACK_TOO_LARGE")
                artifact = self._artifact_from_payload(payload)
                if (
                    artifact.validate()
                    or artifact.content_digest != content_digest
                    or artifact.artifact_ref != stored["artifact_ref"]
                    or artifact.tenant_ref != tenant_id
                ):
                    raise ValueError("POSTGRES_ECOLOGICAL_PROOF_ARTIFACT_READBACK_BINDING_MISMATCH")
            connection.commit()
            return artifact
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def snapshot(self) -> EcologicalRelationProofArtifactStoreSnapshot:
        if not self.verify_integrity():
            raise ValueError("POSTGRES_ECOLOGICAL_PROOF_ARTIFACT_STORE_INTEGRITY_FAILED")
        tenant_id = self._tenant_id()
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                self._set_tenant(cursor, tenant_id)
                cursor.execute(
                    "SELECT artifact_json FROM lcse_ecological_relation_proof_artifact "
                    "WHERE tenant_id=%s ORDER BY content_digest", (tenant_id,),
                )
                artifacts = tuple(
                    self._artifact_from_payload(self._row_dict(cursor, row)["artifact_json"])
                    for row in cursor.fetchall()
                )
            connection.commit()
            return EcologicalRelationProofArtifactStoreSnapshot(
                artifacts, digest([item.content_digest for item in artifacts]),
                datetime.now(timezone.utc).isoformat(),
            )
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def verify_integrity(self) -> bool:
        tenant_id = self._tenant_id()
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
                self._set_tenant(cursor, tenant_id)
                cursor.execute(
                    "SELECT content_digest,artifact_ref,artifact_json "
                    "FROM lcse_ecological_relation_proof_artifact "
                    "WHERE tenant_id=%s ORDER BY content_digest", (tenant_id,),
                )
                artifacts: dict[str, EcologicalRelationProofArtifact] = {}
                for raw in cursor.fetchall():
                    row = self._row_dict(cursor, raw)
                    payload = self._json_object(row["artifact_json"])
                    if len(_canonical(payload).encode("utf-8")) > self.max_artifact_bytes:
                        return False
                    artifact = self._artifact_from_payload(payload)
                    if (
                        artifact.validate()
                        or artifact.content_digest != row["content_digest"]
                        or artifact.artifact_ref != row["artifact_ref"]
                        or artifact.tenant_ref != tenant_id
                    ):
                        return False
                    artifacts[artifact.content_digest] = artifact
                cursor.execute(
                    "SELECT sequence,artifact_ref,action,previous_hash,event_hash,payload_json,occurred_at "
                    "FROM lcse_ecological_relation_proof_artifact_event "
                    "WHERE tenant_id=%s ORDER BY sequence", (tenant_id,),
                )
                events = [self._row_dict(cursor, row) for row in cursor.fetchall()]
                cursor.execute(
                    "SELECT last_sequence,last_hash FROM lcse_ecological_relation_proof_artifact_event_head "
                    "WHERE tenant_id=%s", (tenant_id,),
                )
                head = cursor.fetchone()
                previous_hash = ""
                seen: set[str] = set()
                for sequence, event in enumerate(events, start=1):
                    payload = self._json_object(event["payload_json"])
                    artifact_ref = event["artifact_ref"]
                    artifact = next(
                        (item for item in artifacts.values() if item.artifact_ref == artifact_ref),
                        None,
                    )
                    if (
                        event["sequence"] != sequence
                        or event["previous_hash"] != previous_hash
                        or event["action"] != "ECOLOGICAL_RELATION_ARTIFACT_STORED"
                        or artifact is None or artifact_ref in seen
                    ):
                        return False
                    body = {
                        "tenant_id": tenant_id, "sequence": sequence,
                        "artifact_ref": artifact_ref, "action": event["action"],
                        "previous_hash": event["previous_hash"],
                        "payload": payload, "occurred_at": event["occurred_at"],
                    }
                    event_hash = digest(body)
                    if (
                        event_hash != event["event_hash"]
                        or payload != {
                            "artifact_ref": artifact.artifact_ref,
                            "content_digest": artifact.content_digest,
                            "relation_ref": artifact.relation_ref,
                            "certificate_digest": artifact.certificate_digest,
                        }
                    ):
                        return False
                    seen.add(artifact_ref)
                    previous_hash = event_hash
                if set(item.artifact_ref for item in artifacts.values()) != seen:
                    return False
                if events:
                    if head is None or head[0] != len(events) or head[1] != previous_hash:
                        return False
                elif head is not None and (head[0] != 0 or head[1] != ""):
                    return False
                connection.commit()
                return True
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()
