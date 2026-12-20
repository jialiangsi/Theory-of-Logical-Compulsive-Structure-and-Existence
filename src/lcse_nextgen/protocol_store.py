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
from .protocol import ProtocolLifecycle, ProtocolState, transition_protocol


def _canonical(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def _encode(record: ProtocolLifecycle) -> str:
    return _canonical(asdict(record))


def _decode(payload: str) -> ProtocolLifecycle:
    value = json.loads(payload)
    value["state"] = ProtocolState(value["state"])
    return ProtocolLifecycle(**value)


class SQLiteProtocolStore:
    """Transactional local store with idempotent create and expected-version transitions."""

    def __init__(self, path: str | Path):
        self.path = str(path)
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
                      payload: dict[str, Any]) -> None:
        previous = connection.execute(
            "SELECT event_hash FROM lcse_protocol_transition_event "
            "WHERE protocol_id=? ORDER BY version DESC LIMIT 1", (protocol_id,)
        ).fetchone()
        previous_hash = previous["event_hash"] if previous else ""
        occurred_at = datetime.now(timezone.utc).isoformat()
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
        if not isinstance(record, ProtocolLifecycle) or record.state is not ProtocolState.DRAFT or record.version != 1:
            raise ValueError("PROTOCOL_INITIAL_RECORD_INVALID")
        if not all((record.protocol_id, record.request_hash, record.sir_hash,
                    record.idempotency_key, record.nonce, record.issued_at, record.expires_at)):
            raise ValueError("PROTOCOL_INITIAL_BINDING_REQUIRED")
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
        return _decode(row["payload_json"]) if row else None

    def transition(self, protocol_id: str, next_state: ProtocolState, *,
                   expected_version: int, **transition_args: Any) -> ProtocolLifecycle:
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
            updated = transition_protocol(current, next_state,
                expected_version=expected_version, **transition_args)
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
            self._append_event(connection, protocol_id=protocol_id, version=updated.version,
                from_state=current.state.value, to_state=updated.state.value, payload=event_payload)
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

    def verify_audit_chain(self, protocol_id: str) -> bool:
        events = self.events(protocol_id)
        if not events:
            return False
        current = self.get(protocol_id)
        if current is None or current.version != len(events) or current.state.value != events[-1]["to_state"]:
            return False
        if events[0]["from_state"] is not None or events[0]["to_state"] != ProtocolState.DRAFT.value:
            return False
        previous_hash = ""
        for expected_version, event in enumerate(events, start=1):
            if event["version"] != expected_version or event["previous_hash"] != previous_hash:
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
        return True
