"""
Database initialization script.

Usage:
    python -m app.database.init_db

Creates all tables, migrates legacy case-scoped indexes, and seeds users.
"""

import json

from sqlalchemy import JSON, inspect, text
from sqlalchemy.exc import IntegrityError

from app.database.connection import Base, create_all_tables, engine, SessionLocal
from app.models.models import User

CASE_SCOPED_INDEXES = (
    ("uq_alerts_case_alert", "alerts", ("case_id", "alert_id")),
    ("uq_transactions_case_transaction", "transactions", ("case_id", "transaction_id")),
)

# Legacy databases stored nested id references in JSON columns that may not be
# reflected as JSON by SQLite. These names are scanned as a fallback.
LEGACY_JSON_COLUMN_NAMES = frozenset({
    "state_snapshot", "snapshot", "state", "metadata", "execution_metadata",
    "payload", "input_payload", "output_payload", "data", "raw_data",
    "profile_data", "evidence_references", "evidence_refs", "supporting_fields",
    "verified_findings", "policy_citations", "validation_outcomes",
    "citations", "facts", "indicators", "hypotheses",
})


def _q(identifier):
    """Quote a schema identifier taken from configuration or database metadata."""
    return '"' + identifier.replace('"', '""') + '"'


def _table_columns(inspector, table):
    return {column["name"]: column for column in inspector.get_columns(table)}


def _identity_columns(inspector, table):
    """Columns used to address one dependent row; SQLite rowid is the fallback."""
    try:
        primary_key = inspector.get_pk_constraint(table).get("constrained_columns") or []
    except Exception:
        primary_key = []
    return primary_key or ["rowid"]


def _row_sort_key(row, identity):
    """Deterministic order: oldest created_at first, then the row identity."""
    created_at = row.get("created_at")
    return (
        created_at is None,
        "" if created_at is None else str(created_at),
        tuple("" if row.get(column) is None else str(row.get(column)) for column in identity),
    )


def _index_is_unique(connection, table, name):
    """Return True/False for an existing index, or None when it is absent."""
    for index in inspect(connection).get_indexes(table):
        if index.get("name") == name:
            return bool(index.get("unique"))
    return None


def _ensure_unique_index(connection, table, columns, name):
    """Create the named unique index, replacing a legacy non-unique namesake."""
    status = _index_is_unique(connection, table, name)
    if status is True:
        return False
    if status is False:
        connection.execute(text(f"DROP INDEX {_q(name)}"))
    columns_sql = ", ".join(_q(column) for column in columns)
    connection.execute(
        text(f"CREATE UNIQUE INDEX {_q(name)} ON {_q(table)} ({columns_sql})")
    )
    return True


def _duplicate_groups(connection, table, natural_column):
    statement = text(
        f"SELECT {_q('case_id')} AS case_key, {_q(natural_column)} AS natural_key, "
        f"COUNT(*) AS row_count FROM {_q(table)} "
        f"WHERE {_q('case_id')} IS NOT NULL AND {_q(natural_column)} IS NOT NULL "
        f"GROUP BY {_q('case_id')}, {_q(natural_column)} HAVING COUNT(*) > 1 "
        f"ORDER BY {_q('case_id')}, {_q(natural_column)}"
    )
    return connection.execute(statement).fetchall()


def _ordered_ids(connection, table, case_key, natural_column, natural_key, has_created_at):
    """Oldest created_at wins; equal or missing timestamps fall back to lowest id."""
    created_order = ""
    if has_created_at:
        created_order = f"({_q('created_at')} IS NULL), {_q('created_at')}, "
    statement = text(
        f"SELECT {_q('id')} FROM {_q(table)} "
        f"WHERE {_q('case_id')} = :case_key AND {_q(natural_column)} = :natural_key "
        f"ORDER BY {created_order}{_q('id')}"
    )
    return [
        row[0]
        for row in connection.execute(
            statement, {"case_key": case_key, "natural_key": natural_key}
        ).fetchall()
    ]


def _foreign_key_references(inspector, parent_table):
    """Discover declared FKs to parent_table.id, including legacy-only tables."""
    references = set()
    for table in inspector.get_table_names():
        if table == parent_table:
            continue
        for foreign_key in inspector.get_foreign_keys(table):
            if foreign_key.get("referred_table") != parent_table:
                continue
            if "id" not in (foreign_key.get("referred_columns") or ["id"]):
                continue
            for column in foreign_key.get("constrained_columns") or []:
                references.add((table, column))
    return references


