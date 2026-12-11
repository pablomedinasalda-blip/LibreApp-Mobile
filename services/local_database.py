
"""Almacenamiento local SQLite para LibreApp Mobile."""

import json
import sqlite3
import uuid

from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional


class LocalDatabase:
    """Administra caché local y operaciones pendientes de sincronización."""

    def __init__(self, database_path: str | Path):
        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database_path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    @staticmethod
    def _now() -> str:
        return datetime.now(timezone.utc).isoformat()

    def initialize(self) -> None:
        """Crea las tablas si todavía no existen."""

        with self._connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS cache_records (
                    user_id TEXT NOT NULL,
                    resource TEXT NOT NULL,
                    record_id TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    cached_at TEXT NOT NULL,
                    PRIMARY KEY (user_id, resource, record_id)
                );

                CREATE INDEX IF NOT EXISTS idx_cache_resource
                ON cache_records (user_id, resource);

                CREATE TABLE IF NOT EXISTS sync_queue (
                    id TEXT PRIMARY KEY,
                    user_id TEXT NOT NULL,
                    operation TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'pending',
                    attempts INTEGER NOT NULL DEFAULT 0,
                    last_error TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_sync_pending
                ON sync_queue (user_id, status, created_at);

                CREATE TABLE IF NOT EXISTS sync_metadata (
                    user_id TEXT NOT NULL,
                    metadata_key TEXT NOT NULL,
                    metadata_value TEXT,
                    updated_at TEXT NOT NULL,
                    PRIMARY KEY (user_id, metadata_key)
                );
                """
            )

    def save_records(
        self,
        user_id: int | str,
        resource: str,
        records: list[dict[str, Any]],
    ) -> None:
        """Guarda o actualiza registros recibidos de la API."""

        now = self._now()

        with self._connect() as connection:
            for record in records:
                record_id = record.get("id")

                if record_id is None:
                    continue

                connection.execute(
                    """
                    INSERT INTO cache_records
                        (user_id, resource, record_id, payload, cached_at)
                    VALUES (?, ?, ?, ?, ?)
                    ON CONFLICT(user_id, resource, record_id)
                    DO UPDATE SET
                        payload = excluded.payload,
                        cached_at = excluded.cached_at
                    """,
                    (
                        str(user_id),
                        resource,
                        str(record_id),
                        json.dumps(record, ensure_ascii=False),
                        now,
                    ),
                )

    def get_records(
        self,
        user_id: int | str,
        resource: str,
    ) -> list[dict[str, Any]]:
        """Recupera los registros locales de un recurso."""

        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT payload
                FROM cache_records
                WHERE user_id = ? AND resource = ?
                ORDER BY record_id
                """,
                (str(user_id), resource),
            ).fetchall()

        return [json.loads(row["payload"]) for row in rows]

    def get_records_by_prefix(
        self,
        user_id: int | str,
        resource_prefix: str,
    ) -> list[dict[str, Any]]:
        """Recupera registros de recursos cuyo nombre comienza por un prefijo."""

        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT payload
                FROM cache_records
                WHERE user_id = ? AND resource LIKE ?
                ORDER BY resource, record_id
                """,
                (str(user_id), f"{resource_prefix}%"),
            ).fetchall()

        return [json.loads(row["payload"]) for row in rows]

    def clear_resource(
        self,
        user_id: int | str,
        resource: str,
    ) -> None:
        """Elimina la caché de un recurso para un usuario."""

        with self._connect() as connection:
            connection.execute(
                """
                DELETE FROM cache_records
                WHERE user_id = ? AND resource = ?
                """,
                (str(user_id), resource),
            )

    def set_metadata(
        self,
        user_id: int | str,
        key: str,
        value: str,
    ) -> None:
        """Guarda información de control por usuario."""

        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO sync_metadata
                    (user_id, metadata_key, metadata_value, updated_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(user_id, metadata_key)
                DO UPDATE SET
                    metadata_value = excluded.metadata_value,
                    updated_at = excluded.updated_at
                """,
                (str(user_id), key, value, self._now()),
            )

    def get_metadata(
        self,
        user_id: int | str,
        key: str,
    ) -> Optional[str]:
        """Consulta información de control."""

        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT metadata_value
                FROM sync_metadata
                WHERE user_id = ? AND metadata_key = ?
                """,
                (str(user_id), key),
            ).fetchone()

        return row["metadata_value"] if row else None

    def delete_metadata(
        self,
        user_id: int | str,
        key: str,
    ) -> None:
        """Elimina una única clave de metadatos de un usuario."""

        with self._connect() as connection:
            connection.execute(
                """
                DELETE FROM sync_metadata
                WHERE user_id = ? AND metadata_key = ?
                """,
                (str(user_id), key),
            )

    def enqueue(
        self,
        user_id: int | str,
        operation: str,
        payload: dict[str, Any],
    ) -> str:
        """Registra una operación pendiente con identificador único."""

        operation_id = str(uuid.uuid4())
        now = self._now()

        with self._connect() as connection:
            connection.execute(
                """
                INSERT INTO sync_queue (
                    id, user_id, operation, payload, status,
                    attempts, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, 'pending', 0, ?, ?)
                """,
                (
                    operation_id,
                    str(user_id),
                    operation,
                    json.dumps(payload, ensure_ascii=False),
                    now,
                    now,
                ),
            )

        return operation_id

    def get_pending_operations(
        self,
        user_id: int | str,
    ) -> list[dict[str, Any]]:
        """Obtiene operaciones pendientes en orden de creación."""

        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT *
                FROM sync_queue
                WHERE user_id = ? AND status IN ('pending', 'error')
                ORDER BY created_at
                """,
                (str(user_id),),
            ).fetchall()

        return [
            {
                **dict(row),
                "payload": json.loads(row["payload"]),
            }
            for row in rows
        ]

    def update_operation(
        self,
        operation_id: str,
        status: str,
        error: Optional[str] = None,
        increment_attempts: bool = False,
    ) -> None:
        """Actualiza el estado de una operación pendiente."""

        with self._connect() as connection:
            connection.execute(
                """
                UPDATE sync_queue
                SET status = ?,
                    last_error = ?,
                    attempts = attempts + ?,
                    updated_at = ?
                WHERE id = ?
                """,
                (
                    status,
                    error,
                    1 if increment_attempts else 0,
                    self._now(),
                    operation_id,
                ),
            )

    def delete_operation(self, operation_id: str) -> None:
        """Elimina una operación después de confirmar su sincronización."""

        with self._connect() as connection:
            connection.execute(
                "DELETE FROM sync_queue WHERE id = ?",
                (operation_id,),
            )

    def clear_user_data(self, user_id: int | str) -> None:
        """Elimina caché, cola y metadatos de un usuario."""

        with self._connect() as connection:
            connection.execute(
                "DELETE FROM cache_records WHERE user_id = ?",
                (str(user_id),),
            )
            connection.execute(
                "DELETE FROM sync_queue WHERE user_id = ?",
                (str(user_id),),
            )
            connection.execute(
                "DELETE FROM sync_metadata WHERE user_id = ?",
                (str(user_id),),
            )
