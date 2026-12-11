"""Pruebas de idempotencia y sincronización offline."""

import httpx
import pytest

from services.api_client import ApiClient, RequestTimeoutError
from services.local_database import LocalDatabase
from services.loans_service import LoansService
from services.sync_service import SyncService


class FakeLoansService:
    """Simula una API que procesa una solicitud aunque se pierda la respuesta."""

    def __init__(self):
        self.processed_keys = {}
        self.received_keys = []
        self.creation_count = 0
        self.first_attempt = True

    async def create(
        self,
        book_id,
        notes=None,
        idempotency_key=None,
    ):
        self.received_keys.append(idempotency_key)

        if idempotency_key not in self.processed_keys:
            self.creation_count += 1
            self.processed_keys[idempotency_key] = {
                "id": 100,
                "book_id": book_id,
                "notes": notes,
            }

        # El servidor ya procesó la solicitud, pero la respuesta se pierde.
        if self.first_attempt:
            self.first_attempt = False
            raise RequestTimeoutError()

        return self.processed_keys[idempotency_key]


@pytest.fixture
def local_db(tmp_path):
    database = LocalDatabase(tmp_path / "test_offline.sqlite")
    database.initialize()
    return database


@pytest.mark.asyncio
async def test_reintento_reutiliza_uuid_y_no_duplica_prestamo(local_db):
    user_id = 10
    operation_id = local_db.enqueue(
        user_id,
        "loans.create",
        {"book_id": 25, "notes": "Solicitud offline"},
    )

    fake_loans = FakeLoansService()
    sync = SyncService(local_db, fake_loans)

    # Primer intento: el servidor procesa, pero la respuesta se pierde.
    first_result = await sync.sync_pending(user_id)

    assert first_result["processed"] == 1
    assert first_result["synchronized"] == 0
    assert first_result["remaining"] == 1

    pending = local_db.get_pending_operations(user_id)
    assert len(pending) == 1
    assert pending[0]["id"] == operation_id
    assert pending[0]["status"] == "error"

    # Segundo intento: debe reutilizar exactamente el mismo UUID.
    second_result = await sync.sync_pending(user_id)

    assert second_result["processed"] == 1
    assert second_result["synchronized"] == 1
    assert second_result["remaining"] == 0

    assert fake_loans.received_keys == [operation_id, operation_id]
    assert fake_loans.creation_count == 1
    assert local_db.get_pending_operations(user_id) == []


@pytest.mark.asyncio
async def test_loans_service_envia_idempotency_key_y_conserva_bearer(monkeypatch):
    captured = []

    def handler(request):
        captured.append(request)
        return httpx.Response(
            201,
            json={"data": {"id": 123}},
        )

    client = ApiClient(
        base_url="https://api.test/api/v1",
        transport=httpx.MockTransport(handler),
    )
    client.set_token("token-de-prueba")

    # No necesitamos probar aquí el mapeo completo del modelo Loan.
    monkeypatch.setattr(
        "services.loans_service.Loan.from_json",
        lambda data: data,
    )

    service = LoansService(client)

    result = await service.create(
        25,
        "Solicitud offline",
        idempotency_key="uuid-de-prueba",
    )

    request = captured[0]

    assert result == {"id": 123}
    assert request.headers["Idempotency-Key"] == "uuid-de-prueba"
    assert request.headers["Authorization"] == "Bearer token-de-prueba"

    await client.close()


@pytest.mark.asyncio
async def test_creacion_exitosa_elimina_operacion_de_sqlite(local_db):
    user_id = 20
    operation_id = local_db.enqueue(
        user_id,
        "loans.create",
        {"book_id": 30, "notes": None},
    )

    class SuccessfulLoansService:
        def __init__(self):
            self.received_key = None

        async def create(
            self,
            book_id,
            notes=None,
            idempotency_key=None,
        ):
            self.received_key = idempotency_key
            return {"id": 200, "book_id": book_id}

    loans = SuccessfulLoansService()
    sync = SyncService(local_db, loans)

    result = await sync.sync_pending(user_id)

    assert loans.received_key == operation_id
    assert result["synchronized"] == 1
    assert result["remaining"] == 0
    assert local_db.get_pending_operations(user_id) == []
    assert local_db.get_metadata(user_id, "last_sync") is not None
