"""Immutable SQLite provider for finite rule expression documents."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import json
import sqlite3
from pathlib import Path
from typing import Any

from .eag_ps import digest
from .finite_rule_logic import (
    RuleExpressionDocument, RuleExpressionProvider, rule_expression_body, rule_expression_digest,
)
from .finite_rule_v2 import (
    FiniteRuleExpressionV2, FiniteRuleInputSlotV2, FiniteRuleOutputBindingV2,
    FiniteRuleExpressionV3, FiniteRuleInputSlotV3, FiniteRuleOutputBindingV3,
    finite_rule_v2_body, finite_rule_v2_digest, finite_rule_v3_body, finite_rule_v3_digest,
)


def _document_from_json(raw: str):
    value = json.loads(raw)
    if value.get("schema_version") == "finite-rule/1":
        value["domains"] = tuple((field, tuple(values)) for field, values in value["domains"])
        return RuleExpressionDocument(**value)
    if value.get("schema_version") == "finite-rule/2":
        value["input_slots"] = tuple(FiniteRuleInputSlotV2(**item) for item in value["input_slots"])
        value["domains"] = tuple((field, tuple(values)) for field, values in value["domains"])
        value["output_bindings"] = tuple(
            FiniteRuleOutputBindingV2(**item) for item in value["output_bindings"]
        )
        return FiniteRuleExpressionV2(**value)
    if value.get("schema_version") == "finite-rule/3":
        value["input_slots"] = tuple(
            FiniteRuleInputSlotV3(
                slot_ref=item["slot_ref"],
                required_effects=tuple(item["required_effects"]),
                required_proof_reference_source_kinds=tuple(
                    item["required_proof_reference_source_kinds"]
                ),
                required_structure_refs=tuple(item["required_structure_refs"]),
                optional=item.get("optional", False),
            )
            for item in value["input_slots"]
        )
        value["domains"] = tuple((field, tuple(values)) for field, values in value["domains"])
        value["output_bindings"] = tuple(
            FiniteRuleOutputBindingV3(**item) for item in value["output_bindings"]
        )
        return FiniteRuleExpressionV3(**value)
    raise ValueError("RULE_EXPRESSION_SCHEMA_UNSUPPORTED")


def _document_body(document):
    if isinstance(document, RuleExpressionDocument):
        return rule_expression_body(document)
    if isinstance(document, FiniteRuleExpressionV2):
        return finite_rule_v2_body(document)
    if isinstance(document, FiniteRuleExpressionV3):
        return finite_rule_v3_body(document)
    raise ValueError("RULE_EXPRESSION_DOCUMENT_TYPE_INVALID")


def _document_digest(document) -> str:
    if isinstance(document, RuleExpressionDocument):
        return rule_expression_digest(document)
    if isinstance(document, FiniteRuleExpressionV2):
        return finite_rule_v2_digest(document)
    if isinstance(document, FiniteRuleExpressionV3):
        return finite_rule_v3_digest(document)
    raise ValueError("RULE_EXPRESSION_DOCUMENT_TYPE_INVALID")


@dataclass(frozen=True)
class RuleExpressionStoreSnapshot:
    expression_refs: tuple[str, ...]
    snapshot_digest: str
    created_at: str


class SQLiteRuleExpressionStore(RuleExpressionProvider):
    """Single-node immutable expression catalogue; RuleRecord receipt binds each content hash."""

    def __init__(self,path:str|Path):
        self.path=str(path)
        if self.path==":memory:":
            raise ValueError("RULE_EXPRESSION_STORE_MEMORY_DATABASE_UNSUPPORTED")
        self.initialize()

    def _connect(self):
        c=sqlite3.connect(self.path,timeout=30,isolation_level=None)
        c.row_factory=sqlite3.Row
        c.execute("PRAGMA foreign_keys=ON")
        c.execute("PRAGMA busy_timeout=30000")
        c.execute("PRAGMA synchronous=FULL")
        return c

    def initialize(self):
        c=self._connect()
        try:
            c.execute("PRAGMA journal_mode=WAL")
            c.executescript("""
                CREATE TABLE IF NOT EXISTS lcse_rule_expression (
                    expression_ref TEXT PRIMARY KEY,
                    document_json TEXT NOT NULL,
                    content_digest TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS lcse_rule_expression_event (
                    sequence INTEGER PRIMARY KEY,
                    expression_ref TEXT NOT NULL,
                    action TEXT NOT NULL,
                    previous_hash TEXT NOT NULL,
                    event_hash TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    occurred_at TEXT NOT NULL,
                    UNIQUE(expression_ref,action)
                );
            """)
        finally:
            c.close()

    def register(self,expression_ref:str,document)->bool:
        if (not isinstance(expression_ref,str) or not expression_ref.strip()
            or not isinstance(document, (
                RuleExpressionDocument, FiniteRuleExpressionV2, FiniteRuleExpressionV3,
            ))):
            raise ValueError("RULE_EXPRESSION_DOCUMENT_REQUIRED")
        body=_document_body(document)
        document_json=json.dumps(body,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False)
        content_digest=_document_digest(document)
        if not self.verify_integrity():
            raise ValueError("RULE_EXPRESSION_STORE_INTEGRITY_FAILED")
        created_at=datetime.now(timezone.utc).isoformat()
        c=self._connect()
        try:
            c.execute("BEGIN IMMEDIATE")
            old=c.execute("SELECT content_digest FROM lcse_rule_expression WHERE expression_ref=?",(expression_ref,)).fetchone()
            if old:
                if old["content_digest"]!=content_digest:
                    raise ValueError("RULE_EXPRESSION_REF_IMMUTABLE")
                c.rollback();return False
            c.execute("INSERT INTO lcse_rule_expression(expression_ref,document_json,content_digest,created_at) VALUES(?,?,?,?)",
                (expression_ref,document_json,content_digest,created_at))
            previous=c.execute("SELECT sequence,event_hash FROM lcse_rule_expression_event ORDER BY sequence DESC LIMIT 1").fetchone()
            sequence=previous["sequence"]+1 if previous else 1
            previous_hash=previous["event_hash"] if previous else ""
            payload={"content_digest":content_digest}
            event_body={"sequence":sequence,"expression_ref":expression_ref,"action":"EXPRESSION_PUBLISHED",
                "previous_hash":previous_hash,"payload":payload,"occurred_at":created_at}
            c.execute("INSERT INTO lcse_rule_expression_event(sequence,expression_ref,action,previous_hash,event_hash,payload_json,occurred_at) VALUES(?,?,?,?,?,?,?)",
                (sequence,expression_ref,"EXPRESSION_PUBLISHED",previous_hash,digest(event_body),
                 json.dumps(payload,sort_keys=True,separators=(",",":")),created_at))
            c.commit();return True
        except Exception:
            c.rollback();raise
        finally:
            c.close()

    def resolve(self,expression_ref:str):
        if not self.verify_integrity():
            return None
        c=self._connect()
        try:
            row=c.execute("SELECT document_json,content_digest FROM lcse_rule_expression WHERE expression_ref=?",
                (expression_ref,)).fetchone()
        finally:
            c.close()
        if row is None:
            return None
        try:
            document=_document_from_json(row["document_json"])
            body=_document_body(document)
            canonical=json.dumps(body,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False)
            if canonical!=row["document_json"] or _document_digest(document)!=row["content_digest"]:
                return None
            return document
        except (TypeError,ValueError,KeyError,json.JSONDecodeError):
            return None

    def verify_integrity(self)->bool:
        c=self._connect()
        try:
            rows=c.execute("SELECT expression_ref,document_json,content_digest FROM lcse_rule_expression").fetchall()
            records={}
            for row in rows:
                doc=_document_from_json(row["document_json"])
                body=_document_body(doc)
                canonical=json.dumps(body,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False)
                if canonical!=row["document_json"] or _document_digest(doc)!=row["content_digest"]:
                    return False
                records[row["expression_ref"]]=row["content_digest"]
            events=c.execute("SELECT sequence,expression_ref,action,previous_hash,event_hash,payload_json,occurred_at FROM lcse_rule_expression_event ORDER BY sequence").fetchall()
            previous_hash="";seen=set()
            for expected,row in enumerate(events,start=1):
                if row["sequence"]!=expected or row["previous_hash"]!=previous_hash or row["action"]!="EXPRESSION_PUBLISHED":
                    return False
                payload=json.loads(row["payload_json"])
                if json.dumps(payload,sort_keys=True,separators=(",",":"))!=row["payload_json"]:
                    return False
                if row["expression_ref"] not in records or payload.get("content_digest")!=records[row["expression_ref"]]:
                    return False
                event_body={"sequence":row["sequence"],"expression_ref":row["expression_ref"],
                    "action":row["action"],"previous_hash":row["previous_hash"],
                    "payload":payload,"occurred_at":row["occurred_at"]}
                if digest(event_body)!=row["event_hash"] or row["expression_ref"] in seen:
                    return False
                seen.add(row["expression_ref"]);previous_hash=row["event_hash"]
            return seen==set(records)
        except (TypeError,ValueError,KeyError,AttributeError,json.JSONDecodeError,sqlite3.Error):
            return False
        finally:
            c.close()

    def snapshot(self)->RuleExpressionStoreSnapshot:
        if not self.verify_integrity():
            raise ValueError("RULE_EXPRESSION_STORE_INTEGRITY_FAILED")
        c=self._connect()
        try:
            rows=c.execute("SELECT expression_ref,content_digest FROM lcse_rule_expression ORDER BY expression_ref").fetchall()
        finally:
            c.close()
        refs=tuple(x["expression_ref"] for x in rows)
        return RuleExpressionStoreSnapshot(refs,digest([(x["expression_ref"],x["content_digest"]) for x in rows]),
            datetime.now(timezone.utc).isoformat())
