"""Tenant-isolated read-only PostgreSQL claim/scope authorization."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Callable, Mapping

from .postgres_schema import verify_tenant_rls_schema


class PostgresClaimAuthorizer:
    """Checks immutable admin-issued grants and append-only revocations."""

    def __init__(
        self,
        connection_factory: Callable[[], Any] | None = None,
        *,
        dsn: str | None = None,
        tenant_context: Callable[[], str],
    ):
        if connection_factory is not None and dsn is not None:
            raise ValueError("CLAIM_AUTH_CONNECTION_CONFIGURATION_AMBIGUOUS")
        if connection_factory is None:
            if not isinstance(dsn, str) or not dsn.strip():
                raise ValueError("CLAIM_AUTH_CONNECTION_REQUIRED")
            try:
                import psycopg
            except ImportError:
                raise RuntimeError("PSYCOPG3_OPTIONAL_DEPENDENCY_REQUIRED") from None
            connection_factory = lambda: psycopg.connect(dsn)
        elif not callable(connection_factory):
            raise ValueError("CLAIM_AUTH_CONNECTION_FACTORY_INVALID")
        if not callable(tenant_context):
            raise ValueError("CLAIM_AUTH_TENANT_CONTEXT_REQUIRED")
        self.connection_factory = connection_factory
        self.tenant_context = tenant_context
        if not self.verify_schema():
            raise RuntimeError("CLAIM_AUTH_SCHEMA_NOT_READY")

    def _tenant_id(self) -> str:
        tenant_id = self.tenant_context()
        if (
            not isinstance(tenant_id, str) or not tenant_id.startswith("tenant:")
            or len(tenant_id) > 512
            or any(ch.isspace() or ord(ch) < 32 for ch in tenant_id)
        ):
            raise ValueError("CLAIM_AUTH_TENANT_CONTEXT_INVALID")
        return tenant_id

    @staticmethod
    def _set_tenant(cursor, tenant_id: str) -> None:
        cursor.execute("SELECT set_config('lcse.tenant_id', %s, true)", (tenant_id,))

    @staticmethod
    def _row_dict(cursor, row) -> dict[str, Any]:
        if isinstance(row, Mapping):
            return dict(row)
        return {column.name: value for column, value in zip(cursor.description, row)}

    def verify_schema(self) -> bool:
        return verify_tenant_rls_schema(self.connection_factory, {
            "lcse_claim_access_grant": "lcse_claim_access_grant_tenant_policy",
            "lcse_claim_access_revocation": "lcse_claim_access_revocation_tenant_policy",
        })

    def authorize(
        self, principal, *, claim_id: str, scope_id: str, action: str,
        now: datetime,
    ) -> bool:
        tenant_id = self._tenant_id()
        if getattr(principal, "tenant_ref", None) != tenant_id:
            raise ValueError("CLAIM_AUTH_PRINCIPAL_TENANT_MISMATCH")
        subject_ref = getattr(principal, "subject_ref", None)
        if (
            not isinstance(subject_ref, str) or not subject_ref.startswith("subject:")
            or not isinstance(claim_id, str) or not claim_id.startswith("claim:")
            or not isinstance(scope_id, str) or not scope_id.startswith("scope:")
            or not isinstance(action, str) or not action or len(action) > 128
            or any(ch.isspace() or ord(ch) < 32 for ch in action)
            or not isinstance(now, datetime) or now.tzinfo is None
        ):
            raise ValueError("CLAIM_AUTH_ARGUMENT_INVALID")
        instant = now.astimezone(timezone.utc)
        connection = self.connection_factory()
        if getattr(connection, "autocommit", False):
            connection.autocommit = False
        try:
            with connection.cursor() as cursor:
                self._set_tenant(cursor, tenant_id)
                cursor.execute(
                    "SELECT g.grant_id FROM lcse_claim_access_grant g "
                    "LEFT JOIN lcse_claim_access_revocation r "
                    "ON r.tenant_id=g.tenant_id AND r.grant_id=g.grant_id AND r.revoked_at <= %s "
                    "WHERE g.tenant_id=%s AND g.claim_id=%s AND g.scope_id=%s "
                    "AND g.subject_ref=%s AND g.action=%s "
                    "AND g.created_at <= %s AND g.valid_from <= %s "
                    "AND (g.valid_until IS NULL OR g.valid_until > %s) "
                    "AND r.grant_id IS NULL ORDER BY g.valid_from DESC LIMIT 1",
                    (
                        instant, tenant_id, claim_id, scope_id, subject_ref, action,
                        instant, instant, instant,
                    ),
                )
                allowed = cursor.fetchone() is not None
            connection.commit()
            return allowed
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()
