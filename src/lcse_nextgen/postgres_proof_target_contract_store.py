"""Tenant-isolated immutable PostgreSQL store for signed proof target contracts."""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import json
from typing import Any, Callable, Mapping

from .eag_ps import digest
from .postgres_schema import verify_tenant_rls_schema
from .proof_target_contract import ProofTargetContract


def _canonical(value: Any) -> str:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False,
    )


def _aware_text(value: datetime | None) -> str:
    value = value or datetime.now(timezone.utc)
    if not isinstance(value, datetime) or value.tzinfo is None:
        raise ValueError("PROOF_TARGET_CONTRACT_NOW_MUST_BE_TIMEZONE_AWARE")
    return value.astimezone(timezone.utc).isoformat()


@dataclass(frozen=True)
class ProofTargetContractStoreSnapshot:
    contracts: tuple[ProofTargetContract, ...]
    snapshot_digest: str
    created_at: str


class PostgresProofTargetContractStore:
    """Append-only content-addressed store; tenant is derived only from server context."""

    def __init__(
        self,
        connection_factory: Callable[[], Any] | None = None,
        *,
        dsn: str | None = None,
        tenant_context: Callable[[], str],
        verify_on_startup: bool = True,
        max_contract_bytes: int = 128 * 1024,
    ):
        if connection_factory is not None and dsn is not None:
            raise ValueError("POSTGRES_PROOF_TARGET_CONTRACT_CONNECTION_AMBIGUOUS")
        if connection_factory is None:
            if not isinstance(dsn, str) or not dsn.strip():
                raise ValueError("POSTGRES_PROOF_TARGET_CONTRACT_CONNECTION_REQUIRED")
            try:
                import psycopg
            except ImportError:
                raise RuntimeError("PSYCOPG3_OPTIONAL_DEPENDENCY_REQUIRED") from None
            connection_factory = lambda: psycopg.connect(dsn)
        elif not callable(connection_factory):
            raise ValueError("POSTGRES_PROOF_TARGET_CONTRACT_CONNECTION_FACTORY_INVALID")
        if not callable(tenant_context):
            raise ValueError("POSTGRES_PROOF_TARGET_CONTRACT_TENANT_CONTEXT_REQUIRED")
        if type(verify_on_startup) is not bool:
            raise ValueError("POSTGRES_PROOF_TARGET_CONTRACT_STARTUP_AUDIT_FLAG_INVALID")
        if type(max_contract_bytes) is not int or not 1024 <= max_contract_bytes <= 128 * 1024:
            raise ValueError("POSTGRES_PROOF_TARGET_CONTRACT_SIZE_LIMIT_INVALID")
        self.connection_factory = connection_factory
        self.tenant_context = tenant_context
        self.verify_on_startup = verify_on_startup
        self.max_contract_bytes = max_contract_bytes
        if not self.verify_schema():
            raise RuntimeError("POSTGRES_PROOF_TARGET_CONTRACT_SCHEMA_NOT_READY")
        if verify_on_startup and not self.verify_integrity():
            raise RuntimeError("POSTGRES_PROOF_TARGET_CONTRACT_INTEGRITY_CHECK_FAILED")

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
            raise ValueError("POSTGRES_PROOF_TARGET_CONTRACT_TENANT_CONTEXT_INVALID")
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
            raise ValueError("POSTGRES_PROOF_TARGET_CONTRACT_JSON_INVALID")
        return dict(parsed)

    @classmethod
    def _contract_from_payload(cls, value: Any) -> ProofTargetContract:
        payload = cls._json_object(value)
        for name in (
            "required_assumption_refs", "required_proof_refs",
            "required_identity_target_refs",
        ):
            refs = payload.get(name, ())
            if isinstance(refs, list):
                payload[name] = tuple(refs)
        return ProofTargetContract(**payload)

    def verify_schema(self) -> bool:
        return verify_tenant_rls_schema(self.connection_factory, {
            "lcse_proof_target_contract": "lcse_proof_target_contract_tenant_policy",
            "lcse_proof_target_contract_event_head": "lcse_proof_target_contract_event_head_tenant_policy",
            "lcse_proof_target_contract_event": "lcse_proof_target_contract_event_tenant_policy",
        })

    def _append_event(
        self, cursor, *, tenant_id: str, contract: ProofTargetContract, occurred_at: str,
    ) -> None:
        cursor.execute(
            "INSERT INTO lcse_proof_target_contract_event_head(tenant_id,last_sequence,last_hash) "
            "VALUES(%s,0,'') ON CONFLICT(tenant_id) DO NOTHING", (tenant_id,),
        )
        cursor.execute(
            "SELECT last_sequence,last_hash FROM lcse_proof_target_contract_event_head "
            "WHERE tenant_id=%s FOR UPDATE", (tenant_id,),
        )
        head = self._row_dict(cursor, cursor.fetchone())
        sequence = head["last_sequence"] + 1
        previous_hash = head["last_hash"]
        payload = {
            "contract_ref": contract.contract_ref,
            "content_digest": contract.content_digest,
            "issuer_ref": contract.issuer_ref,
        }
        body = {
            "tenant_id": tenant_id, "sequence": sequence,
            "contract_ref": contract.contract_ref, "action": "TARGET_CONTRACT_STORED",
            "previous_hash": previous_hash, "payload": payload, "occurred_at": occurred_at,
        }
        event_hash = digest(body)
        cursor.execute(
            "INSERT INTO lcse_proof_target_contract_event "
            "(tenant_id,sequence,contract_ref,action,previous_hash,event_hash,payload_json,occurred_at) "
            "VALUES(%s,%s,%s,'TARGET_CONTRACT_STORED',%s,%s,%s::jsonb,%s)",
            (tenant_id, sequence, contract.contract_ref, previous_hash,
             event_hash, _canonical(payload), occurred_at),
        )
        cursor.execute(
            "UPDATE lcse_proof_target_contract_event_head SET last_sequence=%s,last_hash=%s "
            "WHERE tenant_id=%s", (sequence, event_hash, tenant_id),
        )

    def put(self, contract: ProofTargetContract, *, now: datetime | None = None) -> bool:
        if not isinstance(contract, ProofTargetContract) or contract.validate():
            raise ValueError("PROOF_TARGET_CONTRACT_INVALID")
        tenant_id = self._tenant_id()
        if contract.tenant_ref != tenant_id:
            raise ValueError("POSTGRES_PROOF_TARGET_CONTRACT_TENANT_BINDING_MISMATCH")
        canonical = _canonical(asdict(contract))
        if len(canonical.encode("utf-8")) > self.max_contract_bytes:
            raise ValueError("POSTGRES_PROOF_TARGET_CONTRACT_PAYLOAD_TOO_LARGE")
        occurred_at = _aware_text(now)
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                self._set_tenant(cursor, tenant_id)
                cursor.execute(
                    "SELECT pg_advisory_xact_lock(hashtextextended(%s,0))",
                    (tenant_id + ":proof-target-contract:" + contract.contract_ref,),
                )
                cursor.execute(
                    "INSERT INTO lcse_proof_target_contract "
                    "(tenant_id,contract_ref,content_digest,contract_json,created_at) "
                    "VALUES(%s,%s,%s,%s::jsonb,%s) ON CONFLICT DO NOTHING",
                    (tenant_id, contract.contract_ref, contract.content_digest, canonical, occurred_at),
                )
                inserted = cursor.rowcount == 1
                if inserted:
                    self._append_event(
                        cursor, tenant_id=tenant_id, contract=contract, occurred_at=occurred_at,
                    )
                cursor.execute(
                    "SELECT content_digest,contract_json FROM lcse_proof_target_contract "
                    "WHERE tenant_id=%s AND contract_ref=%s",
                    (tenant_id, contract.contract_ref),
                )
                row = cursor.fetchone()
                if row is None:
                    raise RuntimeError("POSTGRES_PROOF_TARGET_CONTRACT_WRITE_READBACK_MISSING")
                stored = self._row_dict(cursor, row)
                stored_payload = self._json_object(stored["contract_json"])
                if (
                    stored["content_digest"] != contract.content_digest
                    or _canonical(stored_payload) != canonical
                ):
                    raise ValueError("POSTGRES_PROOF_TARGET_CONTRACT_IMMUTABLE_CONFLICT")
            connection.commit()
            return inserted
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def get(self, contract_ref: str) -> ProofTargetContract | None:
        if not isinstance(contract_ref, str) or not contract_ref.startswith("proof-target-contract:"):
            raise ValueError("PROOF_TARGET_CONTRACT_REF_INVALID")
        tenant_id = self._tenant_id()
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                self._set_tenant(cursor, tenant_id)
                cursor.execute(
                    "SELECT content_digest,contract_json FROM lcse_proof_target_contract "
                    "WHERE tenant_id=%s AND contract_ref=%s",
                    (tenant_id, contract_ref),
                )
                row = cursor.fetchone()
                if row is None:
                    connection.commit()
                    return None
                stored = self._row_dict(cursor, row)
                payload = self._json_object(stored["contract_json"])
                if len(_canonical(payload).encode("utf-8")) > self.max_contract_bytes:
                    raise ValueError("POSTGRES_PROOF_TARGET_CONTRACT_READBACK_TOO_LARGE")
                contract = self._contract_from_payload(payload)
                if (
                    contract.validate()
                    or contract.contract_ref != contract_ref
                    or contract.content_digest != stored["content_digest"]
                ):
                    raise ValueError("POSTGRES_PROOF_TARGET_CONTRACT_READBACK_BINDING_MISMATCH")
            connection.commit()
            return contract
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def snapshot(self) -> ProofTargetContractStoreSnapshot:
        if not self.verify_integrity():
            raise ValueError("POSTGRES_PROOF_TARGET_CONTRACT_STORE_INTEGRITY_FAILED")
        tenant_id = self._tenant_id()
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                self._set_tenant(cursor, tenant_id)
                cursor.execute(
                    "SELECT contract_json FROM lcse_proof_target_contract "
                    "WHERE tenant_id=%s ORDER BY contract_ref", (tenant_id,),
                )
                contracts = tuple(
                    self._contract_from_payload(self._row_dict(cursor, row)["contract_json"])
                    for row in cursor.fetchall()
                )
            connection.commit()
            return ProofTargetContractStoreSnapshot(
                contracts, digest([asdict(item) for item in contracts]),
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
                    "SELECT contract_ref,content_digest,contract_json FROM lcse_proof_target_contract "
                    "WHERE tenant_id=%s ORDER BY contract_ref", (tenant_id,),
                )
                contracts: dict[str, ProofTargetContract] = {}
                for raw in cursor.fetchall():
                    row = self._row_dict(cursor, raw)
                    payload = self._json_object(row["contract_json"])
                    if len(_canonical(payload).encode("utf-8")) > self.max_contract_bytes:
                        return False
                    contract = self._contract_from_payload(payload)
                    if (
                        contract.validate()
                        or contract.contract_ref != row["contract_ref"]
                        or contract.content_digest != row["content_digest"]
                        or contract.tenant_ref != tenant_id
                    ):
                        return False
                    contracts[contract.contract_ref] = contract
                cursor.execute(
                    "SELECT sequence,contract_ref,action,previous_hash,event_hash,payload_json,occurred_at "
                    "FROM lcse_proof_target_contract_event WHERE tenant_id=%s ORDER BY sequence",
                    (tenant_id,),
                )
                events = [self._row_dict(cursor, row) for row in cursor.fetchall()]
                cursor.execute(
                    "SELECT last_sequence,last_hash FROM lcse_proof_target_contract_event_head "
                    "WHERE tenant_id=%s", (tenant_id,),
                )
                head = cursor.fetchone()
                previous_hash = ""
                seen: set[str] = set()
                for sequence, event in enumerate(events, start=1):
                    payload = self._json_object(event["payload_json"])
                    contract_ref = event["contract_ref"]
                    if (
                        event["sequence"] != sequence
                        or event["previous_hash"] != previous_hash
                        or event["action"] != "TARGET_CONTRACT_STORED"
                        or contract_ref not in contracts or contract_ref in seen
                    ):
                        return False
                    body = {
                        "tenant_id": tenant_id, "sequence": sequence,
                        "contract_ref": contract_ref, "action": event["action"],
                        "previous_hash": event["previous_hash"],
                        "payload": payload, "occurred_at": event["occurred_at"],
                    }
                    event_hash = digest(body)
                    contract = contracts[contract_ref]
                    if (
                        event_hash != event["event_hash"]
                        or payload != {
                            "contract_ref": contract.contract_ref,
                            "content_digest": contract.content_digest,
                            "issuer_ref": contract.issuer_ref,
                        }
                    ):
                        return False
                    seen.add(contract_ref)
                    previous_hash = event_hash
                if set(contracts) != seen:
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
