"""SQLite reference persistence for RuleProtocol lifecycle.

This module is a single-database reference implementation. It provides local
transactional CAS and a tamper-evident event hash chain; it is not a distributed
PostgreSQL/RLS implementation or an external WORM audit service.
"""
from __future__ import annotations

from dataclasses import asdict
from datetime import datetime, timezone
import json
import sqlite3
from pathlib import Path
from typing import Any

from .eag_ps import digest
from .protocol import (ProtocolLifecycle, ProtocolState, transition_protocol, AuthorizationReceipt,
    AuthorizationVerifier, ExecutionReceipt, ExecutionVerifier, ReadbackReceipt, ReadbackVerifier,
    CompensationReceipt, CompensationVerifier)


def _canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def _encode(record: ProtocolLifecycle) -> str:
    return _canonical(asdict(record))


def _decode(payload: str) -> ProtocolLifecycle:
    value = json.loads(payload)
    value["state"] = ProtocolState(value["state"])
    raw_contracts = value.get("readback_contracts", ())
    if not isinstance(raw_contracts, (list, tuple)):
        raise ValueError("PROTOCOL_READBACK_CONTRACTS_INVALID")
    contracts = []
    for item in raw_contracts:
        if not isinstance(item, (list, tuple)) or len(item) not in {5, 6, 7, 8}:
            raise ValueError("PROTOCOL_READBACK_CONTRACTS_INVALID")
        contracts.append(
                        tuple(item[:6]) + (tuple(item[6]), tuple(item[7]))
                        if len(item) == 8 else
                        tuple(item[:6]) + (tuple(item[6]),)
                        if len(item) == 7 else tuple(item)
                    )
    value["readback_contracts"] = tuple(contracts)
    return ProtocolLifecycle(**value)


