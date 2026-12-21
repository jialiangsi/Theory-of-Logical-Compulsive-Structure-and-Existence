"""Append-only SQLite persistence adapter for attested L0-L4 rules."""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
import json
import sqlite3
from pathlib import Path
from typing import Any

from .eag_ps import digest
from .model import CheckStatus
from .rules import (
    HMACRuleAuthorityVerifier, RuleAuthorityVerifier, RuleConflictChecker,
    RuleLevel, RuleRecord, RulePublicationReceipt, RuleRegistry,
    RuleRefinementChecker, RuleResolution, RuleStatus, _canonical, _rule_body,
    _aware, rule_record_digest,
)


def _rule_from_json(raw: str) -> RuleRecord:
    value = json.loads(raw)
    value["rule_level"] = RuleLevel(value["rule_level"])
    value["status"] = RuleStatus(value["status"])
    from .rules import RuleConflictPolicy
    value["conflict_policy"] = RuleConflictPolicy(value["conflict_policy"])
    value["modification_permissions"] = tuple(RuleLevel(x) for x in value.get("modification_permissions", ()))
    value["evidence_requirements"] = tuple(value.get("evidence_requirements", ()))
    return RuleRecord(**value)


def _receipt_from_json(raw: str) -> RulePublicationReceipt:
    return RulePublicationReceipt(**json.loads(raw))


def _integrity_time(receipt: RulePublicationReceipt) -> datetime:
    issued = _aware(receipt.issued_at)
    expires = _aware(receipt.expires_at)
    return issued + min(timedelta(seconds=1), (expires-issued)/2)


@dataclass(frozen=True)
class RuleStoreSnapshot:
    rules: tuple[RuleRecord, ...]
    snapshot_digest: str
    created_at: str
    publication_receipts: tuple[RulePublicationReceipt, ...] = ()
    tenant_ref: str = ""

    def body(self) -> dict:
        body = {
            "rules": [_rule_body(rule) for rule in self.rules],
            "publication_receipts": [asdict(receipt) for receipt in self.publication_receipts],
        }
        if self.tenant_ref:
            body["tenant_ref"] = self.tenant_ref
        return body

    def validate(self) -> tuple[str, ...]:
        issues = []
        if not isinstance(self.rules, tuple) or any(not isinstance(x, RuleRecord) for x in self.rules):
            issues.append("RULE_STORE_SNAPSHOT_RULES_INVALID")
        if (
            not isinstance(self.rules, tuple)
            or not isinstance(self.publication_receipts, tuple)
            or any(not isinstance(x, RulePublicationReceipt) for x in self.publication_receipts)
            or len(self.rules) != len(self.publication_receipts)
        ):
            issues.append("RULE_STORE_SNAPSHOT_RECEIPTS_INVALID")
        else:
            rule_keys = {(x.rule_id, x.version): x for x in self.rules}
            receipt_keys = {(x.rule_id, x.rule_version): x for x in self.publication_receipts}
            if len(rule_keys) != len(self.rules) or len(receipt_keys) != len(self.publication_receipts):
                issues.append("RULE_STORE_SNAPSHOT_DUPLICATE_ARTIFACTS")
            if set(rule_keys) != set(receipt_keys):
                issues.append("RULE_STORE_SNAPSHOT_RECEIPT_BINDING_INVALID")
            for key, rule in rule_keys.items():
                receipt = receipt_keys.get(key)
                expected_action = {
                    RuleStatus.ACTIVE: "PUBLISH",
                    RuleStatus.EXPIRED: "PUBLISH",
                    RuleStatus.SUSPENDED: "SUSPEND",
                    RuleStatus.REVOKED: "REVOKE",
                }.get(rule.status)
                if receipt is None or (
                    receipt.rule_digest != rule_record_digest(rule)
                    or receipt.action not in {"PUBLISH", "SUSPEND", "REVOKE"}
                    or receipt.action != expected_action
                ):
                    issues.append("RULE_STORE_SNAPSHOT_RECEIPT_BINDING_INVALID")
        if self.tenant_ref and (
            not isinstance(self.tenant_ref, str) or not self.tenant_ref.startswith("tenant:")
            or any(ch.isspace() or ord(ch) < 32 for ch in self.tenant_ref)
        ):
            issues.append("RULE_STORE_SNAPSHOT_TENANT_REF_INVALID")
        try:
            if digest(self.body()) != self.snapshot_digest:
                issues.append("RULE_STORE_SNAPSHOT_DIGEST_MISMATCH")
        except (TypeError, ValueError):
            issues.append("RULE_STORE_SNAPSHOT_NOT_CANONICAL")
        return tuple(sorted(set(issues)))