def _looks_like_reference(name, parent_table):
    token = "alert" if parent_table == "alerts" else "transaction"
    lowered = name.lower()
    return token in lowered or lowered in {
        "related_id", "reference_id", "ref_id", "parent_id", "source_id",
    }


def _is_text_like(type_name):
    upper = type_name.upper()
    return any(token in upper for token in ("CHAR", "TEXT", "CLOB", "JSON"))


def _heuristic_references(inspector, parent_table, json_columns, declared_references):
    """Find undeclared id columns left by older schemas.

    Only columns whose names suggest a reference are scanned, and only values
    that exactly match a duplicate primary key are rewritten, so natural keys
    such as 'ALT-001' are never changed.
    """
    references = set()
    for table in inspector.get_table_names():
        if table == parent_table:
            continue
        primary_key = set(
            inspector.get_pk_constraint(table).get("constrained_columns") or []
        )
        for name, info in _table_columns(inspector, table).items():
            pair = (table, name)
            if pair in declared_references or name in primary_key:
                continue
            type_name = str(info.get("type", ""))
            if not _is_text_like(type_name):
                continue
            if "JSON" in type_name.upper() or name in json_columns.get(table, set()):
                continue
            if _looks_like_reference(name, parent_table):
                references.add(pair)
    return references


def _json_columns(inspector, parent_table):
    """Map table names to JSON-like columns that may embed duplicate ids."""
    result = {}
    for table in inspector.get_table_names():
        if table == parent_table:
            continue
        names = set()
        metadata_table = Base.metadata.tables.get(table)
        if metadata_table is not None:
            names.update(
                column.name for column in metadata_table.columns
                if isinstance(column.type, JSON)
            )
        for name, info in _table_columns(inspector, table).items():
            if (
                "JSON" in str(info.get("type", "")).upper()
                or name in LEGACY_JSON_COLUMN_NAMES
            ):
                names.add(name)
        result[table] = names
    return result


def _replace_in_string(value, mapping):
    """Replace duplicate ids held directly or embedded in a free-text string."""
    if value in mapping:
        return mapping[value], True
    updated = value
    changed = False
    for duplicate, canonical in sorted(mapping.items()):
        # Short natural ids are avoided so that a value such as 'ALT-001' is
        # never rewritten inside unrelated narrative text.
        if len(duplicate) >= 16 and duplicate in updated:
            updated = updated.replace(duplicate, canonical)
            changed = True
    return updated, changed


def _replace_ids(value, mapping):
    """Recursively replace duplicate ids embedded in JSON values."""
    if isinstance(value, str):
        return _replace_in_string(value, mapping)
    if isinstance(value, list):
        changed = False
        updated = []
        for item in value:
            new_item, item_changed = _replace_ids(item, mapping)
            updated.append(new_item)
            changed = changed or item_changed
        return updated, changed
    if isinstance(value, dict):
        changed = False
        updated = {}
        for key, item in value.items():
            new_key, key_changed = _replace_ids(key, mapping)
            new_item, item_changed = _replace_ids(item, mapping)
            updated[new_key] = new_item
            changed = changed or key_changed or item_changed
        return updated, changed
    return value, False


def _repoint_scalar_columns(connection, references, mapping):
    """Point every declared or legacy id column at the canonical parent row."""
    if not mapping or not references:
        return
    inspector = inspect(connection)
    repointed = 0
    merged = 0
    for table, column in sorted(references):
        info = _table_columns(inspector, table)
        if column not in info:
            continue
        identity = _identity_columns(inspector, table)
        identity_sql = ", ".join(_q(name) for name in identity)
        identity_filter = " AND ".join(
            f"{_q(name)} = :id_{index}" for index, name in enumerate(identity)
        )
        select_sql = text(
            f"SELECT {identity_sql}, {_q(column)} FROM {_q(table)} "
            f"WHERE {_q(column)} = :duplicate"
        )
        update_sql = text(
            f"UPDATE {_q(table)} SET {_q(column)} = :canonical WHERE {identity_filter}"
        )
        delete_sql = text(f"DELETE FROM {_q(table)} WHERE {identity_filter}")
        candidates = []
        for duplicate, canonical in sorted(mapping.items()):
            rows = connection.execute(select_sql, {"duplicate": duplicate}).fetchall()
            for row in rows:
                candidates.append((dict(row._mapping), canonical))
        candidates.sort(key=lambda item: _row_sort_key(item[0], identity))
        for row, canonical in candidates:
            params = {"canonical": canonical}
            params.update({
                f"id_{index}": row[name] for index, name in enumerate(identity)
            })
            try:
                with connection.begin_nested():
                    connection.execute(update_sql, params)
                repointed += 1
            except IntegrityError:
                # A unique constraint on the dependent table would collide after
                # repointing. The row already linked to the canonical parent wins;
                # the redundant legacy row is merged away instead of being kept
                # with a dangling reference to a row that is about to be deleted.
                with connection.begin_nested():
                    connection.execute(delete_sql, params)
                merged += 1
    print(f"[DB] Repointed dependent rows: {repointed}; merged redundant rows: {merged}")


