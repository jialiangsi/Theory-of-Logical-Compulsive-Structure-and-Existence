"""Checksum-pinned, transactionally applied PostgreSQL schema migrations."""
from __future__ import annotations

import argparse
from dataclasses import dataclass
import hashlib
import os
from pathlib import Path
from typing import Any, Callable


@dataclass(frozen=True)
class Migration:
    version: str
    path: Path
    sql: str
    checksum: str


def load_migrations(directory: str | Path) -> tuple[Migration, ...]:
    root = Path(directory)
    if not root.is_dir():
        raise ValueError("POSTGRES_MIGRATION_DIRECTORY_NOT_FOUND")
    files = sorted(root.glob("[0-9][0-9][0-9]_*.sql"))
    migrations = []
    seen = set()
    for path in files:
        version = path.name.split("_", 1)[0]
        if version in seen:
            raise ValueError("POSTGRES_MIGRATION_VERSION_DUPLICATE")
        seen.add(version)
        raw = path.read_bytes()
        try:
            sql = raw.decode("utf-8")
        except UnicodeDecodeError:
            raise ValueError("POSTGRES_MIGRATION_NOT_UTF8") from None
        if not sql.strip():
            raise ValueError("POSTGRES_MIGRATION_EMPTY")
        migrations.append(Migration(version, path, sql, hashlib.sha256(raw).hexdigest()))
    return tuple(migrations)


def apply_migrations(
    connection_factory: Callable[[], Any],
    directory: str | Path,
) -> tuple[str, ...]:
    """Apply all pending migrations atomically and reject checksum drift."""
    migrations = load_migrations(directory)
    if not callable(connection_factory):
        raise ValueError("POSTGRES_MIGRATION_CONNECTION_FACTORY_REQUIRED")
    connection = connection_factory()
    if getattr(connection, "autocommit", False):
        connection.autocommit = False
    applied = []
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT pg_advisory_xact_lock(hashtextextended('lcse-schema-migrations', 0))"
            )
            cursor.execute(
                """CREATE TABLE IF NOT EXISTS lcse_schema_migration (
                    version TEXT PRIMARY KEY,
                    checksum TEXT NOT NULL,
                    applied_at TIMESTAMPTZ NOT NULL DEFAULT now()
                )"""
            )
            cursor.execute("SELECT version,checksum FROM lcse_schema_migration ORDER BY version")
            existing = dict(cursor.fetchall())
            known = {migration.version for migration in migrations}
            if set(existing) - known:
                raise RuntimeError("POSTGRES_MIGRATION_HISTORY_CONTAINS_UNKNOWN_VERSION")
            for migration in migrations:
                prior = existing.get(migration.version)
                if prior is not None:
                    if prior != migration.checksum:
                        raise RuntimeError("POSTGRES_MIGRATION_CHECKSUM_DRIFT:" + migration.version)
                    continue
                cursor.execute(migration.sql, prepare=False)
                cursor.execute(
                    "INSERT INTO lcse_schema_migration(version,checksum) VALUES(%s,%s)",
                    (migration.version, migration.checksum),
                )
                applied.append(migration.version)
        connection.commit()
        return tuple(applied)
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Apply LCSE PostgreSQL schema migrations")
    parser.add_argument("--dsn-env", default="LCSE_DATABASE_URL")
    parser.add_argument("--directory", default=None)
    args = parser.parse_args()
    dsn = os.environ.get(args.dsn_env)
    if not dsn:
        raise SystemExit("Required DSN environment variable is not set: " + args.dsn_env)
    try:
        import psycopg
    except ImportError:
        raise SystemExit('Install the optional dependency: pip install "psycopg[binary]>=3.2,<4"')
    directory = Path(args.directory) if args.directory else (
        Path(__file__).resolve().parents[2] / "migrations" / "postgres"
    )
    applied = apply_migrations(lambda: psycopg.connect(dsn), directory)
    print("Applied migrations: " + (", ".join(applied) if applied else "none"))


if __name__ == "__main__":
    main()
