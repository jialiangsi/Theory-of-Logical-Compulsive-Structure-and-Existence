"""Read-only verification of PostgreSQL tenant isolation prerequisites."""
from __future__ import annotations

from collections.abc import Callable, Mapping
from typing import Any


def verify_tenant_rls_schema(
    connection_factory: Callable[[], Any],
    policies: Mapping[str, str],
) -> bool:
    """Verify that every required table has FORCE RLS and exactly its tenant policy.

    This deliberately performs no DDL. Production deployments should apply
    versioned migrations using a separate owner role, then construct stores
    with initialize_schema=False.
    """
    if not callable(connection_factory) or not isinstance(policies, Mapping) or not policies:
        return False
    connection = connection_factory()
    try:
        if getattr(connection, "autocommit", False):
            connection.autocommit = False
        with connection.cursor() as cursor:
            cursor.execute("SET TRANSACTION READ ONLY")
            for table, policy_name in policies.items():
                if (not isinstance(table, str) or not table.isidentifier()
                    or not isinstance(policy_name, str) or not policy_name.isidentifier()):
                    return False
                cursor.execute(
                    "SELECT c.relrowsecurity,c.relforcerowsecurity "
                    "FROM pg_class c WHERE c.oid=to_regclass(%s) AND c.relkind='r'",
                    (table,),
                )
                table_row = cursor.fetchone()
                if table_row is None:
                    return False
                if isinstance(table_row, Mapping):
                    enabled = table_row.get("relrowsecurity")
                    forced = table_row.get("relforcerowsecurity")
                else:
                    enabled, forced = table_row
                if not enabled or not forced:
                    return False
                cursor.execute(
                    "SELECT policyname,qual,with_check,cmd,array_to_string(roles, ',') AS roles_text "
                    "FROM pg_policies WHERE schemaname=current_schema() AND tablename=%s",
                    (table,),
                )
                rows = cursor.fetchall()
                if len(rows) != 1:
                    return False
                row = rows[0]
                if isinstance(row, Mapping):
                    name, using, check, command, roles = (
                        row.get("policyname"), row.get("qual"),
                        row.get("with_check"), row.get("cmd"), row.get("roles_text"),
                    )
                else:
                    name, using, check, command, roles = row
                if (name != policy_name or command != "ALL"
                    or not isinstance(roles, str) or "public" not in roles.split(",")
                    or not isinstance(using, str) or not isinstance(check, str)
                    or "tenant_id" not in using or "lcse.tenant_id" not in using
                    or "tenant_id" not in check or "lcse.tenant_id" not in check):
                    return False
            connection.rollback()
            return True
    except Exception:
        connection.rollback()
        return False
    finally:
        connection.close()



def verify_named_check_constraints(
    connection_factory: Callable[[], Any],
    table: str,
    expected: Mapping[str, tuple[str, ...]],
) -> bool:
    """Verify named PostgreSQL CHECK constraints and their required SQL fragments."""
    if (
        not callable(connection_factory) or not isinstance(table, str)
        or not table.isidentifier() or not isinstance(expected, Mapping) or not expected
    ):
        return False
    connection = connection_factory()
    try:
        if getattr(connection, "autocommit", False):
            connection.autocommit = False
        with connection.cursor() as cursor:
            cursor.execute("SET TRANSACTION READ ONLY")
            cursor.execute(
                "SELECT conname,pg_get_constraintdef(oid) "
                "FROM pg_constraint WHERE conrelid=to_regclass(%s) AND contype='c'",
                (table,),
            )
            constraints = {}
            for row in cursor.fetchall():
                if isinstance(row, Mapping):
                    name, definition = row.get("conname"), row.get("pg_get_constraintdef")
                else:
                    name, definition = row
                if isinstance(name, str) and isinstance(definition, str):
                    constraints[name] = " ".join(definition.lower().split())
            for name, fragments in expected.items():
                definition = constraints.get(name)
                if (
                    definition is None or not isinstance(fragments, tuple)
                    or not fragments
                    or any(
                        not isinstance(fragment, str) or fragment.lower() not in definition
                        for fragment in fragments
                    )
                ):
                    return False
            connection.rollback()
            return True
    except Exception:
        connection.rollback()
        return False
    finally:
        connection.close()