class SQLiteProtocolStore:
    """Transactional local store with idempotent create and expected-version transitions."""

    def __init__(self, path: str | Path, *,
                 authorization_verifier: AuthorizationVerifier | None = None,
                 execution_verifier: ExecutionVerifier | None = None,
                 readback_verifier: ReadbackVerifier | None = None,
                 compensation_verifier: CompensationVerifier | None = None):
        self.path = str(path)
        self.authorization_verifier = authorization_verifier
        self.execution_verifier = execution_verifier
        self.readback_verifier = readback_verifier
        self.compensation_verifier = compensation_verifier
        if self.path == ":memory:":
            raise ValueError("PROTOCOL_STORE_MEMORY_DATABASE_UNSUPPORTED")
        self.initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=30, isolation_level=None)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys=ON")
        connection.execute("PRAGMA busy_timeout=30000")
        return connection

    def initialize(self) -> None:
        connection = self._connect()
        try:
            connection.execute("PRAGMA journal_mode=WAL")
            connection.execute("PRAGMA synchronous=FULL")
            connection.executescript("""
                CREATE TABLE IF NOT EXISTS lcse_protocol_lifecycle (
                    protocol_id TEXT PRIMARY KEY,
                    version INTEGER NOT NULL CHECK(version >= 1),
                    state TEXT NOT NULL,
                    request_hash TEXT NOT NULL,
                    sir_hash TEXT NOT NULL,
                    idempotency_key TEXT NOT NULL UNIQUE,
                    nonce TEXT NOT NULL UNIQUE,
                    payload_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS lcse_protocol_transition_event (
                    protocol_id TEXT NOT NULL REFERENCES lcse_protocol_lifecycle(protocol_id),
                    version INTEGER NOT NULL CHECK(version >= 1),
                    from_state TEXT,
                    to_state TEXT NOT NULL,
                    previous_hash TEXT NOT NULL,
                    event_hash TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    occurred_at TEXT NOT NULL,
                    PRIMARY KEY(protocol_id, version)
                );
                CREATE INDEX IF NOT EXISTS ix_lcse_protocol_state
                    ON lcse_protocol_lifecycle(state, updated_at);
            """)
        finally:
            connection.close()

    def _append_event(self, connection: sqlite3.Connection, *, protocol_id: str,
                      version: int, from_state: str | None, to_state: str,
                      payload: dict[str, Any], occurred_at: str | None = None) -> None:
        previous = connection.execute(
            "SELECT event_hash FROM lcse_protocol_transition_event "
            "WHERE protocol_id=? ORDER BY version DESC LIMIT 1", (protocol_id,)
        ).fetchone()
        previous_hash = previous["event_hash"] if previous else ""
        occurred_at = occurred_at or datetime.now(timezone.utc).isoformat()
        body = {
            "protocol_id": protocol_id, "version": version, "from_state": from_state,
            "to_state": to_state, "previous_hash": previous_hash,
            "payload": payload, "occurred_at": occurred_at,
        }
        connection.execute(
            "INSERT INTO lcse_protocol_transition_event "
            "(protocol_id,version,from_state,to_state,previous_hash,event_hash,payload_json,occurred_at) "
            "VALUES(?,?,?,?,?,?,?,?)",
            (protocol_id, version, from_state, to_state, previous_hash, digest(body),
             _canonical(payload), occurred_at),
        )

    def create(self, record: ProtocolLifecycle) -> tuple[ProtocolLifecycle, bool]:
        if isinstance(record, ProtocolLifecycle):
            try:
                existing_record = self.get(record.protocol_id)
            except (TypeError, ValueError, KeyError, AttributeError, json.JSONDecodeError, sqlite3.Error):
                raise ValueError("PROTOCOL_STORE_INTEGRITY_FAILED") from None
            if existing_record is not None and not self.verify_audit_chain(record.protocol_id):
                raise ValueError("PROTOCOL_STORE_INTEGRITY_FAILED")
        if (not isinstance(record, ProtocolLifecycle) or record.state is not ProtocolState.DRAFT
            or type(record.version) is not int or record.version != 1):
            raise ValueError("PROTOCOL_INITIAL_RECORD_INVALID")
        if (not all(isinstance(x,str) and x.strip() for x in
            (record.protocol_id,record.request_hash,record.sir_hash,record.idempotency_key,
             record.nonce,record.issued_at,record.expires_at)) or len(record.nonce)<16
            or any(len(x)!=64 or any(ch not in "0123456789abcdef" for ch in x)
                for x in (record.request_hash,record.sir_hash))
            or any((getattr(record,name) for name in
                ("validation_ref","evidence_request_ref","authorization_ref","execution_ref",
                 "readback_ref","compensation_ref","error_code","human_review_ref","reconciliation_ref",
                 "authorization_receipt_digest","readback_receipt_digest","execution_receipt_digest",
                 "compensation_receipt_digest")))):
            raise ValueError("PROTOCOL_INITIAL_BINDING_REQUIRED")
        try:
            issued=datetime.fromisoformat(record.issued_at.replace("Z","+00:00"))
            expiry=datetime.fromisoformat(record.expires_at.replace("Z","+00:00"))
            if issued.tzinfo is None or expiry.tzinfo is None or expiry<=issued:
                raise ValueError
        except (ValueError,TypeError,AttributeError):
            raise ValueError("PROTOCOL_INITIAL_TIME_WINDOW_INVALID") from None
        now = datetime.now(timezone.utc).isoformat()
        connection = self._connect()
        try:
            connection.execute("BEGIN IMMEDIATE")
            matches = connection.execute(
                "SELECT * FROM lcse_protocol_lifecycle "
                "WHERE protocol_id=? OR idempotency_key=? OR nonce=?",
                (record.protocol_id, record.idempotency_key, record.nonce),
            ).fetchall()
            if matches:
                if (len(matches) == 1 and matches[0]["protocol_id"] == record.protocol_id
                    and matches[0]["request_hash"] == record.request_hash
                    and matches[0]["sir_hash"] == record.sir_hash
                    and matches[0]["idempotency_key"] == record.idempotency_key
                    and matches[0]["nonce"] == record.nonce):
                    if not self.verify_audit_chain(record.protocol_id):
                        raise ValueError("PROTOCOL_STORE_INTEGRITY_FAILED")
                    connection.rollback()
                    return _decode(matches[0]["payload_json"]), False
                raise ValueError("PROTOCOL_IDEMPOTENCY_OR_NONCE_CONFLICT")
            connection.execute(
                "INSERT INTO lcse_protocol_lifecycle "
                "(protocol_id,version,state,request_hash,sir_hash,idempotency_key,nonce,payload_json,created_at,updated_at) "
                "VALUES(?,?,?,?,?,?,?,?,?,?)",
                (record.protocol_id, record.version, record.state.value, record.request_hash,
                 record.sir_hash, record.idempotency_key, record.nonce, _encode(record), now, now),
            )
            self._append_event(connection, protocol_id=record.protocol_id, version=1,
                from_state=None, to_state=record.state.value,
                payload={"request_hash": record.request_hash, "sir_hash": record.sir_hash,
                         "idempotency_key": record.idempotency_key, "nonce_digest": digest(record.nonce)})
            connection.commit()
            return record, True
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def get(self, protocol_id: str) -> ProtocolLifecycle | None:
        connection = self._connect()
        try:
            row = connection.execute(
                "SELECT payload_json FROM lcse_protocol_lifecycle WHERE protocol_id=?", (protocol_id,)
            ).fetchone()
        finally:
            connection.close()
        if row is None:
            return None
        if not self.verify_audit_chain(protocol_id):
            raise ValueError("PROTOCOL_STORE_INTEGRITY_FAILED")
        return _decode(row["payload_json"])

    def transition(self, protocol_id: str, next_state: ProtocolState, *,
                   expected_version: int, **transition_args: Any) -> ProtocolLifecycle:
        if not self.verify_audit_chain(protocol_id):
            raise ValueError("PROTOCOL_STORE_INTEGRITY_FAILED")
        if type(expected_version) is not int or expected_version < 1:
            raise ValueError("PROTOCOL_EXPECTED_VERSION_INVALID")
        connection = self._connect()
        try:
            connection.execute("BEGIN IMMEDIATE")
            row = connection.execute(
                "SELECT payload_json,version,state FROM lcse_protocol_lifecycle WHERE protocol_id=?",
                (protocol_id,),
            ).fetchone()
            if row is None:
                raise KeyError(protocol_id)
            if row["version"] != expected_version:
                raise ValueError("PROTOCOL_STALE_VERSION")
            current = _decode(row["payload_json"])
            args = dict(transition_args)
            args.setdefault("authorization_verifier", self.authorization_verifier)
            args.setdefault("execution_verifier", self.execution_verifier)
            args.setdefault("readback_verifier", self.readback_verifier)
            args.setdefault("compensation_verifier", self.compensation_verifier)
            updated = transition_protocol(
                current, next_state, expected_version=expected_version, **args,
            )
            now = datetime.now(timezone.utc).isoformat()
            cursor = connection.execute(
                "UPDATE lcse_protocol_lifecycle SET version=?,state=?,payload_json=?,updated_at=? "
                "WHERE protocol_id=? AND version=?",
                (updated.version, updated.state.value, _encode(updated), now, protocol_id, expected_version),
            )
            if cursor.rowcount != 1:
                raise ValueError("PROTOCOL_STALE_VERSION")
            event_payload = {k: v for k, v in asdict(updated).items()
                             if k not in {"protocol_id", "state", "version"}}
            receipt_fields = {
                "authorization_receipt": ("authorization_receipt_digest", "authorization_ref", "receipt_id"),
                "execution_receipt": ("execution_receipt_digest", "execution_ref", "execution_ref"),
                "readback_receipt": ("readback_receipt_digest", "readback_ref", "receipt_id"),
                "compensation_receipt": ("compensation_receipt_digest", "compensation_ref", "compensation_ref"),
            }
            receipt_evidence = {}
            for key in receipt_fields:
                receipt = args.get(key)
                if receipt is not None:
                    receipt_evidence[key] = asdict(receipt)
            if receipt_evidence:
                event_payload["receipt_evidence"] = receipt_evidence
            event_time = args.get("now")
            occurred_at = event_time.isoformat() if isinstance(event_time, datetime) else None
            self._append_event(connection, protocol_id=protocol_id, version=updated.version,
                from_state=current.state.value, to_state=updated.state.value, payload=event_payload,
                occurred_at=occurred_at)
            connection.commit()
            return updated
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def events(self, protocol_id: str) -> tuple[dict[str, Any], ...]:
        connection = self._connect()
        try:
            rows = connection.execute(
                "SELECT version,from_state,to_state,previous_hash,event_hash,payload_json,occurred_at "
                "FROM lcse_protocol_transition_event WHERE protocol_id=? ORDER BY version",
                (protocol_id,),
            ).fetchall()
        finally:
            connection.close()
        return tuple({**dict(row), "payload": json.loads(row["payload_json"])} for row in rows)

    def _verify_audit_chain(self, protocol_id: str) -> bool:
        events = self.events(protocol_id)
        if not events:
            return False
        connection = self._connect()
        try:
            row = connection.execute(
                "SELECT protocol_id,version,state,request_hash,sir_hash,idempotency_key,nonce,payload_json "
                "FROM lcse_protocol_lifecycle WHERE protocol_id=?", (protocol_id,)
            ).fetchone()
        finally:
            connection.close()
        if row is None:
            return False
        try:
            current = _decode(row["payload_json"])
            if (current.protocol_id != row["protocol_id"] or current.version != row["version"]
                or current.state.value != row["state"] or current.request_hash != row["request_hash"]
                or current.sir_hash != row["sir_hash"] or current.idempotency_key != row["idempotency_key"]
                or current.nonce != row["nonce"]):
                return False
            if current.version != len(events) or current.state.value != events[-1]["to_state"]:
                return False
            first = events[0]
            first_payload = first["payload"]
            if (first["version"] != 1 or first["from_state"] is not None
                or first["to_state"] != ProtocolState.DRAFT.value
                or first_payload.get("request_hash") != current.request_hash
                or first_payload.get("sir_hash") != current.sir_hash
                or first_payload.get("idempotency_key") != current.idempotency_key
                or first_payload.get("nonce_digest") != digest(current.nonce)):
                return False
            previous_hash = ""
            previous_state = None
            for expected_version, event in enumerate(events, start=1):
                if event["version"] != expected_version or event["previous_hash"] != previous_hash:
                    return False
                if expected_version > 1 and event["from_state"] != previous_state:
                    return False
                body = {
                    "protocol_id": protocol_id, "version": event["version"],
                    "from_state": event["from_state"], "to_state": event["to_state"],
                    "previous_hash": event["previous_hash"], "payload": event["payload"],
                    "occurred_at": event["occurred_at"],
                }
                if digest(body) != event["event_hash"]:
                    return False
                previous_hash = event["event_hash"]
                previous_state = event["to_state"]
            receipt_fields = {
                "authorization_receipt": ("authorization_receipt_digest", "authorization_ref", "receipt_id"),
                "execution_receipt": ("execution_receipt_digest", "execution_ref", "execution_ref"),
                "readback_receipt": ("readback_receipt_digest", "readback_ref", "receipt_id"),
                "compensation_receipt": ("compensation_receipt_digest", "compensation_ref", "compensation_ref"),
            }
            receipt_types = {
                "authorization_receipt": AuthorizationReceipt,
                "execution_receipt": ExecutionReceipt,
                "readback_receipt": ReadbackReceipt,
                "compensation_receipt": CompensationReceipt,
            }
            verifiers = {
                "authorization_receipt": self.authorization_verifier,
                "execution_receipt": self.execution_verifier,
                "readback_receipt": self.readback_verifier,
                "compensation_receipt": self.compensation_verifier,
            }
            for event in events:
                payload = event["payload"]
                receipts = payload.get("receipt_evidence", {})
                if not isinstance(receipts, dict):
                    return False
                for key, raw in receipts.items():
                    if key not in receipt_fields or not isinstance(raw, dict):
                        return False
                    digest_field, ref_field, receipt_ref_field = receipt_fields[key]
                    if digest(raw) != payload.get(digest_field) or raw.get(receipt_ref_field) != payload.get(ref_field):
                        return False
                    verifier = verifiers[key]
                    if verifier is None:
                        return False
                    receipt_data = dict(raw)
                    if key == "authorization_receipt":
                        receipt_data["capability_refs"] = tuple(receipt_data.get("capability_refs", ()))
                    receipt = receipt_types[key](**receipt_data)
                    record_fields = {k: v for k, v in payload.items() if k != "receipt_evidence"}
                    record_fields.update(protocol_id=protocol_id,
                        state=ProtocolState(event["from_state"]), version=event["version"])
                    raw_contracts = record_fields.get("readback_contracts", ())
                    if not isinstance(raw_contracts, (list, tuple)):
                        return False
                    normalized_contracts = tuple(
                        (tuple(item[:6]) + (tuple(item[6]), tuple(item[7]))) if len(item) == 8 else
                        (tuple(item[:6]) + (tuple(item[6]),)) if len(item) == 7 else tuple(item)
                        for item in raw_contracts
                        if isinstance(item, (list, tuple)) and len(item) in {5, 6, 7, 8}
                    )
                    if len(normalized_contracts) != len(raw_contracts):
                        return False
                    record_fields["readback_contracts"] = normalized_contracts
                    prior_record = ProtocolLifecycle(**record_fields)
                    event_time = datetime.fromisoformat(event["occurred_at"].replace("Z", "+00:00"))
                    if key == "execution_receipt":
                        if not verifier.verify(receipt, prior_record,
                            expected_execution_ref=receipt.execution_ref, now=event_time):
                            return False
                    elif not verifier.verify(receipt, prior_record, now=event_time):
                        return False
            if current.version > 1:
                expected_payload = {k: v for k, v in asdict(current).items()
                    if k not in {"protocol_id", "state", "version"}}
                last_payload = dict(events[-1]["payload"])
                last_payload.pop("receipt_evidence", None)
                if _canonical(expected_payload) != _canonical(last_payload):
                    return False
            return True
        except (TypeError, ValueError, KeyError, AttributeError):
            return False

    def verify_audit_chain(self, protocol_id: str) -> bool:
        try:
            return self._verify_audit_chain(protocol_id)
        except (TypeError, ValueError, KeyError, AttributeError, IndexError,
                json.JSONDecodeError, sqlite3.Error, RecursionError):
            return False
