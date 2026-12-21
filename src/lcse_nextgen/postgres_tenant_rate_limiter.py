"""Tenant-isolated PostgreSQL token-bucket rate limiter."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from typing import Any, Callable, Mapping

from .postgres_schema import verify_tenant_rls_schema


def _decimal(value: Any) -> Decimal:
    try:
        result = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        raise ValueError("TENANT_RATE_LIMIT_DECIMAL_INVALID") from None
    if not result.is_finite():
        raise ValueError("TENANT_RATE_LIMIT_DECIMAL_NONFINITE")
    return result


@dataclass(frozen=True)
class TenantRateLimitPolicy:
    capacity: Decimal
    refill_per_second: Decimal
    max_cost: int
    version: str

    def validate(self) -> tuple[str, ...]:
        issues = []
        try:
            capacity = _decimal(self.capacity)
            refill = _decimal(self.refill_per_second)
            if (
                not Decimal("0") < capacity <= Decimal("1000000000")
                or capacity != capacity.quantize(Decimal("0.000001"))
            ):
                issues.append("TENANT_RATE_LIMIT_CAPACITY_INVALID")
            if (
                not Decimal("0") <= refill <= Decimal("1000000")
                or refill != refill.quantize(Decimal("0.000001"))
            ):
                issues.append("TENANT_RATE_LIMIT_REFILL_INVALID")
            if type(self.max_cost) is not int or not 1 <= self.max_cost <= int(capacity):
                issues.append("TENANT_RATE_LIMIT_MAX_COST_INVALID")
            if (
                not isinstance(self.version, str) or not self.version.strip()
                or len(self.version) > 64
                or any(ch.isspace() or ord(ch) < 33 or ord(ch) > 126 for ch in self.version)
            ):
                issues.append("TENANT_RATE_LIMIT_POLICY_VERSION_INVALID")
        except ValueError:
            issues.append("TENANT_RATE_LIMIT_POLICY_DECIMAL_INVALID")
        return tuple(sorted(set(issues)))


class PostgresTenantRateLimiter:
    """Atomic per-tenant/subject/operation token bucket with RLS isolation."""

    def __init__(
        self,
        connection_factory: Callable[[], Any] | None = None,
        *,
        dsn: str | None = None,
        tenant_context: Callable[[], str],
        policies: Mapping[str, TenantRateLimitPolicy],
    ):
        if connection_factory is not None and dsn is not None:
            raise ValueError("TENANT_RATE_LIMIT_CONNECTION_CONFIGURATION_AMBIGUOUS")
        if connection_factory is None:
            if not isinstance(dsn, str) or not dsn.strip():
                raise ValueError("TENANT_RATE_LIMIT_CONNECTION_REQUIRED")
            try:
                import psycopg
            except ImportError:
                raise RuntimeError("PSYCOPG3_OPTIONAL_DEPENDENCY_REQUIRED") from None
            connection_factory = lambda: psycopg.connect(dsn)
        elif not callable(connection_factory):
            raise ValueError("TENANT_RATE_LIMIT_CONNECTION_FACTORY_INVALID")
        if not callable(tenant_context):
            raise ValueError("TENANT_RATE_LIMIT_TENANT_CONTEXT_REQUIRED")
        if not isinstance(policies, Mapping) or not policies:
            raise ValueError("TENANT_RATE_LIMIT_POLICIES_REQUIRED")
        normalized = {}
        for operation, policy in policies.items():
            if (
                not isinstance(operation, str) or not operation
                or any(ch.isspace() or ord(ch) < 33 for ch in operation)
                or not isinstance(policy, TenantRateLimitPolicy)
                or policy.validate()
            ):
                raise ValueError("TENANT_RATE_LIMIT_POLICY_INVALID")
            normalized[operation] = policy
        self.connection_factory = connection_factory
        self.tenant_context = tenant_context
        self.policies = normalized
        if not self.verify_schema():
            raise RuntimeError("TENANT_RATE_LIMIT_SCHEMA_NOT_READY")

    def _tenant_id(self) -> str:
        tenant_id = self.tenant_context()
        if (
            not isinstance(tenant_id, str) or not tenant_id.startswith("tenant:")
            or len(tenant_id) > 512
            or any(ch.isspace() or ord(ch) < 32 for ch in tenant_id)
        ):
            raise ValueError("TENANT_RATE_LIMIT_TENANT_CONTEXT_INVALID")
        return tenant_id

    @staticmethod
    def _row_dict(cursor, row) -> dict[str, Any]:
        if isinstance(row, Mapping):
            return dict(row)
        return {column.name: value for column, value in zip(cursor.description, row)}

    @staticmethod
    def _set_tenant(cursor, tenant_id: str) -> None:
        cursor.execute("SELECT set_config('lcse.tenant_id', %s, true)", (tenant_id,))

    def verify_schema(self) -> bool:
        return verify_tenant_rls_schema(self.connection_factory, {
            "lcse_tenant_rate_limit_bucket": "lcse_tenant_rate_limit_bucket_tenant_policy",
        })

    def allow(
        self, *, tenant_ref: str, subject_ref: str, operation: str,
        cost: int, now: datetime,
    ) -> bool:
        tenant_id = self._tenant_id()
        if tenant_ref != tenant_id:
            raise ValueError("TENANT_RATE_LIMIT_TENANT_BINDING_MISMATCH")
        if (
            not isinstance(subject_ref, str) or not subject_ref.startswith("subject:")
            or len(subject_ref) > 512
            or any(ch.isspace() or ord(ch) < 32 for ch in subject_ref)
        ):
            raise ValueError("TENANT_RATE_LIMIT_SUBJECT_REF_INVALID")
        if (
            not isinstance(operation, str) or not operation or len(operation) > 128
            or any(ch.isspace() or ord(ch) < 33 or ord(ch) > 126 for ch in operation)
        ):
            raise ValueError("TENANT_RATE_LIMIT_OPERATION_INVALID")
        policy = self.policies.get(operation)
        if policy is None:
            raise ValueError("TENANT_RATE_LIMIT_OPERATION_UNCONFIGURED")
        if type(cost) is not int or not 1 <= cost <= policy.max_cost:
            raise ValueError("TENANT_RATE_LIMIT_COST_INVALID")
        if not isinstance(now, datetime) or now.tzinfo is None:
            raise ValueError("TENANT_RATE_LIMIT_TIME_INVALID")
        instant = now.astimezone(timezone.utc)
        capacity = _decimal(policy.capacity).quantize(Decimal("0.000001"))
        refill = _decimal(policy.refill_per_second).quantize(Decimal("0.000001"))
        connection = self.connection_factory()
        if getattr(connection, "autocommit", False):
            connection.autocommit = False
        try:
            with connection.cursor() as cursor:
                self._set_tenant(cursor, tenant_id)
                cursor.execute(
                    "INSERT INTO lcse_tenant_rate_limit_bucket "
                    "(tenant_id,subject_ref,operation,policy_version,capacity,refill_per_second,tokens,last_refill_at,updated_at) "
                    "VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING",
                    (
                        tenant_id, subject_ref, operation, policy.version,
                        capacity, refill, capacity, instant, instant,
                    ),
                )
                cursor.execute(
                    "SELECT policy_version,capacity,refill_per_second,tokens,last_refill_at "
                    "FROM lcse_tenant_rate_limit_bucket "
                    "WHERE tenant_id=%s AND subject_ref=%s AND operation=%s FOR UPDATE",
                    (tenant_id, subject_ref, operation),
                )
                row = cursor.fetchone()
                if row is None:
                    raise RuntimeError("TENANT_RATE_LIMIT_BUCKET_READBACK_MISSING")
                bucket = self._row_dict(cursor, row)
                last_refill = bucket["last_refill_at"]
                if not isinstance(last_refill, datetime) or last_refill.tzinfo is None:
                    raise ValueError("TENANT_RATE_LIMIT_BUCKET_TIMESTAMP_INVALID")
                if bucket["policy_version"] != policy.version:
                    tokens = capacity
                    last_refill = max(instant, last_refill)
                else:
                    if (
                        _decimal(bucket["capacity"]) != capacity
                        or _decimal(bucket["refill_per_second"]) != refill
                    ):
                        raise ValueError("TENANT_RATE_LIMIT_POLICY_VERSION_REUSE_CONFLICT")
                    elapsed = max(
                        Decimal("0"),
                        _decimal((instant - last_refill).total_seconds()),
                    )
                    tokens = min(
                        capacity,
                        _decimal(bucket["tokens"]) + elapsed * refill,
                    ).quantize(Decimal("0.000001"))
                    last_refill = max(instant, last_refill)
                allowed = tokens >= Decimal(cost)
                if allowed:
                    tokens = (tokens - Decimal(cost)).quantize(Decimal("0.000001"))
                cursor.execute(
                    "UPDATE lcse_tenant_rate_limit_bucket SET "
                    "policy_version=%s,capacity=%s,refill_per_second=%s,tokens=%s,"
                    "last_refill_at=%s,updated_at=%s "
                    "WHERE tenant_id=%s AND subject_ref=%s AND operation=%s",
                    (
                        policy.version, capacity, refill, tokens, last_refill, instant,
                        tenant_id, subject_ref, operation,
                    ),
                )
            connection.commit()
            return allowed
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()
