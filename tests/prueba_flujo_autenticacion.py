
"""Prueba funcional del flujo de autenticación con una API simulada.

Abre la app real de Flet y ejecuta el flujo completo contra un transporte
HTTP simulado. Incluye validación, errores, login por rol, restauración,
401, error del servidor, cierre de sesión online y offline, y conservación
de operaciones pendientes en SQLite.

No se conecta a producción ni usa credenciales reales.

Uso:
    python tests/prueba_flujo_autenticacion.py
"""

import json
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import flet as ft
import httpx

import config

config.STORAGE_TOKEN_KEY = "libreapp.token.pruebas"

import main as app_main
from services import Services
from services.api_client import ApiClient


USERS = {
    "admin@prueba.local": (
        "clave-admin",
        {
            "id": 1,
            "name": "Admin Prueba",
            "email": "admin@prueba.local",
            "role": "admin",
        },
    ),
    "lector@prueba.local": (
        "clave-lector",
        {
            "id": 2,
            "name": "Lector Prueba",
            "email": "lector@prueba.local",
            "role": "reader",
        },
    ),
}

SERVER_ERROR_TOKEN = "token-error-servidor"


class FakeApi:
    """Transporte HTTP simulado para las pruebas de autenticación."""

    def __init__(self):
        self.tokens: dict[str, dict] = {}
        self.calls: list[str] = []
        self.offline = False

    def handle(self, request: httpx.Request) -> httpx.Response:
        if self.offline:
            raise httpx.ConnectError("sin red", request=request)

        path = request.url.path.removeprefix("/api/v1")
        self.calls.append(f"{request.method} {path}")

        auth = request.headers.get("Authorization", "")
        token = (
            auth.removeprefix("Bearer ")
            if auth.startswith("Bearer ")
            else None
        )

        if path == "/login":
            body = json.loads(request.content or b"{}")

            errors = {
                key: [
                    f"The {key.replace('_', ' ')} field is required."
                ]
                for key in ("email", "password", "device_name")
                if not body.get(key)
            }

            if errors:
                return httpx.Response(
                    422,
                    json={
                        "message": "The given data was invalid.",
                        "errors": errors,
                    },
                )

            if body["email"] == "limite@prueba.local":
                return httpx.Response(
                    429,
                    json={"message": "Too Many Attempts."},
                    headers={"Retry-After": "42"},
                )

            user = USERS.get(body["email"])

            if not user or user[0] != body["password"]:
                return httpx.Response(
                    422,
                    json={"message": "Invalid credentials."},
                )

            new_token = f"{user[1]['id']}|token-{len(self.tokens)}"
            self.tokens[new_token] = user[1]

            return httpx.Response(
                200,
                json={
                    "message": "Login successful.",
                    "token": new_token,
                    "token_type": "Bearer",
                    "user": user[1],
                },
            )

        if token == SERVER_ERROR_TOKEN:
            return httpx.Response(
                500,
                json={"message": "Server Error"},
            )

        if path in ("/me", "/logout"):
            if token not in self.tokens:
                return httpx.Response(
                    401,
                    json={"message": "Unauthenticated."},
                )

            if path == "/me":
                return httpx.Response(
                    200,
                    json={"user": self.tokens[token]},
                )

            self.tokens.pop(token)

            return httpx.Response(
                200,
                json={"message": "Logout successful."},
            )

        return httpx.Response(
            404,
            json={"message": "Not Found"},
        )


results: list[tuple[bool, str]] = []


def check(label: str, ok: bool) -> None:
    results.append((bool(ok), label))


def drawer_labels(app: app_main.LibreApp) -> list[str]:
    return app.nav_labels()


