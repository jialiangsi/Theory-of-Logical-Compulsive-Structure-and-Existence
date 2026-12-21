"""Versioned finite Kripke-frame extension for structural modal operations.

This is an engineering profile derived from the V2.0 M=(W,R,V) contract.
It is separate from frozen LCSE-DSL/0.1.0. Open-world frame closure is explicit:
absence of a witness is never treated as a negative modal fact unless both the
world universe and the current accessibility relation are declared complete.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from enum import Enum
from datetime import datetime, timezone
import hashlib
import hmac
import json
from typing import Any, Mapping, Protocol

from . import dsl
from .eag_ps import digest
from .model import FourValue

MODAL_PROFILE_VERSION = "LCSE-MODAL/0.1.0"


class ModalStatus(str, Enum):
    EVALUATED = "EVALUATED"
    EVALUATED_WITH_OPEN_FRAME = "EVALUATED_WITH_OPEN_FRAME"
    RESOURCE_LIMIT = "RESOURCE_LIMIT"


@dataclass(frozen=True)
class ModalFrameClosureReceipt:
    frame_id: str
    frame_digest: str
    world_set_complete: bool
    closed_accessibility_worlds: tuple[str, ...]
    issued_at: str
    expires_at: str
    receipt_id: str
    verifier_id: str
    signature: str


class ModalFrameClosureVerifier(Protocol):
    def verify(self, receipt: ModalFrameClosureReceipt, frame: "ModalFrame",
               *, now: datetime) -> bool: ...


def _parse_aware(value: str) -> datetime:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("MODAL_CLOSURE_TIME_INVALID")
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("MODAL_CLOSURE_TIME_MUST_BE_AWARE")
    return parsed.astimezone(timezone.utc)


def _closure_body(frame: "ModalFrame", *, issued_at: str, expires_at: str,
                  receipt_id: str, verifier_id: str) -> dict[str, Any]:
    return {
        "frame_id": frame.frame_id,
        "frame_digest": frame.frame_digest,
        "world_set_complete": frame.world_set_complete,
        "closed_accessibility_worlds": sorted(frame.closed_accessibility_worlds),
        "issued_at": issued_at,
        "expires_at": expires_at,
        "receipt_id": receipt_id,
        "verifier_id": verifier_id,
    }


class HMACModalFrameClosureVerifier:
    """Reference closure attestation verifier; production must use a trusted authority/KMS."""

    def __init__(self, key: bytes, verifier_id: str):
        if not isinstance(key, bytes) or len(key) < 32 or not isinstance(verifier_id, str) or not verifier_id.strip():
            raise ValueError("MODAL_CLOSURE_VERIFIER_CONFIGURATION_INVALID")
        self._key = key
        self.verifier_id = verifier_id

    def sign(self, frame: "ModalFrame", *, issued_at: str, expires_at: str,
             receipt_id: str) -> ModalFrameClosureReceipt:
        if not isinstance(frame, ModalFrame) or frame.validate():
            raise ValueError("MODAL_CLOSURE_FRAME_INVALID")
        issued, expires = _parse_aware(issued_at), _parse_aware(expires_at)
        if expires <= issued or not isinstance(receipt_id, str) or not receipt_id.strip():
            raise ValueError("MODAL_CLOSURE_RECEIPT_WINDOW_INVALID")
        body = _closure_body(frame, issued_at=issued_at, expires_at=expires_at,
            receipt_id=receipt_id, verifier_id=self.verifier_id)
        signature = hmac.new(self._key, json.dumps(body, sort_keys=True,
            separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8"),
            hashlib.sha256).hexdigest()
        return ModalFrameClosureReceipt(frame.frame_id, frame.frame_digest,
            frame.world_set_complete, tuple(sorted(frame.closed_accessibility_worlds)),
            issued_at, expires_at, receipt_id, self.verifier_id, signature)

    def verify(self, receipt: ModalFrameClosureReceipt, frame: "ModalFrame",
               *, now: datetime) -> bool:
        if (not isinstance(receipt, ModalFrameClosureReceipt) or not isinstance(frame, ModalFrame)
            or not isinstance(now, datetime) or now.tzinfo is None
            or frame.validate() or receipt.verifier_id != self.verifier_id):
            return False
        try:
            issued, expires = _parse_aware(receipt.issued_at), _parse_aware(receipt.expires_at)
            current = now.astimezone(timezone.utc)
            if not issued <= current < expires:
                return False
            if (receipt.frame_id, receipt.frame_digest, receipt.world_set_complete,
                receipt.closed_accessibility_worlds) != (
                frame.frame_id, frame.frame_digest, frame.world_set_complete,
                tuple(sorted(frame.closed_accessibility_worlds))):
                return False
            body = _closure_body(frame, issued_at=receipt.issued_at,
                expires_at=receipt.expires_at, receipt_id=receipt.receipt_id,
                verifier_id=receipt.verifier_id)
            expected = hmac.new(self._key, json.dumps(body, sort_keys=True,
                separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8"),
                hashlib.sha256).hexdigest()
            return hmac.compare_digest(expected, receipt.signature)
        except (TypeError, ValueError, AttributeError):
            return False


@dataclass(frozen=True)
class ModalWorld:
    world_id: str
    object_snapshot: Mapping[str, Any]
    evidence: Mapping[str, Any] | None = None
    events: Mapping[str, Any] | None = None
    environment: Mapping[str, Any] | None = None

    def validate(self) -> tuple[str, ...]:
        issues = []
        if not isinstance(self.world_id, str) or not self.world_id.strip():
            issues.append("MODAL_WORLD_ID_REQUIRED")
        for name, value in (
            ("object_snapshot", self.object_snapshot),
            ("evidence", self.evidence or {}),
            ("events", self.events or {}),
            ("environment", self.environment or {}),
        ):
            if not isinstance(value, Mapping):
                issues.append("MODAL_WORLD_" + name.upper() + "_INVALID")
                continue
            try:
                json.dumps(dict(value), sort_keys=True, separators=(",", ":"),
                    ensure_ascii=False, allow_nan=False)
            except (TypeError, ValueError):
                issues.append("MODAL_WORLD_" + name.upper() + "_NOT_CANONICAL_JSON")
        return tuple(issues)


@dataclass(frozen=True)
class ModalFrame:
    frame_id: str
    semantic_version: str
    worlds: tuple[ModalWorld, ...]
    accessibility: tuple[tuple[str, str], ...]
    world_set_complete: bool
    closed_accessibility_worlds: tuple[str, ...] = ()
    closure_receipt: ModalFrameClosureReceipt | None = None

    def validate(self) -> tuple[str, ...]:
        issues = []
        if not all(isinstance(x, str) and x.strip()
            for x in (self.frame_id, self.semantic_version)):
            issues.append("MODAL_FRAME_ID_OR_VERSION_REQUIRED")
        elif self.semantic_version != MODAL_PROFILE_VERSION:
            issues.append("MODAL_FRAME_SEMANTIC_VERSION_UNSUPPORTED")
        if type(self.world_set_complete) is not bool:
            issues.append("MODAL_WORLD_SET_COMPLETENESS_FLAG_INVALID")
        if not isinstance(self.worlds, tuple) or not self.worlds:
            issues.append("MODAL_FRAME_REQUIRES_NONEMPTY_WORLD_TUPLE")
            worlds = ()
        else:
            worlds = self.worlds
        for world in worlds:
            if not isinstance(world, ModalWorld):
                issues.append("MODAL_WORLD_RECORD_TYPE_INVALID")
            else:
                issues.extend(world.validate())
        ids = [w.world_id for w in worlds if isinstance(w, ModalWorld)]
        if len(set(ids)) != len(ids):
            issues.append("MODAL_WORLD_ID_DUPLICATE")
        known = set(ids)
        if not isinstance(self.accessibility, tuple):
            issues.append("MODAL_ACCESSIBILITY_MUST_BE_TUPLE")
        else:
            for edge in self.accessibility:
                if (not isinstance(edge, tuple) or len(edge) != 2
                    or any(not isinstance(x, str) or not x.strip() for x in edge)):
                    issues.append("MODAL_ACCESSIBILITY_EDGE_INVALID")
                elif edge[0] not in known or edge[1] not in known:
                    issues.append("MODAL_ACCESSIBILITY_WORLD_UNKNOWN")
            if len(set(self.accessibility)) != len(self.accessibility):
                issues.append("MODAL_ACCESSIBILITY_EDGE_DUPLICATE")
        if not isinstance(self.closed_accessibility_worlds, tuple):
            issues.append("MODAL_CLOSED_ACCESSIBILITY_WORLDS_MUST_BE_TUPLE")
        elif (any(not isinstance(x, str) or x not in known for x in self.closed_accessibility_worlds)
            or len(set(self.closed_accessibility_worlds)) != len(self.closed_accessibility_worlds)):
            issues.append("MODAL_CLOSED_ACCESSIBILITY_WORLD_INVALID")
        if self.closure_receipt is not None and not isinstance(self.closure_receipt, ModalFrameClosureReceipt):
            issues.append("MODAL_CLOSURE_RECEIPT_TYPE_INVALID")
        return tuple(sorted(set(issues)))

    @property
    def frame_digest(self) -> str:
        issues = self.validate()
        if issues:
            raise ValueError("|".join(issues))
        payload = {
            "profile_version": MODAL_PROFILE_VERSION,
            "frame_id": self.frame_id,
            "semantic_version": self.semantic_version,
            "worlds": [{
                "world_id": w.world_id,
                "object_snapshot": dict(w.object_snapshot),
                "evidence": dict(w.evidence or {}),
                "events": dict(w.events or {}),
                "environment": dict(w.environment or {}),
            } for w in sorted(self.worlds, key=lambda item: item.world_id)],
            "accessibility": sorted(self.accessibility),
            "world_set_complete": self.world_set_complete,
            "closed_accessibility_worlds": sorted(self.closed_accessibility_worlds),
        }
        return digest(payload)


@dataclass(frozen=True)
class ModalEvaluation:
    world_id: str
    value: FourValue
    status: ModalStatus
    frame_digest: str
    ast_hash: str
    evaluated_nodes: int
    world_set_complete: bool
    root_accessibility_closed: bool
    closure_attested: bool = False
    open_modal_nodes: int = 0
    error: str = ""


class _ModalBudgetExceeded(Exception):
    pass


def _normalize_expr(expr: Any) -> dict[str, Any]:
    if not isinstance(expr, dict) or not isinstance(expr.get("op"), str):
        raise dsl.NormalizeError("modal expression requires op")
    op = expr["op"].upper()
    if op in {"POSSIBLE", "NECESSARY"}:
        if set(expr) != {"op", "arg"}:
            raise dsl.NormalizeError(op + " requires exactly one arg")
        return {"op": op, "arg": _normalize_expr(expr["arg"])}
    if op == "NOT":
        if set(expr) != {"op", "arg"}:
            raise dsl.NormalizeError("NOT requires arg")
        return {"op": op, "arg": _normalize_expr(expr["arg"])}
    if op in {"AND", "OR"}:
        if set(expr) != {"op", "args"} or not isinstance(expr["args"], list) or not expr["args"]:
            raise dsl.NormalizeError(op + " requires nonempty args")
        flat = []
        for item in expr["args"]:
            normalized = _normalize_expr(item)
            flat.extend(normalized["args"] if normalized["op"] == op else [normalized])
        unique = {dsl._canon(item): item for item in flat}
        return {"op": op, "args": [unique[key] for key in sorted(unique)]}
    if op == "IMPLIES":
        if set(expr) != {"op", "left", "right"}:
            raise dsl.NormalizeError("IMPLIES requires left/right")
        return {"op": op, "left": _normalize_expr(expr["left"]),
                "right": _normalize_expr(expr["right"])}
    return dsl._expr(expr)


def _typecheck_expr(expr: dict[str, Any], schema: Mapping[str, Any], env: Mapping[str, str]) -> None:
    op = expr["op"]
    if op in {"POSSIBLE", "NECESSARY", "NOT"}:
        _typecheck_expr(expr["arg"], schema, env)
    elif op in {"AND", "OR"}:
        for item in expr["args"]:
            _typecheck_expr(item, schema, env)
    elif op == "IMPLIES":
        _typecheck_expr(expr["left"], schema, env)
        _typecheck_expr(expr["right"], schema, env)
    else:
        dsl._type_expr(expr, schema, env)


def _evaluate_expr(expr: dict[str, Any], world_id: str, frame: ModalFrame,
                   schema: Mapping[str, Any], worlds: Mapping[str, ModalWorld],
                   successors: Mapping[str, tuple[str, ...]],
                   closed: set[str], closure_attested: bool, env: Mapping[str, Any], budget: dict[str, int],
                   *, max_steps: int, max_depth: int, depth: int) -> FourValue:
    if depth > max_depth:
        raise _ModalBudgetExceeded("MODAL_MAX_DEPTH_EXCEEDED")
    budget["steps"] += 1
    if budget["steps"] > max_steps:
        raise _ModalBudgetExceeded("MODAL_MAX_EVALUATION_STEPS_EXCEEDED")
    op = expr["op"]
    if op == "NOT":
        return dsl.fv_not(_evaluate_expr(expr["arg"], world_id, frame, schema, worlds,
            successors, closed, closure_attested, env, budget, max_steps=max_steps, max_depth=max_depth, depth=depth+1))
    if op in {"AND", "OR"}:
        fn = dsl.fv_and if op == "AND" else dsl.fv_or
        result = dsl.TRUE if op == "AND" else dsl.FALSE
        for item in expr["args"]:
            value = _evaluate_expr(item, world_id, frame, schema, worlds, successors,
                closed, closure_attested, env, budget, max_steps=max_steps, max_depth=max_depth, depth=depth+1)
            result = fn(result, value)
        return result
    if op == "IMPLIES":
        left = _evaluate_expr(expr["left"], world_id, frame, schema, worlds,
            successors, closed, closure_attested, env, budget, max_steps=max_steps, max_depth=max_depth, depth=depth+1)
        right = _evaluate_expr(expr["right"], world_id, frame, schema, worlds,
            successors, closed, closure_attested, env, budget, max_steps=max_steps, max_depth=max_depth, depth=depth+1)
        return dsl.fv_implies(left, right)
    if op in {"POSSIBLE", "NECESSARY"}:
        targets = successors[world_id]
        values = [_evaluate_expr(expr["arg"], target, frame, schema, worlds,
            successors, closed, closure_attested, env, budget, max_steps=max_steps,
            max_depth=max_depth, depth=depth+1) for target in targets]
        complete = closure_attested and frame.world_set_complete and world_id in closed
        if not complete:
            budget["open_modal_nodes"] += 1
        if op == "POSSIBLE":
            support = any(value.bits[0] for value in values)
            refutation = complete and all(value.bits[1] for value in values)
        else:
            support = complete and all(value.bits[0] for value in values)
            refutation = any(value.bits[1] for value in values)
        return FourValue.from_bits(support, refutation)
    world = worlds[world_id]
    atom_env = dict(world.environment or {})
    atom_env.update(dict(env))
    return dsl.evaluate_atom(expr, dict(world.object_snapshot), dict(schema),
        evidence=dict(world.evidence or {}), events=dict(world.events or {}), env=atom_env)


def evaluate_modal_program(program_data: Any, schema: Mapping[str, Any], frame: ModalFrame,
                           world_id: str, *, type_env: Mapping[str, str] | None = None,
                           env: Mapping[str, Any] | None = None, max_steps: int = 10000,
                           max_depth: int = 64, max_worlds: int = 1000,
                           max_edges: int = 10000,
                           closure_verifier: ModalFrameClosureVerifier | None = None,
                           now: datetime | None = None) -> ModalEvaluation:
    """Evaluate a DSL formula over a finite, explicitly scoped Kripke frame.

    The schema is passed to the atom evaluator; modal truth is four-valued. A
    closed finite frame is required to conclude a negative possibility or a
    positive necessity. Positive possibility and negative necessity may be
    witnessed in an open frame.
    """
    if not isinstance(frame, ModalFrame):
        raise ValueError("MODAL_FRAME_TYPE_INVALID")
    frame_issues = frame.validate()
    if frame_issues:
        raise ValueError("|".join(frame_issues))
    if not isinstance(world_id, str) or world_id not in {w.world_id for w in frame.worlds}:
        raise ValueError("MODAL_EVALUATION_WORLD_NOT_FOUND")
    if type(max_steps) is not int or not 1 <= max_steps <= 1_000_000:
        raise ValueError("MODAL_MAX_STEPS_INVALID")
    if type(max_depth) is not int or not 1 <= max_depth <= 256:
        raise ValueError("MODAL_MAX_DEPTH_INVALID")
    if type(max_worlds) is not int or not 1 <= max_worlds <= 100000:
        raise ValueError("MODAL_MAX_WORLDS_INVALID")
    if type(max_edges) is not int or not 0 <= max_edges <= 1000000:
        raise ValueError("MODAL_MAX_EDGES_INVALID")
    if now is not None and (not isinstance(now, datetime) or now.tzinfo is None):
        raise ValueError("MODAL_EVALUATION_TIME_MUST_BE_AWARE")
    evaluation_time = now or datetime.now(timezone.utc)
    try:
        closure_attested = bool(frame.closure_receipt is not None and closure_verifier is not None
            and closure_verifier.verify(frame.closure_receipt, frame, now=evaluation_time))
    except Exception:
        closure_attested = False
    if len(frame.worlds) > max_worlds or len(frame.accessibility) > max_edges:
        return ModalEvaluation(world_id, FourValue.UNKNOWN, ModalStatus.RESOURCE_LIMIT,
            "", "", 0, closure_attested and frame.world_set_complete,
            closure_attested and world_id in frame.closed_accessibility_worlds,
            closure_attested, 0, "MODAL_FRAME_RESOURCE_BUDGET_EXCEEDED")
    if not isinstance(schema, Mapping):
        raise ValueError("MODAL_SCHEMA_TYPE_INVALID")
    program = dsl.parse_program(program_data)
    schema_data = dict(schema)
    dsl._validate_schema(schema_data)
    if program["schema_ref"] != schema_data.get("schema_ref"):
        raise dsl.NormalizeError("schema_ref mismatch")
    normalized = _normalize_expr(program["expr"])
    schema_hash = dsl.canonical_hash(schema_data)
    ast_hash = dsl.canonical_hash(normalized)
    if "schema_hash" in program and program["schema_hash"] != schema_hash:
        raise dsl.NormalizeError("schema_hash mismatch")
    if "ast_hash" in program and program["ast_hash"] != ast_hash:
        raise dsl.NormalizeError("ast_hash mismatch")
    if "normalizer_version" in program and program["normalizer_version"] != dsl.NORMALIZER_VERSION:
        raise dsl.VersionError("normalizer version unsupported")
    if type_env is not None and not isinstance(type_env, Mapping):
        raise ValueError("MODAL_TYPE_ENV_INVALID")
    if env is not None and not isinstance(env, Mapping):
        raise ValueError("MODAL_ENV_INVALID")
    _typecheck_expr(normalized, schema_data, type_env or {})
    worlds = {w.world_id: w for w in frame.worlds}
    successors: dict[str, tuple[str, ...]] = {key: () for key in worlds}
    edge_map: dict[str, list[str]] = {key: [] for key in worlds}
    for source, target in frame.accessibility:
        edge_map[source].append(target)
    successors = {key: tuple(sorted(value)) for key, value in edge_map.items()}
    closed = set(frame.closed_accessibility_worlds)
    budget = {"steps": 0, "open_modal_nodes": 0}
    try:
        value = _evaluate_expr(normalized, world_id, frame, schema_data, worlds, successors,
            closed, closure_attested, env or {}, budget, max_steps=max_steps, max_depth=max_depth, depth=0)
        status = (ModalStatus.EVALUATED_WITH_OPEN_FRAME if budget["open_modal_nodes"]
            else ModalStatus.EVALUATED)
        error = ""
    except _ModalBudgetExceeded as exc:
        value = FourValue.UNKNOWN
        status = ModalStatus.RESOURCE_LIMIT
        error = str(exc)
    return ModalEvaluation(
        world_id, value, status, frame.frame_digest, ast_hash, budget["steps"],
        closure_attested and frame.world_set_complete,
        closure_attested and world_id in closed, closure_attested,
        budget["open_modal_nodes"], error,
    )