def _repoint_json_columns(connection, json_columns, mapping):
    """Rewrite duplicate ids stored inside JSON snapshots and reference lists."""
    if not mapping:
        return
    inspector = inspect(connection)
    changed_rows = 0
    for table, columns in sorted(json_columns.items()):
        if not columns:
            continue
        info = _table_columns(inspector, table)
        identity = _identity_columns(inspector, table)
        identity_sql = ", ".join(_q(name) for name in identity)
        identity_filter = " AND ".join(
            f"{_q(name)} = :id_{index}" for index, name in enumerate(identity)
        )
        for column in sorted(columns):
            if column not in info:
                continue
            select_sql = text(
                f"SELECT {identity_sql}, {_q(column)} FROM {_q(table)} "
                f"WHERE {_q(column)} IS NOT NULL"
            )
            update_sql = text(
                f"UPDATE {_q(table)} SET {_q(column)} = :payload WHERE {identity_filter}"
            )
            for row in connection.execute(select_sql).fetchall():
                data = dict(row._mapping)
                raw = data[column]
                if isinstance(raw, bytes):
                    continue
                try:
                    value = json.loads(raw) if isinstance(raw, str) else raw
                except (TypeError, ValueError):
                    continue
                updated, changed = _replace_ids(value, mapping)
                if not changed:
                    continue
                params = {
                    f"id_{index}": data[name]
                    for index, name in enumerate(identity)
                }
                params["payload"] = json.dumps(updated)
                connection.execute(update_sql, params)
                changed_rows += 1
    if changed_rows:
        print(f"[DB] Repointed JSON references: {changed_rows}")


def _repoint_embedded_text(connection, mapping, handled_columns):
    """Rewrite duplicate ids embedded in free-text columns (including JSON text
    that could not be parsed as a JSON document)."""
    if not mapping:
        return 0
    inspector = inspect(connection)
    changed_rows = 0
    for table in inspector.get_table_names():
        columns = _table_columns(inspector, table)
        primary_key = set(
            inspector.get_pk_constraint(table).get("constrained_columns") or []
        )
        identity = _identity_columns(inspector, table)
        identity_sql = ", ".join(_q(name) for name in identity)
        identity_filter = " AND ".join(
            f"{_q(name)} = :id_{index}" for index, name in enumerate(identity)
        )
        for column, info in columns.items():
            if column in primary_key or (table, column) in handled_columns:
                continue
            if not _is_text_like(str(info.get("type", ""))):
                continue
            select_sql = text(
                f"SELECT {identity_sql}, {_q(column)} FROM {_q(table)} "
                f"WHERE {_q(column)} LIKE :pattern"
            )
            update_sql = text(
                f"UPDATE {_q(table)} SET {_q(column)} = :payload WHERE {identity_filter}"
            )
            for duplicate, canonical in sorted(mapping.items()):
                for row in connection.execute(
                    select_sql, {"pattern": f"%{duplicate}%"}
                ).fetchall():
                    data = dict(row._mapping)
                    raw = data[column]
                    if not isinstance(raw, str):
                        continue
                    updated, changed = _replace_in_string(raw, {duplicate: canonical})
                    if not changed:
                        continue
                    params = {
                        f"id_{index}": data[name]
                        for index, name in enumerate(identity)
                    }
                    params["payload"] = updated
                    connection.execute(update_sql, params)
                    changed_rows += 1
    if changed_rows:
        print(f"[DB] Repointed embedded text references: {changed_rows}")
    return changed_rows


def _delete_duplicate_ids(connection, table, duplicate_ids):
    for offset in range(0, len(duplicate_ids), 400):
        chunk = duplicate_ids[offset:offset + 400]
        placeholders = ", ".join(f":id_{index}" for index in range(len(chunk)))
        statement = text(
            f"DELETE FROM {_q(table)} WHERE {_q('id')} IN ({placeholders})"
        )
        params = {f"id_{index}": value for index, value in enumerate(chunk)}
        connection.execute(statement, params)