async def run(page: ft.Page) -> None:
    api = FakeApi()

    app = app_main.LibreApp(page)

    app.services = Services(
        ApiClient(
            base_url="http://api-simulada/api/v1",
            transport=httpx.MockTransport(api.handle),
        )
    )

    app.services.client.on_unauthorized = app.on_session_expired

    try:
        await app.session.clear()
        await app.start()

        login = app.body.content

        check(
            "sin token guardado se muestra el login",
            type(login).__name__ == "LoginScreen"
            and app.sidebar is None,
        )

        calls = len(api.calls)

        await login._submit(None)

        check(
            "formulario vacío: errores locales sin llamar a la API",
            login._email.error
            and login._password.error
            and len(api.calls) == calls,
        )

        login._email.value = "correo-invalido"
        login._password.value = "x"

        await login._submit(None)

        check(
            "correo con formato inválido",
            login._email.error
            == "Ingresa un correo electrónico válido.",
        )

        login._email.value = "admin@prueba.local"
        login._password.value = "incorrecta"

        await login._submit(None)

        check(
            "422 credenciales inválidas → mensaje general",
            login._message.value
            == "Correo o contraseña incorrectos.",
        )

        login._email.value = "limite@prueba.local"
        login._password.value = "x"

        await login._submit(None)

        check(
            "429 → espera indicada por Retry-After",
            "42 segundos" in login._message.value,
        )

        api.offline = True

        login._email.value = "admin@prueba.local"
        login._password.value = "clave-admin"

        await login._submit(None)

        api.offline = False

        check(
            "sin conexión → mensaje y opción de reintentar",
            "No hay conexión" in login._message.value
            and not login._submit_button.disabled,
        )

        await login._submit(None)

        saved = await app.session.load_token()

        check(
            "login admin → token en almacenamiento seguro",
            saved in api.tokens,
        )

        check(
            "contraseña borrada del formulario tras el login",
            login._password.value == "",
        )

        check(
            "menú admin",
            drawer_labels(app)
            == [
                "Dashboard",
                "Libros",
                "Autores",
                "Categorías",
                "Préstamos",
                "Departamentos",
            ],
        )

        await app.restore_session()

        check(
            "reabrir la app: sesión restaurada con GET /me",
            app.view == "shell"
            and api.calls[-1] == "GET /me",
        )

        dialog = await app.confirm_logout()
        dialog.actions[0].on_click(None)

        check(
            "cancelar el diálogo de cierre mantiene la sesión",
            dialog.open is False and app.view == "shell",
        )

        await app.logout()

        check(
            "logout online: POST /logout, token revocado y borrado local",
            "POST /logout" in api.calls
            and saved not in api.tokens
            and await app.session.load_token() is None,
        )

        check(
            "logout online: vuelve al login con aviso",
            type(app.body.content).__name__ == "LoginScreen"
            and app.body.content.notice == "Sesión cerrada.",
        )

        # ---------------------------------------------------------
        # NUEVA PRUEBA: cierre de sesión sin conexión.
        # ---------------------------------------------------------

        login = app.body.content
        login._email.value = "lector@prueba.local"
        login._password.value = "clave-lector"

        await login._submit(None)

        reader_token = await app.session.load_token()

        check(
            "login lector antes de la prueba offline",
            reader_token in api.tokens
            and app.user is not None
            and app.user.id == 2,
        )

        check(
            "menú lector",
            drawer_labels(app)
            == [
                "Dashboard",
                "Catálogo",
                "Categorías",
                "Mis préstamos",
                "Departamentos",
            ],
        )

        check(
            "SQLite disponible para la prueba offline",
            app.local_db is not None,
        )

        pending_id = None

        if app.local_db is not None:
            pending_id = app.local_db.enqueue(
                user_id=2,
                operation="loans.create",
                payload={"book_id": 999},
            )

        check(
            "operación de préstamo de prueba registrada en SQLite",
            pending_id is not None
            and any(
                item["id"] == pending_id
                for item in app.local_db.get_pending_operations(2)
            ),
        )

        # Simular pérdida total de conexión.
        api.offline = True

        await app.logout()

        # Recuperar la conexión para continuar las demás pruebas.
        api.offline = False

        check(
            "logout offline: vuelve al login aunque la API no responda",
            type(app.body.content).__name__ == "LoginScreen"
            and app.body.content.notice == "Sesión cerrada.",
        )

        check(
            "logout offline: token eliminado del almacenamiento seguro",
            await app.session.load_token() is None,
        )

        check(
            "logout offline: token eliminado del cliente API",
            app.services.client.token is None,
        )

        check(
            "logout offline: usuario actual eliminado",
            app.services.auth.current_user is None
            and app.user is None,
        )

        check(
            "logout offline: usuario de sesión eliminado de SQLite",
            app.local_db is not None
            and app.local_db.get_metadata(0, "session_user") is None,
        )

        pending_after_logout = (
            app.local_db.get_pending_operations(2)
            if app.local_db is not None
            else []
        )

        check(
            "logout offline: operación pendiente conservada en SQLite",
            pending_id is not None
            and any(
                item["id"] == pending_id
                and item["operation"] == "loans.create"
                for item in pending_after_logout
            ),
        )

        # Volver a iniciar sesión para probar el caso 401.
        login = app.body.content
        login._email.value = "lector@prueba.local"
        login._password.value = "clave-lector"

        await login._submit(None)

        check(
            "nuevo login después del cierre offline",
            await app.session.load_token() is not None
            and app.view == "shell",
        )

        # El servidor revoca el token, por ejemplo, desde otro dispositivo.
        api.tokens.clear()

        try:
            await app.services.auth.me()
        except Exception:
            pass

        check(
            "401 en ruta protegida → sesión borrada y login con aviso",
            type(app.body.content).__name__ == "LoginScreen"
            and app.body.content.notice
            == app_main.SESSION_EXPIRED_NOTICE
            and await app.session.load_token() is None,
        )

        await app.session.save_token(SERVER_ERROR_TOKEN)

        await app.restore_session()

        check(
            "GET /me con 500 → pantalla Reintentar / Cerrar sesión",
            type(app.body.content).__name__ == "SessionErrorScreen",
        )

        await app.body.content.on_logout()

        check(
            "cerrar sesión desde esa pantalla → login y token borrado",
            type(app.body.content).__name__ == "LoginScreen"
            and await app.session.load_token() is None,
        )

    except Exception:
        results.append(
            (
                False,
                "error inesperado:\n" + traceback.format_exc(),
            )
        )

    finally:
        await app.session.clear()
        await page.window.close()


if __name__ == "__main__":
    ft.run(run)

    for ok, label in results:
        print(f"{'OK   ' if ok else 'FALLA'} {label}")

    passed = sum(ok for ok, _ in results)

    print(f"\n{passed}/{len(results)} comprobaciones correctas")

    sys.exit(
        0 if results and passed == len(results) else 1
    )
