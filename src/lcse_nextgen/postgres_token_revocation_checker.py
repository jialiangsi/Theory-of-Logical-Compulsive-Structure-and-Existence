"""Read-only PostgreSQL adapter for global issuer/JTI token revocation."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Callable, Mapping


class PostgresTokenRevocationChecker:
    """Implements OIDC TokenRevocationChecker using an immutable global registry."""

    def __init__(
        self,
        connection_factory: Callable[[], Any] | None = None,
        *,
        dsn: str | None = None,
    ):
        if connection_factory is not None and dsn is not None:
            raise ValueError("TOKEN_REVOCATION_CONNECTION_CONFIGURATION_AMBIGUOUS")
        if connection_factory is None:
            if not isinstance(dsn, str) or not dsn.strip():
                raise ValueError("TOKEN_REVOCATION_CONNECTION_REQUIRED")
            try:
                import psycopg
            except ImportError:
                raise RuntimeError("PSYCOPG3_OPTIONAL_DEPENDENCY_REQUIRED") from None
            connection_factory = lambda: psycopg.connect(dsn)
        elif not callable(connection_factory):
            raise ValueError("TOKEN_REVOCATION_CONNECTION_FACTORY_INVALID")
        self.connection_factory = connection_factory
        if not self.verify_schema():
            raise RuntimeError("TOKEN_REVOCATION_SCHEMA_NOT_READY")

    def verify_schema(self) -> bool:
        connection = self.connection_factory()
        try:
            if getattr(connection, "autocommit", False):
                connection.autocommit = False
            with connection.cursor() as cursor:
                cursor.execute("SET TRANSACTION READ ONLY")
                cursor.execute(
                    "SELECT column_name FROM information_schema.columns "
                    "WHERE table_schema=current_schema() AND table_name='lcse_token_revocation'"
                )
                columns = {
                    row.get("column_name") if isinstance(row, Mapping) else row[0]
                    for row in cursor.fetchall()
                }
                if not {
                    "issuer_ref", "token_id", "revoked_at", "revoked_by",
                    "reason_ref", "created_at",
                }.issubset(columns):
                    return False
                cursor.execute(
                    "SELECT tgname FROM pg_trigger "
                    "WHERE tgrelid=to_regclass('lcse_token_revocation') AND NOT tgisinternal"
                )
                triggers = {
                    row.get("tgname") if isinstance(row, Mapping) else row[0]
                    for row in cursor.fetchall()
                }
                if "lcse_token_revocation_immutable_guard" not in triggers:
                    return False
                cursor.execute(
                    "SELECT "
                    "has_table_privilege(current_user,'lcse_token_revocation','SELECT') AS can_select, "
                    "has_table_privilege(current_user,'lcse_token_revocation','INSERT') AS can_insert, "
                    "has_table_privilege(current_user,'lcse_token_revocation','UPDATE') AS can_update, "
                    "has_table_privilege(current_user,'lcse_token_revocation','DELETE') AS can_delete, "
                    "has_table_privilege(current_user,'lcse_token_revocation','TRUNCATE') AS can_truncate"
                )
                row = cursor.fetchone()
                if isinstance(row, Mapping):
                    privileges = (
                        row.get("can_select"), row.get("can_insert"),
                        row.get("can_update"), row.get("can_delete"),
                        row.get("can_truncate"),
                    )
                else:
                    privileges = tuple(row)
                connection.rollback()
                return privileges == (True, False, False, False, False)
        except Exception:
            connection.rollback()
            return False
        finally:
            connection.close()

    @staticmethod
    def _valid_ref(value: Any, prefix: str) -> bool:
        return (
            isinstance(value, str) and value.startswith(prefix)
            and len(value) <= 512
            and all(not ch.isspace() and ord(ch) >= 32 for ch in value)
        )

    def is_revoked(self, *, issuer_ref: str, token_id: str, now: datetime) -> bool:
        if (
            not self._valid_ref(issuer_ref, "issuer:")
            or not self._valid_ref(token_id, "token:")
            or not isinstance(now, datetime) or now.tzinfo is None
        ):
            raise ValueError("TOKEN_REVOCATION_ARGUMENT_INVALID")
        instant = now.astimezone(timezone.utc)
        connection = self.connection_factory()
        try:
            if getattr(connection, "autocommit", False):
                connection.autocommit = False
            with connection.cursor() as cursor:
                cursor.execute("SET TRANSACTION READ ONLY")
                cursor.execute(
                    "SELECT EXISTS (SELECT 1 FROM lcse_token_revocation "
                    "WHERE issuer_ref=%s AND token_id=%s AND revoked_at <= %s)",
                    (issuer_ref, token_id, instant),
                )
                row = cursor.fetchone()
                revoked = row.get("exists") if isinstance(row, Mapping) else row[0]
                if type(revoked) is not bool:
                    raise RuntimeError("TOKEN_REVOCATION_RESULT_INVALID")
            connection.commit()
            return revoked
        except Exception:
            connection.rollback()
            raise RuntimeError("TOKEN_REVOCATION_CHECK_UNAVAILABLE") from None
        finally:
            connection.close()
