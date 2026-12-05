"""Small indexed persistence layer. Each operation has a short transaction."""

import json
from datetime import datetime, timezone
from pathlib import Path
from sqlalchemy import create_engine, event, text


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def normalized_timestamp(value: str | None) -> str:
    if not value:
        return utcnow()
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


class Database:
    def __init__(self, path: str):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.engine = create_engine(f"sqlite:///{path}", connect_args={"check_same_thread": False})

        @event.listens_for(self.engine, "connect")
        def configure(dbapi, _):
            dbapi.execute("PRAGMA journal_mode=WAL")
            dbapi.execute("PRAGMA busy_timeout=5000")

        with self.engine.begin() as conn:
            conn.execute(
                text("CREATE TABLE IF NOT EXISTS schema_migrations (version INTEGER PRIMARY KEY, applied_at TEXT)")
            )
            for table in [
                "machines",
                "sensor_readings",
                "predictions",
                "alerts",
                "alert_delivery_attempts",
                "sensor_drift_events",
                "data_quality_events",
                "application_settings",
                "model_metadata",
            ]:
                conn.execute(
                    text(
                        f"CREATE TABLE IF NOT EXISTS {table} (id TEXT PRIMARY KEY, machine_id TEXT, timestamp TEXT NOT NULL, payload TEXT NOT NULL)"
                    )
                )
                conn.execute(
                    text(f"CREATE INDEX IF NOT EXISTS ix_{table}_machine_time ON {table}(machine_id,timestamp)")
                )
            conn.execute(text("INSERT OR IGNORE INTO schema_migrations VALUES (1,:at)"), {"at": utcnow()})

    def write(self, table: str, items: list[dict]) -> None:
        if not items:
            return
        with self.engine.begin() as conn:
            conn.execute(
                text(
                    f"INSERT OR REPLACE INTO {table} (id,machine_id,timestamp,payload) VALUES (:id,:machine_id,:timestamp,:payload)"
                ),
                [
                    {
                        "id": str(x["id"]),
                        "machine_id": x.get("machine_id"),
                        "timestamp": normalized_timestamp(x.get("timestamp")),
                        "payload": json.dumps(x, allow_nan=False),
                    }
                    for x in items
                ],
            )

    def rows(
        self,
        table: str,
        machine_id: str | None = None,
        limit: int = 100,
        offset: int = 0,
        since: str | None = None,
        until: str | None = None,
    ) -> list[dict]:
        clauses, params = [], {"limit": limit, "offset": offset}
        for key, value, condition in [
            ("machine_id", machine_id, "machine_id=:machine_id"),
            ("since", since, "timestamp>=:since"),
            ("until", until, "timestamp<=:until"),
        ]:
            if value:
                clauses.append(condition)
                params[key] = value
        where = " WHERE " + " AND ".join(clauses) if clauses else ""
        with self.engine.connect() as conn:
            result = conn.execute(
                text(f"SELECT payload FROM {table}{where} ORDER BY timestamp DESC LIMIT :limit OFFSET :offset"), params
            )
            return [json.loads(row[0]) for row in result]

    def exists(self, table: str, item_id: str) -> bool:
        with self.engine.connect() as conn:
            return conn.execute(text(f"SELECT 1 FROM {table} WHERE id=:id"), {"id": item_id}).first() is not None

    def update_delivery(self, alert_id: str, status: str, attempts: int) -> None:
        """Atomically update delivery fields without replacing operator lifecycle."""
        with self.engine.begin() as conn:
            conn.execute(
                text(
                    "UPDATE alerts SET payload=json_set(payload,'$.delivery_status',:status,'$.attempts',:attempts) WHERE id=:id"
                ),
                {"id": alert_id, "status": status, "attempts": attempts},
            )

    def update_lifecycle(self, alert_id: str, status: str, timestamp_field: str) -> None:
        if timestamp_field not in {"acknowledged_at", "resolved_at"}:
            raise ValueError("Invalid lifecycle timestamp")
        patch = json.dumps({"status": status, timestamp_field: utcnow()})
        with self.engine.begin() as conn:
            # A late acknowledgment must never reopen an already resolved alert.
            condition = " AND json_extract(payload,'$.status')!='resolved'" if status == "acknowledged" else ""
            conn.execute(
                text("UPDATE alerts SET payload=json_patch(payload,:patch) WHERE id=:id" + condition),
                {"id": alert_id, "patch": patch},
            )

    def prune(self, before: str) -> None:
        before = normalized_timestamp(before)
        with self.engine.begin() as conn:
            for table in ["sensor_readings", "predictions", "data_quality_events"]:
                conn.execute(text(f"DELETE FROM {table} WHERE timestamp<:before"), {"before": before})
