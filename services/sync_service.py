
"""Sincronización de operaciones pendientes entre SQLite y LibreApp API."""

import asyncio
from datetime import datetime, timezone

from services.api_client import (
    ApiError,
    ConnectionFailedError,
    RequestTimeoutError,
    UnauthorizedError,
)


class SyncService:
    """Procesa operaciones pendientes guardadas en SQLite."""

    def __init__(self, local_db, loans_service):
        self.local_db = local_db
        self.loans_service = loans_service
        self._lock = asyncio.Lock()

    async def sync_pending(self, user_id: int | str) -> dict[str, int]:
        """Envía las operaciones pendientes del usuario a la API."""

        result = {
            "processed": 0,
            "synchronized": 0,
            "failed": 0,
            "remaining": 0,
        }

        async with self._lock:
            operations = self.local_db.get_pending_operations(user_id)

            for item in operations:
                # Este UUID se conserva en SQLite durante los reintentos.
                operation_id = item["id"]
                operation = item["operation"]
                payload = item["payload"]

                result["processed"] += 1

                try:
                    if operation == "loans.create":
                        book_id = payload.get("book_id")

                        if book_id is None:
                            self.local_db.update_operation(
                                operation_id,
                                "failed",
                                "La solicitud no contiene book_id.",
                                increment_attempts=True,
                            )
                            result["failed"] += 1
                            continue

                        await self.loans_service.create(
                            int(book_id),
                            payload.get("notes"),
                            idempotency_key=str(operation_id),
                        )

                    else:
                        self.local_db.update_operation(
                            operation_id,
                            "failed",
                            f"Operación no reconocida: {operation}",
                            increment_attempts=True,
                        )
                        result["failed"] += 1
                        continue

                    # La API confirmó la operación. Ya puede eliminarse de SQLite.
                    self.local_db.delete_operation(operation_id)
                    result["synchronized"] += 1

                except (
                    ConnectionFailedError,
                    RequestTimeoutError,
                ) as error:
                    self.local_db.update_operation(
                        operation_id,
                        "error",
                        error.message,
                        increment_attempts=True,
                    )
                    # Si no hay conexión, detener el procesamiento.
                    break

                except UnauthorizedError as error:
                    self.local_db.update_operation(
                        operation_id,
                        "error",
                        error.message,
                        increment_attempts=True,
                    )
                    # La sesión debe revisarse antes de continuar.
                    break

                except ApiError as error:
                    permanent = (
                        error.status is not None
                        and 400 <= error.status < 500
                        and error.status != 429
                    )

                    self.local_db.update_operation(
                        operation_id,
                        "failed" if permanent else "error",
                        error.message,
                        increment_attempts=True,
                    )
                    result["failed"] += 1

                    if not permanent:
                        break

            result["remaining"] = len(
                self.local_db.get_pending_operations(user_id)
            )

            if result["synchronized"] > 0:
                self.local_db.set_metadata(
                    user_id,
                    "last_sync",
                    datetime.now(timezone.utc).isoformat(),
                )

        return result