def _dedupe_and_index(connection, name, table, index_columns):
    """Deduplicate one parent table and create its case-scoped unique index."""
    natural_column = index_columns[1]
    inspector = inspect(connection)
    if table not in inspector.get_table_names():
        print(f"[DB] Skipped {name}: table {table} does not exist.")
        return
    columns = _table_columns(inspector, table)
    if not {"id", "case_id", natural_column}.issubset(columns):
        print(f"[DB] Skipped {name}: expected columns are missing from {table}.")
        return

    mapping = {}
    rows_before = 0
    canonical_rows = 0
    for group in _duplicate_groups(connection, table, natural_column):
        ids = _ordered_ids(
            connection, table, group.case_key, natural_column, group.natural_key,
            "created_at" in columns,
        )
        if len(ids) < 2:
            continue
        canonical_rows += 1
        rows_before += len(ids)
        for duplicate in ids[1:]:
            mapping[duplicate] = ids[0]

    if mapping:
        declared_references = _foreign_key_references(inspector, table)
        json_columns = _json_columns(inspector, table)
        references = declared_references | _heuristic_references(
            inspector, table, json_columns, declared_references
        )
        _repoint_scalar_columns(connection, references, mapping)
        _repoint_json_columns(connection, json_columns, mapping)
        _repoint_embedded_text(connection, mapping, set(references))
        _delete_duplicate_ids(connection, table, sorted(mapping))

    created = _ensure_unique_index(connection, table, index_columns, name)
    suffix = f"created {name}" if created else f"{name} already present"
    if mapping:
        print(f"[DB] Deduped {table}: {rows_before} rows -> {canonical_rows}; {suffix}")
    else:
        print(f"[DB] No duplicate {table} rows; {suffix}")


def ensure_case_scoped_indexes(bind=None):
    """Migrate legacy databases with duplicate case-scoped natural ids.

    Each parent table is deduplicated and indexed in its own transaction. A
    failure on one table is reported instead of aborting application startup.
    """
    connection_source = bind if bind is not None else engine
    for name, table, columns in CASE_SCOPED_INDEXES:
        try:
            with connection_source.begin() as connection:
                _dedupe_and_index(connection, name, table, columns)
        except Exception as exc:
            print(f"[DB] Could not migrate {table}: {exc}")


def ensure_retrieved_evidence_source_columns(bind=None):
    """Add source provenance columns to existing retrieved-evidence tables."""
    connection_source = bind if bind is not None else engine
    with connection_source.begin() as connection:
        inspector = inspect(connection)
        if "retrieved_evidences" not in inspector.get_table_names():
            return
        columns = _table_columns(inspector, "retrieved_evidences")
        if "source_type" not in columns:
            connection.execute(text(
                "ALTER TABLE retrieved_evidences "
                "ADD COLUMN source_type VARCHAR(30) NOT NULL DEFAULT 'LOCAL'"
            ))
        if "source_url" not in columns:
            connection.execute(text(
                "ALTER TABLE retrieved_evidences ADD COLUMN source_url VARCHAR(2048)"
            ))


def init_database():
    """Create tables, migrate indexes, and seed essential data."""
    print("[DB] Creating all tables...")
    create_all_tables()
    ensure_retrieved_evidence_source_columns()
    ensure_case_scoped_indexes()
    print("[DB] Tables created successfully.")

    db = SessionLocal()
    try:
        # Seed default analyst user if not present
        existing = db.query(User).filter(User.username == "analyst_01").first()
        if not existing:
            default_analyst = User(
                username="analyst_01",
                full_name="Default Fraud Analyst",
                role="Analyst",
                email="analyst@fraud-investigation.local",
            )
            db.add(default_analyst)

            default_admin = User(
                username="admin_01",
                full_name="System Administrator",
                role="Administrator",
                email="admin@fraud-investigation.local",
            )
            db.add(default_admin)

            default_reviewer = User(
                username="reviewer_01",
                full_name="Case Reviewer",
                role="Reviewer",
                email="reviewer@fraud-investigation.local",
            )
            db.add(default_reviewer)

            db.commit()
            print("[DB] Default users seeded: analyst_01, admin_01, reviewer_01")
        else:
            print("[DB] Default users already exist, skipping seed.")
    finally:
        db.close()


if __name__ == "__main__":
    init_database()