class SQLiteRuleStore:
    """Local transactional rule ledger; not a distributed production database."""

    def __init__(self, path: str | Path, *, authority_verifier: RuleAuthorityVerifier,
                 refinement_checker: RuleRefinementChecker | None,
                 conflict_checker: RuleConflictChecker | None):
        self.path = str(path)
        if self.path == ":memory:":
            raise ValueError("RULE_STORE_MEMORY_DATABASE_UNSUPPORTED")
        self.authority_verifier = authority_verifier
        self.refinement_checker = refinement_checker
        self.conflict_checker = conflict_checker
        self.initialize()

    def _connect(self) -> sqlite3.Connection:
        c = sqlite3.connect(self.path, timeout=30, isolation_level=None)
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA foreign_keys=ON")
        c.execute("PRAGMA busy_timeout=30000")
        c.execute("PRAGMA synchronous=FULL")
        return c

    def initialize(self) -> None:
        c = self._connect()
        try:
            c.execute("PRAGMA journal_mode=WAL")
            c.executescript("""
                CREATE TABLE IF NOT EXISTS lcse_rule_record (
                    rule_id TEXT NOT NULL,
                    version TEXT NOT NULL,
                    rule_json TEXT NOT NULL,
                    rule_digest TEXT NOT NULL,
                    receipt_json TEXT NOT NULL,
                    receipt_digest TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    PRIMARY KEY(rule_id, version)
                );
                CREATE TABLE IF NOT EXISTS lcse_rule_event (
                    sequence INTEGER PRIMARY KEY,
                    rule_id TEXT NOT NULL,
                    version TEXT NOT NULL,
                    action TEXT NOT NULL,
                    previous_hash TEXT NOT NULL,
                    event_hash TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    occurred_at TEXT NOT NULL,
                    UNIQUE(rule_id, version, action)
                );
                CREATE INDEX IF NOT EXISTS ix_lcse_rule_level
                    ON lcse_rule_record(rule_id, version);
            """)
        finally:
            c.close()

    def _append_event(self, c: sqlite3.Connection, rule: RuleRecord,
                      rule_digest: str, receipt_digest: str, occurred_at: str) -> None:
        previous = c.execute("SELECT sequence,event_hash FROM lcse_rule_event ORDER BY sequence DESC LIMIT 1").fetchone()
        sequence = previous["sequence"] + 1 if previous else 1
        previous_hash = previous["event_hash"] if previous else ""
        payload = {"rule_digest": rule_digest, "receipt_digest": receipt_digest}
        body = {"sequence": sequence, "rule_id": rule.rule_id, "version": rule.version,
            "action": "RULE_PUBLISHED", "previous_hash": previous_hash,
            "payload": payload, "occurred_at": occurred_at}
        c.execute("INSERT INTO lcse_rule_event(sequence,rule_id,version,action,previous_hash,event_hash,payload_json,occurred_at) VALUES(?,?,?,?,?,?,?,?)",
            (sequence, rule.rule_id, rule.version, "RULE_PUBLISHED", previous_hash,
             digest(body), _canonical(payload), occurred_at))

    def register(self, rule: RuleRecord, receipt: RulePublicationReceipt, *, now: datetime) -> bool:
        if not self.verify_integrity():
            raise ValueError("RULE_STORE_INTEGRITY_FAILED")
        validator = RuleRegistry(authority_verifier=self.authority_verifier,
            refinement_checker=self.refinement_checker, conflict_checker=self.conflict_checker,
            required_levels=())
        validator.register(rule, receipt, now=now)
        body = _rule_body(rule)
        rule_json = _canonical(body)
        rule_digest = digest(body)
        receipt_body = asdict(receipt)
        receipt_json = _canonical(receipt_body)
        receipt_digest = digest(receipt_body)
        created_at = datetime.now(timezone.utc).isoformat()
        c = self._connect()
        try:
            c.execute("BEGIN IMMEDIATE")
            old = c.execute("SELECT rule_digest,receipt_digest FROM lcse_rule_record WHERE rule_id=? AND version=?",
                (rule.rule_id, rule.version)).fetchone()
            if old:
                if old["rule_digest"] != rule_digest or old["receipt_digest"] != receipt_digest:
                    raise ValueError("RULE_IMMUTABLE_VERSION_CONFLICT")
                c.rollback()
                return False
            existing = c.execute("SELECT rule_json FROM lcse_rule_record WHERE rule_id=?",
                (rule.rule_id,)).fetchall()
            for row in existing:
                old_rule = _rule_from_json(row["rule_json"])
                old_start = _aware(old_rule.effective_at)
                old_end = _aware(old_rule.expires_at) if old_rule.expires_at else None
                new_start = _aware(rule.effective_at)
                new_end = _aware(rule.expires_at) if rule.expires_at else None
                overlaps = (old_end is None or new_start < old_end) and (new_end is None or old_start < new_end)
                if overlaps:
                    raise ValueError("RULE_ACTIVE_VERSION_WINDOW_OVERLAP")
            c.execute("INSERT INTO lcse_rule_record(rule_id,version,rule_json,rule_digest,receipt_json,receipt_digest,created_at) VALUES(?,?,?,?,?,?,?)",
                (rule.rule_id, rule.version, rule_json, rule_digest, receipt_json, receipt_digest, created_at))
            self._append_event(c, rule, rule_digest, receipt_digest, created_at)
            c.commit()
            return True
        except Exception:
            c.rollback()
            raise
        finally:
            c.close()

    def _load_rules(self) -> tuple[tuple[RuleRecord, RulePublicationReceipt], ...]:
        c = self._connect()
        try:
            rows = c.execute("SELECT rule_json,receipt_json FROM lcse_rule_record ORDER BY rule_id,version").fetchall()
            return tuple((_rule_from_json(row["rule_json"]), _receipt_from_json(row["receipt_json"])) for row in rows)
        finally:
            c.close()

    def get_rule_with_receipt(
        self, rule_ref: str, rule_version: str, *, now: datetime,
    ) -> tuple[RuleRecord, RulePublicationReceipt] | None:
        """Return an active rule and its verified publication receipt for offline replay."""
        if (
            not isinstance(rule_ref, str) or not rule_ref.startswith("rule:")
            or not isinstance(rule_version, str) or not rule_version.strip()
            or not isinstance(now, datetime) or now.tzinfo is None
        ):
            raise ValueError("RULE_STORE_LOOKUP_ARGUMENT_INVALID")
        if not self.verify_integrity():
            raise ValueError("RULE_STORE_INTEGRITY_FAILED")
        current = now.astimezone(timezone.utc)
        for rule, receipt in self._load_rules():
            if rule_ref_for_record(rule) != rule_ref or rule.version != rule_version:
                continue
            if rule.status is not RuleStatus.ACTIVE:
                return None
            if _aware(rule.effective_at) > current:
                return None
            if rule.expires_at and _aware(rule.expires_at) <= current:
                return None
            registry = RuleRegistry(
                authority_verifier=self.authority_verifier,
                refinement_checker=self.refinement_checker,
                conflict_checker=self.conflict_checker,
                required_levels=(),
            )
            registry.register(rule, receipt, now=_integrity_time(receipt))
            return rule, receipt
        return None

    def resolve(self, context: dict[str, str], *, now: datetime,
                required_levels: tuple[RuleLevel, ...] = (RuleLevel.L0, RuleLevel.L1, RuleLevel.L2)) -> RuleResolution:
        if not self.verify_integrity():
            raise ValueError("RULE_STORE_INTEGRITY_FAILED")
        registry = RuleRegistry(authority_verifier=self.authority_verifier,
            refinement_checker=self.refinement_checker, conflict_checker=self.conflict_checker,
            required_levels=required_levels)
        current=now.astimezone(timezone.utc)
        for rule, receipt in self._load_rules():
            if rule.status is not RuleStatus.ACTIVE:
                continue
            if rule.expires_at and _aware(rule.expires_at) <= current:
                continue
            try:
                registry.register(rule, receipt, now=_integrity_time(receipt))
            except ValueError as exc:
                raise ValueError("RULE_STORE_RECORD_INVALID:" + str(exc)) from None
        return registry.resolve(context, now=now)

    def snapshot(self) -> RuleStoreSnapshot:
        if not self.verify_integrity():
            raise ValueError("RULE_STORE_INTEGRITY_FAILED")
        pairs = self._load_rules()
        rules = tuple(x[0] for x in pairs)
        receipts = tuple(x[1] for x in pairs)
        body = {
            "rules": [_rule_body(x) for x in rules],
            "publication_receipts": [asdict(x) for x in receipts],
        }
        return RuleStoreSnapshot(
            rules, digest(body), datetime.now(timezone.utc).isoformat(), receipts,
        )

    def verify_integrity(self) -> bool:
        c = self._connect()
        try:
            rows = c.execute("SELECT rule_id,version,rule_json,rule_digest,receipt_json,receipt_digest FROM lcse_rule_record").fetchall()
            records = {}
            for row in rows:
                rule = _rule_from_json(row["rule_json"])
                receipt = _receipt_from_json(row["receipt_json"])
                body = _rule_body(rule)
                receipt_body = asdict(receipt)
                if (_canonical(body) != row["rule_json"] or digest(body) != row["rule_digest"]
                    or _canonical(receipt_body) != row["receipt_json"] or digest(receipt_body) != row["receipt_digest"]
                    or rule.rule_id != row["rule_id"] or rule.version != row["version"]
                    or not self.authority_verifier.verify(receipt, rule, now=_integrity_time(receipt))):
                    return False
                records[(row["rule_id"], row["version"])] = (row["rule_digest"], row["receipt_digest"])
            events = c.execute("SELECT sequence,rule_id,version,action,previous_hash,event_hash,payload_json,occurred_at FROM lcse_rule_event ORDER BY sequence").fetchall()
            previous_hash = ""
            seen = set()
            for expected, row in enumerate(events, start=1):
                if row["sequence"] != expected or row["previous_hash"] != previous_hash or row["action"] != "RULE_PUBLISHED":
                    return False
                payload = json.loads(row["payload_json"])
                if _canonical(payload) != row["payload_json"]:
                    return False
                key = (row["rule_id"], row["version"])
                if key not in records or records[key] != (payload.get("rule_digest"), payload.get("receipt_digest")):
                    return False
                body = {"sequence": row["sequence"], "rule_id": row["rule_id"], "version": row["version"],
                    "action": row["action"], "previous_hash": row["previous_hash"],
                    "payload": payload, "occurred_at": row["occurred_at"]}
                if digest(body) != row["event_hash"] or key in seen:
                    return False
                seen.add(key)
                previous_hash = row["event_hash"]
            return seen == set(records)
        except (TypeError, ValueError, KeyError, AttributeError, json.JSONDecodeError, sqlite3.Error):
            return False
        finally:
            c.close()
