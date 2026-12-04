"""Prueba funcional del flujo de autenticación con una API simulada.

Abre la app real de Flet y ejecuta el flujo completo (validación, errores,
login por rol, restauración, 401, error del servidor y cierre de sesión)
contra un transporte HTTP simulado que reproduce las respuestas de
AuthController (`POST /login`, `GET /me`, `POST /logout`).

No se conecta a producción ni usa credenciales reales. Usa una clave propia
del almacenamiento seguro, así que no afecta a la sesión real de la app.

Uso (desde la raíz del proyecto, con el entorno virtual activado):

    python tests/prueba_flujo_autenticacion.py
"""

import asyncio
import json
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import flet as ft  # noqa: E402
import httpx  # noqa: E402

import config  # noqa: E402

config.STORAGE_TOKEN_KEY = "libreapp.token.pruebas"

import main as app_main  # noqa: E402
from services import Services  # noqa: E402
from services.api_client import ApiClient  # noqa: E402

# Cuentas ficticias que solo existen dentro de la API simulada.
USERS = {
    "admin@prueba.local": ("clave-admin", {"id": 1, "name": "Admin Prueba", "email": "admin@prueba.local", "role": "admin"}),
    "lector@prueba.local": ("clave-lector", {"id": 2, "name": "Lector Prueba", "email": "lector@prueba.local", "role": "reader"}),
}
SERVER_ERROR_TOKEN = "token-error-servidor"


class FakeApi:
    """Transporte simulado con las respuestas de AuthController."""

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
        token = auth.removeprefix("Bearer ") if auth.startswith("Bearer ") else None

        if path == "/login":
            body = json.loads(request.content or b"{}")
            errors = {k: [f"The {k.replace('_', ' ')} field is required."] for k in ("email", "password", "device_name") if not body.get(k)}
            if errors:
                return httpx.Response(422, json={"message": "The given data was invalid.", "errors": errors})
            if body["email"] == "limite@prueba.local":
                return httpx.Response(429, json={"message": "Too Many Attempts."}, headers={"Retry-After": "42"})
            user = USERS.get(body["email"])
            if not user or user[0] != body["password"]:
                return httpx.Response(422, json={"message": "Invalid credentials."})
            new_token = f"{user[1]['id']}|token-{len(self.tokens)}"
            self.tokens[new_token] = user[1]
            return httpx.Response(200, json={"message": "Login successful.", "token": new_token, "token_type": "Bearer", "user": user[1]})

        if token == SERVER_ERROR_TOKEN:
            return httpx.Response(500, json={"message": "Server Error"})
        if path in ("/me", "/logout"):
            if token not in self.tokens:
                return httpx.Response(401, json={"message": "Unauthenticated."})
            if path == "/me":
                return httpx.Response(200, json={"user": self.tokens[token]})
            self.tokens.pop(token)
            return httpx.Response(200, json={"message": "Logout successful."})
        return httpx.Response(404, json={"message": "Not Found"})


results: list[tuple[bool, str]] = []


def check(label: str, ok: bool) -> None:
    results.append((bool(ok), label))


def drawer_labels(app: app_main.LibreApp) -> list[str]:
    return app.nav_labels()


async def run(page: ft.Page) -> None:
    api = FakeApi()
    app = app_main.LibreApp(page)
    app.services = Services(ApiClient(base_url="http://api-simulada/api/v1", transport=httpx.MockTransport(api.handle)))
    app.services.client.on_unauthorized = app.on_session_expired
    try:
        await app.session.clear()
        await app.start()
        login = app.body.content
        check("sin token guardado se muestra el login", type(login).__name__ == "LoginScreen" and app.sidebar is None)

        calls = len(api.calls)
        await login._submit(None)
        check("formulario vacío: errores locales sin llamar a la API", login._email.error and login._password.error and len(api.calls) == calls)

        login._email.value, login._password.value = "correo-invalido", "x"
        await login._submit(None)
        check("correo con formato inválido", login._email.error == "Ingresa un correo electrónico válido.")

        login._email.value, login._password.value = "admin@prueba.local", "incorrecta"
        await login._submit(None)
        check("422 credenciales inválidas → mensaje general", login._message.value == "Correo o contraseña incorrectos.")

        login._email.value, login._password.value = "limite@prueba.local", "x"
        await login._submit(None)
        check("429 → espera indicada por Retry-After", "42 segundos" in login._message.value)

        api.offline = True
        login._email.value, login._password.value = "admin@prueba.local", "clave-admin"
        await login._submit(None)
        api.offline = False
        check("sin conexión → mensaje y opción de reintentar", "No hay conexión" in login._message.value and not login._submit_button.disabled)

        await login._submit(None)
        saved = await app.session.load_token()
        check("login admin → token en almacenamiento seguro", saved in api.tokens)
        check("contraseña borrada del formulario tras el login", login._password.value == "")
        check("menú admin", drawer_labels(app) == ["Dashboard", "Libros", "Registrar libro", "Categorías", "Préstamos", "Departamentos"])

        await app.restore_session()
        check("reabrir la app: sesión restaurada con GET /me", app.view == "shell" and api.calls[-1] == "GET /me")

        dialog = await app.confirm_logout()
        dialog.actions[0].on_click(None)  # botón «Cancelar»
        check("cancelar el diálogo de cierre de sesión lo cierra y mantiene la sesión", dialog.open is False and app.view == "shell")

        await app.logout()
        check(
            "logout: POST /logout + token revocado + borrado local",
            "POST /logout" in api.calls and saved not in api.tokens and await app.session.load_token() is None,
        )
        check("logout: vuelve al login con aviso", type(app.body.content).__name__ == "LoginScreen" and app.body.content.notice == "Sesión cerrada.")

        login = app.body.content
        login._email.value, login._password.value = "lector@prueba.local", "clave-lector"
        await login._submit(None)
        check("menú lector", drawer_labels(app) == ["Dashboard", "Catálogo", "Categorías", "Mis préstamos", "Departamentos"])

        api.tokens.clear()  # el servidor revoca el token (por ejemplo, desde otro dispositivo)
        try:
            await app.services.auth.me()
        except Exception:
            pass
        check(
            "401 en ruta protegida → sesión borrada y login con aviso",
            type(app.body.content).__name__ == "LoginScreen"
            and app.body.content.notice == app_main.SESSION_EXPIRED_NOTICE
            and await app.session.load_token() is None,
        )

        await app.session.save_token(SERVER_ERROR_TOKEN)
        await app.restore_session()
        check("GET /me con 500 al reabrir → pantalla Reintentar / Cerrar sesión", type(app.body.content).__name__ == "SessionErrorScreen")

        await app.body.content.on_logout()
        check("cerrar sesión desde esa pantalla → login y token borrado", type(app.body.content).__name__ == "LoginScreen" and await app.session.load_token() is None)
    except Exception:
        results.append((False, "error inesperado:\n" + traceback.format_exc()))
    finally:
        await app.session.clear()
        await page.window.close()


if __name__ == "__main__":
    ft.run(run)
    for ok, label in results:
        print(f"{'OK   ' if ok else 'FALLA'} {label}")
    passed = sum(ok for ok, _ in results)
    print(f"\n{passed}/{len(results)} comprobaciones correctas")
    sys.exit(0 if results and passed == len(results) else 1)
