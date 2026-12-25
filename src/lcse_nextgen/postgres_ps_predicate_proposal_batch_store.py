"""Tenant-isolated immutable PostgreSQL store for EAG-PS predicate proposal batches."""
from __future__ import annotations

from datetime import datetime, timezone
import json
import re
from typing import Any, Callable, Mapping

from .eag_ps import digest
from .eag_ps_discovery import (
    MAX_PREDICATE_PROPOSAL_BATCH_BYTES,
    EAGPSAnchorV1,
    PredicateCardBatchV1,
    PredicateCardV1,
    PredicateProposalV1,
)
from .postgres_schema import verify_named_check_constraints, verify_tenant_rls_schema


def _canonical(value: Any) -> str:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False,
    )


def _aware_text(value: datetime | None) -> str:
    value = value or datetime.now(timezone.utc)
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("POSTGRES_PS_PREDICATE_PROPOSAL_NOW_MUST_BE_AWARE")
    return value.astimezone(timezone.utc).isoformat()


class PostgresPSPredicateProposalBatchStore:
    """Append-only tenant-scoped proposal batch store with content and event-chain checks."""

    def __init__(
        self,
        connection_factory: Callable[[], Any] | None = None,
        *,
        dsn: str | None = None,
        tenant_context: Callable[[], str],
        verify_on_startup: bool = True,
        max_batch_bytes: int = MAX_PREDICATE_PROPOSAL_BATCH_BYTES,
    ):
        if connection_factory is not None and dsn is not None:
            raise ValueError("POSTGRES_PS_PREDICATE_PROPOSAL_CONNECTION_AMBIGUOUS")
        if connection_factory is None:
            if not isinstance(dsn, str) or not dsn.strip():
                raise ValueError("POSTGRES_PS_PREDICATE_PROPOSAL_CONNECTION_REQUIRED")
            try:
                import psycopg
            except ImportError:
                raise RuntimeError("PSYCOPG3_OPTIONAL_DEPENDENCY_REQUIRED") from None
            connection_factory = lambda: psycopg.connect(dsn)
        elif not callable(connection_factory):
            raise ValueError("POSTGRES_PS_PREDICATE_PROPOSAL_CONNECTION_FACTORY_INVALID")
        if not callable(tenant_context):
            raise ValueError("POSTGRES_PS_PREDICATE_PROPOSAL_TENANT_CONTEXT_REQUIRED")
        if type(verify_on_startup) is not bool:
            raise ValueError("POSTGRES_PS_PREDICATE_PROPOSAL_STARTUP_FLAG_INVALID")
        if (
            type(max_batch_bytes) is not int
            or not 1024 <= max_batch_bytes <= MAX_PREDICATE_PROPOSAL_BATCH_BYTES
        ):
            raise ValueError("POSTGRES_PS_PREDICATE_PROPOSAL_SIZE_LIMIT_INVALID")
        self.connection_factory = connection_factory
        self.tenant_context = tenant_context
        self.max_batch_bytes = max_batch_bytes
        if not self.verify_schema():
            raise RuntimeError("POSTGRES_PS_PREDICATE_PROPOSAL_SCHEMA_NOT_READY")
        if verify_on_startup and not self.verify_integrity():
            raise RuntimeError("POSTGRES_PS_PREDICATE_PROPOSAL_INTEGRITY_FAILED")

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
            raise ValueError("POSTGRES_PS_PREDICATE_PROPOSAL_TENANT_CONTEXT_INVALID")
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
            raise ValueError("POSTGRES_PS_PREDICATE_PROPOSAL_JSON_INVALID")
        return dict(parsed)

    @staticmethod
    def _batch_payload(batch: PredicateCardBatchV1) -> dict[str, Any]:
        return batch.body() | {"batch_digest": batch.batch_digest}

    @classmethod
    def _batch_from_payload(cls, value: Any) -> PredicateCardBatchV1:
        payload = cls._json_object(value)
        expected_digest = payload.pop("batch_digest", None)
        raw_anchor = payload.pop("anchor", None)
        if not isinstance(raw_anchor, Mapping):
            raise ValueError("POSTGRES_PS_PREDICATE_PROPOSAL_ANCHOR_INVALID")
        anchor_payload = dict(raw_anchor)
        for field in ("positive_evidence_refs", "negative_evidence_refs", "norm_refs"):
            anchor_payload[field] = tuple(anchor_payload.get(field, ()))
        anchor = EAGPSAnchorV1(**anchor_payload)
        raw_cards = payload.get("cards")
        if not isinstance(raw_cards, list):
            raise ValueError("POSTGRES_PS_PREDICATE_PROPOSAL_CARDS_INVALID")
        cards = []
        for raw in raw_cards:
            if not isinstance(raw, Mapping):
                raise ValueError("POSTGRES_PS_PREDICATE_PROPOSAL_CARD_INVALID")
            card_payload = dict(raw)
            card_digest = card_payload.pop("card_digest", None)
            proposal_payload = card_payload.pop("proposal", None)
            if not isinstance(proposal_payload, Mapping):
                raise ValueError("POSTGRES_PS_PREDICATE_PROPOSAL_SOURCE_INVALID")
            proposal_data = dict(proposal_payload)
            proposal_data["evidence_refs"] = tuple(proposal_data.get("evidence_refs", ()))
            proposal_data["counterexample_refs"] = tuple(proposal_data.get("counterexample_refs", ()))
            proposal = PredicateProposalV1(**proposal_data)
            card_payload["evidence_refs"] = tuple(card_payload.get("evidence_refs", ()))
            card_payload["counterexample_refs"] = tuple(card_payload.get("counterexample_refs", ()))
            cards.append(PredicateCardV1(
                **card_payload, proposal=proposal, card_digest=card_digest,
            ))
        payload["cards"] = tuple(cards)
        batch = PredicateCardBatchV1(**payload, anchor=anchor, batch_digest=expected_digest)
        if batch.validate():
            raise ValueError("POSTGRES_PS_PREDICATE_PROPOSAL_CONTENT_ADDRESS_MISMATCH")
        return batch

    def verify_schema(self) -> bool:
        return (
            verify_tenant_rls_schema(self.connection_factory, {
                "lcse_ps_predicate_proposal_batch": "lcse_ps_predicate_proposal_batch_tenant_policy",
                "lcse_ps_predicate_proposal_batch_event_head": "lcse_ps_predicate_proposal_batch_event_head_tenant_policy",
                "lcse_ps_predicate_proposal_batch_event": "lcse_ps_predicate_proposal_batch_event_tenant_policy",
            })
            and verify_named_check_constraints(
                self.connection_factory,
                "lcse_ps_predicate_proposal_batch",
                {
                    "lcse_ps_predicate_proposal_batch_payload_check": (
                        "batch_json", "batch_digest", "anchor_digest",
                        "scope_ref", "universe_digest", "tenant_ref",
                    ),
                },
            )
        )

    def _append_event(
        self, cursor, *, tenant_id: str,
        batch: PredicateCardBatchV1, occurred_at: str,
    ) -> None:
        cursor.execute(
            "INSERT INTO lcse_ps_predicate_proposal_batch_event_head"
            "(tenant_id,last_sequence,last_hash) VALUES(%s,0,'') "
            "ON CONFLICT(tenant_id) DO NOTHING",
            (tenant_id,),
        )
        cursor.execute(
            "SELECT last_sequence,last_hash FROM lcse_ps_predicate_proposal_batch_event_head "
            "WHERE tenant_id=%s FOR UPDATE",
            (tenant_id,),
        )
        head = self._row_dict(cursor, cursor.fetchone())
        sequence = head["last_sequence"] + 1
        previous_hash = head["last_hash"]
        payload = {
            "batch_digest": batch.batch_digest,
            "anchor_digest": batch.anchor_digest,
            "scope_ref": batch.scope_ref,
            "universe_digest": batch.universe_digest,
        }
        body = {
            "tenant_id": tenant_id, "sequence": sequence,
            "batch_digest": batch.batch_digest,
            "action": "P_ID_PREDICATE_PROPOSAL_BATCH_STORED",
            "previous_hash": previous_hash, "payload": payload,
            "occurred_at": occurred_at,
        }
        event_hash = digest(body)
        cursor.execute(
            "INSERT INTO lcse_ps_predicate_proposal_batch_event "
            "(tenant_id,sequence,batch_digest,action,previous_hash,event_hash,payload_json,occurred_at) "
            "VALUES(%s,%s,%s,'P_ID_PREDICATE_PROPOSAL_BATCH_STORED',%s,%s,%s::jsonb,%s)",
            (tenant_id, sequence, batch.batch_digest, previous_hash,
             event_hash, _canonical(payload), occurred_at),
        )
        cursor.execute(
            "UPDATE lcse_ps_predicate_proposal_batch_event_head "
            "SET last_sequence=%s,last_hash=%s WHERE tenant_id=%s",
            (sequence, event_hash, tenant_id),
        )

    def put(self, batch: PredicateCardBatchV1, *, now: datetime | None = None) -> bool:
        if not isinstance(batch, PredicateCardBatchV1) or batch.validate():
            raise ValueError("POSTGRES_PS_PREDICATE_PROPOSAL_INPUT_INVALID")
        tenant_id = self._tenant_id()
        if batch.tenant_ref != tenant_id:
            raise ValueError("POSTGRES_PS_PREDICATE_PROPOSAL_TENANT_BINDING_MISMATCH")
        payload = self._batch_payload(batch)
        canonical = _canonical(payload)
        if len(canonical.encode("utf-8")) > self.max_batch_bytes:
            raise ValueError("POSTGRES_PS_PREDICATE_PROPOSAL_PAYLOAD_TOO_LARGE")
        occurred_at = _aware_text(now)
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                self._set_tenant(cursor, tenant_id)
                cursor.execute(
                    "SELECT pg_advisory_xact_lock(hashtextextended(%s,0))",
                    (tenant_id + ":ps-predicate-proposal-batch:" + batch.batch_digest,),
                )
                cursor.execute(
                    "INSERT INTO lcse_ps_predicate_proposal_batch "
                    "(tenant_id,batch_digest,anchor_digest,scope_ref,universe_digest,batch_json,created_at) "
                    "VALUES(%s,%s,%s,%s,%s,%s::jsonb,%s) ON CONFLICT DO NOTHING",
                    (tenant_id, batch.batch_digest, batch.anchor_digest, batch.scope_ref,
                     batch.universe_digest, canonical, occurred_at),
                )
                inserted = cursor.rowcount == 1
                if inserted:
                    self._append_event(
                        cursor, tenant_id=tenant_id, batch=batch, occurred_at=occurred_at,
                    )
                cursor.execute(
                    "SELECT anchor_digest,scope_ref,universe_digest,batch_json "
                    "FROM lcse_ps_predicate_proposal_batch "
                    "WHERE tenant_id=%s AND batch_digest=%s",
                    (tenant_id, batch.batch_digest),
                )
                row = cursor.fetchone()
                if row is None:
                    raise RuntimeError("POSTGRES_PS_PREDICATE_PROPOSAL_WRITE_READBACK_MISSING")
                stored = self._row_dict(cursor, row)
                if (
                    stored["anchor_digest"] != batch.anchor_digest
                    or stored["scope_ref"] != batch.scope_ref
                    or stored["universe_digest"] != batch.universe_digest
                    or _canonical(self._json_object(stored["batch_json"])) != canonical
                ):
                    raise ValueError("POSTGRES_PS_PREDICATE_PROPOSAL_IMMUTABLE_CONFLICT")
            connection.commit()
            return inserted
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def get_by_digest(self, batch_digest: str) -> PredicateCardBatchV1 | None:
        if not isinstance(batch_digest, str) or not re.fullmatch(r"[0-9a-f]{64}", batch_digest):
            raise ValueError("POSTGRES_PS_PREDICATE_PROPOSAL_DIGEST_INVALID")
        tenant_id = self._tenant_id()
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                self._set_tenant(cursor, tenant_id)
                cursor.execute(
                    "SELECT anchor_digest,scope_ref,universe_digest,batch_json "
                    "FROM lcse_ps_predicate_proposal_batch "
                    "WHERE tenant_id=%s AND batch_digest=%s",
                    (tenant_id, batch_digest),
                )
                row = cursor.fetchone()
                if row is None:
                    return None
                stored = self._row_dict(cursor, row)
                batch = self._batch_from_payload(stored["batch_json"])
                if (
                    batch.batch_digest != batch_digest
                    or batch.tenant_ref != tenant_id
                    or batch.anchor_digest != stored["anchor_digest"]
                    or batch.scope_ref != stored["scope_ref"]
                    or batch.universe_digest != stored["universe_digest"]
                ):
                    raise ValueError("POSTGRES_PS_PREDICATE_PROPOSAL_READBACK_BINDING_MISMATCH")
                return batch
        finally:
            connection.close()

    def get_for_anchor(
        self, anchor_digest: str, *, scope_ref: str, universe_digest: str,
    ) -> PredicateCardBatchV1 | None:
        if (
            not isinstance(anchor_digest, str) or not re.fullmatch(r"[0-9a-f]{64}", anchor_digest)
            or not isinstance(universe_digest, str) or not re.fullmatch(r"[0-9a-f]{64}", universe_digest)
            or not isinstance(scope_ref, str) or not scope_ref
        ):
            raise ValueError("POSTGRES_PS_PREDICATE_PROPOSAL_ANCHOR_LOOKUP_INVALID")
        tenant_id = self._tenant_id()
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                self._set_tenant(cursor, tenant_id)
                cursor.execute(
                    "SELECT batch_digest FROM lcse_ps_predicate_proposal_batch "
                    "WHERE tenant_id=%s AND anchor_digest=%s AND scope_ref=%s AND universe_digest=%s "
                    "ORDER BY created_at,batch_digest LIMIT 2",
                    (tenant_id, anchor_digest, scope_ref, universe_digest),
                )
                rows = cursor.fetchall()
                if not rows:
                    return None
                if len(rows) > 1:
                    raise ValueError("POSTGRES_PS_PREDICATE_PROPOSAL_ANCHOR_AMBIGUOUS")
                value = self._row_dict(cursor, rows[0])["batch_digest"]
            return self.get_by_digest(value)
        finally:
            connection.close()

    def list_for_anchor(
        self, anchor_digest: str, *, scope_ref: str, universe_digest: str,
        limit: int = 32,
    ) -> tuple[PredicateCardBatchV1, ...]:
        if (
            not isinstance(anchor_digest, str) or not re.fullmatch(r"[0-9a-f]{64}", anchor_digest)
            or not isinstance(universe_digest, str) or not re.fullmatch(r"[0-9a-f]{64}", universe_digest)
            or not isinstance(scope_ref, str) or not scope_ref
            or type(limit) is not int or not 1 <= limit <= 64
        ):
            raise ValueError("POSTGRES_PS_PREDICATE_PROPOSAL_ANCHOR_LOOKUP_INVALID")
        tenant_id = self._tenant_id()
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                self._set_tenant(cursor, tenant_id)
                cursor.execute(
                    "SELECT batch_digest,anchor_digest,scope_ref,universe_digest,batch_json "
                    "FROM lcse_ps_predicate_proposal_batch "
                    "WHERE tenant_id=%s AND anchor_digest=%s AND scope_ref=%s AND universe_digest=%s "
                    "ORDER BY created_at DESC,batch_digest DESC LIMIT %s",
                    (tenant_id, anchor_digest, scope_ref, universe_digest, limit),
                )
                rows = cursor.fetchall()
                batches = []
                for row in rows:
                    stored = self._row_dict(cursor, row)
                    batch = self._batch_from_payload(stored["batch_json"])
                    if (
                        batch.batch_digest != stored["batch_digest"]
                        or batch.tenant_ref != tenant_id
                        or batch.anchor_digest != stored["anchor_digest"]
                        or batch.scope_ref != stored["scope_ref"]
                        or batch.universe_digest != stored["universe_digest"]
                    ):
                        raise ValueError("POSTGRES_PS_PREDICATE_PROPOSAL_READBACK_BINDING_MISMATCH")
                    batches.append(batch)
                return tuple(batches)
        finally:
            connection.close()

    def verify_integrity(self) -> bool:
        tenant_id = self._tenant_id()
        connection = self._connect()
        try:
            with connection.cursor() as cursor:
                self._set_tenant(cursor, tenant_id)
                cursor.execute(
                    "SELECT batch_digest,anchor_digest,scope_ref,universe_digest,batch_json "
                    "FROM lcse_ps_predicate_proposal_batch WHERE tenant_id=%s ORDER BY batch_digest",
                    (tenant_id,),
                )
                stored_batches = {}
                for row in cursor.fetchall():
                    item = self._row_dict(cursor, row)
                    try:
                        batch = self._batch_from_payload(item["batch_json"])
                    except (TypeError, ValueError, KeyError, json.JSONDecodeError):
                        return False
                    if (
                        batch.tenant_ref != tenant_id
                        or batch.batch_digest != item["batch_digest"]
                        or batch.anchor_digest != item["anchor_digest"]
                        or batch.scope_ref != item["scope_ref"]
                        or batch.universe_digest != item["universe_digest"]
                    ):
                        return False
                    stored_batches[batch.batch_digest] = batch

                cursor.execute(
                    "SELECT last_sequence,last_hash FROM lcse_ps_predicate_proposal_batch_event_head "
                    "WHERE tenant_id=%s",
                    (tenant_id,),
                )
                head_row = cursor.fetchone()
                head = self._row_dict(cursor, head_row) if head_row is not None else {
                    "last_sequence": 0, "last_hash": "",
                }
                cursor.execute(
                    "SELECT sequence,batch_digest,action,previous_hash,event_hash,payload_json,occurred_at "
                    "FROM lcse_ps_predicate_proposal_batch_event "
                    "WHERE tenant_id=%s ORDER BY sequence",
                    (tenant_id,),
                )
                events = [self._row_dict(cursor, row) for row in cursor.fetchall()]
                previous_hash = ""
                seen = set()
                for expected_sequence, event in enumerate(events, start=1):
                    if (
                        event["sequence"] != expected_sequence
                        or event["previous_hash"] != previous_hash
                        or event["action"] != "P_ID_PREDICATE_PROPOSAL_BATCH_STORED"
                        or event["batch_digest"] not in stored_batches
                        or event["batch_digest"] in seen
                    ):
                        return False
                    try:
                        payload = self._json_object(event["payload_json"])
                    except (TypeError, ValueError, json.JSONDecodeError):
                        return False
                    batch = stored_batches[event["batch_digest"]]
                    expected_payload = {
                        "batch_digest": batch.batch_digest,
                        "anchor_digest": batch.anchor_digest,
                        "scope_ref": batch.scope_ref,
                        "universe_digest": batch.universe_digest,
                    }
                    if payload != expected_payload:
                        return False
                    body = {
                        "tenant_id": tenant_id, "sequence": expected_sequence,
                        "batch_digest": event["batch_digest"],
                        "action": event["action"],
                        "previous_hash": previous_hash,
                        "payload": payload, "occurred_at": event["occurred_at"],
                    }
                    expected_hash = digest(body)
                    if event["event_hash"] != expected_hash:
                        return False
                    previous_hash = expected_hash
                    seen.add(event["batch_digest"])
                return (
                    len(events) == len(stored_batches)
                    and head["last_sequence"] == len(events)
                    and head["last_hash"] == previous_hash
                )
        finally:
            connection.close()
