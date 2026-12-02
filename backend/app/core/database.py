"""Database connection, session management, and auto-migration for SQLite.

Provides:
- `engine` — SQLAlchemy engine (SQLite with check_same_thread=False for dev)
- `SessionLocal` — session factory
- `Base` — declarative base for all models
- `get_db()` — FastAPI dependency yielding a DB session
- `migrate_database()` — idempotent auto-migration that adds missing
  columns/tables to an existing SQLite database at startup
"""

from typing import Any

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import declarative_base, sessionmaker

from app.core.config import settings

engine_args: dict = {}
if settings.DATABASE_URL.startswith("sqlite"):
    engine_args["connect_args"] = {"check_same_thread": False}

engine = create_engine(settings.DATABASE_URL, **engine_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def _column_default_literal(column: Any) -> Any:
    """Best-effort SQL literal for a model column's scalar default (or None)."""
    if column.server_default is not None:
        arg = getattr(column.server_default, "arg", None)
        if arg is not None:
            return arg
    default = column.default
    if default is not None and getattr(default, "is_scalar", False):
        return default.arg
    return None


def migrate_database() -> int:
    """Idempotent SQLite migration used at startup.

    Handles three things in order:
    1. Renames Stage 1 legacy tables (`stores` -> `shops`,
       `store_reviews` -> `reviews`) while preserving rows and foreign keys.
    2. Creates any new Stage 2 tables.
    3. Adds missing columns to existing tables.

    Returns the number of schema changes applied.
    """
    if not settings.DATABASE_URL.startswith("sqlite"):
        Base.metadata.create_all(bind=engine)
        return 0

    changes = 0
    inspector = inspect(engine)

    # --- 1. Legacy table renames -------------------------------------------
    renames = (
        ("stores", "shops"),
        ("store_reviews", "reviews"),
    )
    for old_name, new_name in renames:
        if inspector.has_table(old_name) and not inspector.has_table(new_name):
            with engine.begin() as conn:
                conn.execute(text(f'ALTER TABLE "{old_name}" RENAME TO "{new_name}"'))
            changes += 1

    # Defensive copy if both tables exist (e.g. after an interrupted upgrade).
    inspector = inspect(engine)
    for old_name, new_name in renames:
        if not (inspector.has_table(old_name) and inspector.has_table(new_name)):
            continue
        with engine.begin() as conn:
            old_count = conn.execute(text(f'SELECT COUNT(*) FROM "{old_name}"')).scalar()
            new_count = conn.execute(text(f'SELECT COUNT(*) FROM "{new_name}"')).scalar()
            if old_count and not new_count:
                old_cols = [c["name"] for c in inspector.get_columns(old_name)]
                new_cols = {c["name"] for c in inspector.get_columns(new_name)}
                common = [c for c in old_cols if c in new_cols]
                columns_sql = ", ".join(f'"{c}"' for c in common)
                conn.execute(
                    text(
                        f'INSERT INTO "{new_name}" ({columns_sql}) '
                        f'SELECT {columns_sql} FROM "{old_name}"'
                    )
                )
                changes += 1

    # --- 2. New tables ------------------------------------------------------
    Base.metadata.create_all(bind=engine)

    # --- 3. Missing columns -------------------------------------------------
    inspector = inspect(engine)
    added = 0
    for table in Base.metadata.sorted_tables:
        if not inspector.has_table(table.name):
            continue
        existing = {col["name"] for col in inspector.get_columns(table.name)}
        for column in table.columns:
            if column.name in existing:
                continue
            ddl_type = column.type.compile(dialect=engine.dialect)
            stmt = f'ALTER TABLE "{table.name}" ADD COLUMN "{column.name}" {ddl_type}'
            default_literal = _column_default_literal(column)
            if default_literal is not None:
                if isinstance(default_literal, bool):
                    default_literal = 1 if default_literal else 0
                stmt += f" DEFAULT {default_literal!r}"
            elif not column.nullable:
                stmt += " DEFAULT ''"
            with engine.begin() as conn:
                conn.execute(text(stmt))
            added += 1

    return changes + added


def backfill_product_approval() -> int:
    """Approve products that belong to shops approved before per-product approval existed.

    Keeps historical catalogue data intact: every product of an approved shop is
    treated as approved until an admin explicitly rejects it.
    """
    with engine.begin() as conn:
        result = conn.execute(
            text(
                "UPDATE products SET approval_status = 'approved' "
                "WHERE store_id IN ("
                "  SELECT id FROM shops WHERE is_verified = 1 AND verification_status = 'approved'"
                ")"
            )
        )
    return int(result.rowcount or 0)


def get_db():
    """Yield a SQLAlchemy session and close it afterwards."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
