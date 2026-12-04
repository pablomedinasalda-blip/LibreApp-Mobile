"""Prueba de autenticación por perfil (admin / reader) contra la API LibreApp.

Uso (desde la raíz del proyecto, con el entorno virtual activado):

    python scripts/probar_autenticacion.py admin
    python scripts/probar_autenticacion.py reader

Las credenciales se piden de forma interactiva (la contraseña no se muestra).
Opcionalmente se pueden definir en la sesión de la terminal:

    LIBREAPP_ADMIN_EMAIL / LIBREAPP_ADMIN_PASSWORD
    LIBREAPP_READER_EMAIL / LIBREAPP_READER_PASSWORD

Peticiones que realiza (un único inicio de sesión por ejecución):

    POST /login                  crea el token de la prueba (fila en personal_access_tokens)
    GET  /me, /resumen, /books, /books?active=0, /books/0, /categories,
         /loans, /loans?status=estado-invalido, /departamentos
    POST /logout                 borra el token de la prueba
    GET  /me con el token ya revocado (debe responder 401)

Sanctum actualiza last_used_at del token en cada petición autenticada. No se
crean, editan ni eliminan libros, categorías, préstamos ni usuarios.

Seguridad:
- Nunca guarda credenciales ni tokens en disco y nunca los imprime.
- Solo muestra conteos, códigos HTTP y el rol; no muestra datos personales.
- Usa la URL de config.py (cambiable con LIBREAPP_API_URL).
"""

import asyncio
import getpass
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config  # noqa: E402
from services import Services  # noqa: E402
from services.api_client import (  # noqa: E402
    ApiClient,
    ApiError,
    NotFoundError,
    UnauthorizedError,
    ValidationError,
)

PROFILES = ("admin", "reader")


def read_credentials(profile: str) -> tuple[str, str]:
    prefix = f"LIBREAPP_{profile.upper()}"
    try:
        email = os.getenv(f"{prefix}_EMAIL") or input(f"Correo del usuario {profile}: ").strip()
        password = os.getenv(f"{prefix}_PASSWORD") or getpass.getpass(f"Contraseña del usuario {profile}: ")
    except EOFError:
        raise SystemExit("\nNo se recibieron credenciales.")
    if not email or not password:
        raise SystemExit("Debes indicar correo y contraseña.")
    return email, password


class Report:
    def __init__(self):
        self.failures = 0

    def check(self, label: str, ok: bool, detail: str = "") -> None:
        self.failures += 0 if ok else 1
        print(f"  {'OK   ' if ok else 'FALLA'} {label}{f' ({detail})' if detail else ''}")

    def error(self, label: str, error: ApiError) -> None:
        self.failures += 1
        print(f"  FALLA {label}: HTTP {error.status or '-'} {type(error).__name__} — {error.server_message or error.message}")


async def expect_error(report: Report, label: str, coro, error_type: type[ApiError]) -> None:
    """Comprueba que una petición de solo lectura devuelve el error esperado."""
    try:
        await coro
    except error_type as error:
        report.check(label, True, f"HTTP {error.status}")
    except ApiError as error:
        report.error(f"{label} (se esperaba {error_type.__name__})", error)
    else:
        report.check(label, False, "la API respondió correctamente cuando se esperaba un error")


async def run(profile: str) -> int:
    email, password = read_credentials(profile)
    services = Services()
    report = Report()
    token = None
    print(f"\nAPI: {config.API_BASE_URL}\nPerfil esperado: {profile}\n")

    try:
        print("1. POST /login")
        try:
            token, user = await services.auth.login(email, password)
        except ApiError as error:
            report.error("inicio de sesión", error)
            return 1
        finally:
            password = None
        report.check("token recibido", bool(token))
        report.check("rol del usuario", user.role == profile, f"recibido: {user.role}")

        print("2. GET /me")
        try:
            me = await services.auth.me()
            report.check("valida el token", me.id == user.id and me.role == profile, f"usuario #{me.id}, rol {me.role}")
        except ApiError as error:
            report.error("/me", error)

        print("3. GET /resumen")
        try:
            s = await services.dashboard.summary()
            report.check(
                "indicadores",
                True,
                f"libros {s.books.get('total')} (activos {s.books.get('active')}, inactivos {s.books.get('inactive')}), "
                f"categorías {s.categories.get('total')}, préstamos {s.loans.get('total')}, "
                f"usuarios {s.users.get('total')} (admin {s.users.get('administrators')})",
            )
            print(
                "       préstamos por estado: "
                + ", ".join(f"{k} {s.loans.get(k)}" for k in ("pending", "active", "overdue", "returned", "rejected"))
            )
        except ApiError as error:
            report.error("/resumen", error)

        print("4. GET /books")
        try:
            books = await services.books.list(per_page=config.MAX_PER_PAGE)
            report.check("listado", True, f"{books.total} libros visibles")
            if profile == "reader":
                report.check("el lector solo ve libros activos", all(b.active for b in books.items))
        except ApiError as error:
            report.error("/books", error)

        print("5. GET /books?active=0 (filtro que la API solo permite al administrador)")
        try:
            inactive = await services.books.list(per_page=config.MAX_PER_PAGE, active=False)
            if profile == "reader":
                report.check(
                    "la API ignora el filtro para el lector: no devuelve libros inactivos",
                    all(b.active for b in inactive.items),
                    f"{inactive.total} libros, todos activos",
                )
            else:
                report.check(
                    "el administrador puede consultar libros inactivos",
                    all(not b.active for b in inactive.items),
                    f"{inactive.total} libros inactivos",
                )
        except ApiError as error:
            report.error("/books?active=0", error)

        print("6. GET /categories")
        try:
            categories = await services.categories.list(per_page=config.MAX_PER_PAGE)
            report.check("listado", True, f"{categories.total} categorías")
        except ApiError as error:
            report.error("/categories", error)

        print("7. GET /loans")
        try:
            loans = await services.loans.list(per_page=config.MAX_PER_PAGE)
            report.check("listado", True, f"{loans.total} préstamos visibles")
            if profile == "reader":
                report.check("el lector solo ve sus préstamos", all(loan.user_id == user.id for loan in loans.items))
        except ApiError as error:
            report.error("/loans", error)

        print("8. GET /departamentos")
        try:
            departments = await services.departments.list()
            report.check("listado", len(departments) > 0, f"{len(departments)} departamentos")
        except ApiError as error:
            report.error("/departamentos", error)

        print("9. Errores controlados con peticiones de solo lectura")
        await expect_error(report, "GET /books/0 → libro inexistente", services.books.get(0), NotFoundError)
        await expect_error(
            report, "GET /loans?status=estado-invalido → validación", services.loans.list(status="estado-invalido"), ValidationError
        )
    finally:
        if token:
            print("10. POST /logout")
            await services.auth.logout()
            report.check("token local eliminado", services.client.token is None)

            print("11. GET /me con el token ya revocado")
            revoked = ApiClient()
            revoked.set_token(token)
            await expect_error(report, "el servidor rechaza el token revocado", revoked.get("/me"), UnauthorizedError)
            await revoked.close()
            token = None
        await services.client.close()

    print(f"\nResultado: {'correcto' if report.failures == 0 else f'{report.failures} comprobaciones fallidas'}")
    return 0 if report.failures == 0 else 1


def main() -> None:
    if len(sys.argv) != 2 or sys.argv[1] not in PROFILES:
        raise SystemExit(f"Uso: python {Path(__file__).name} {{{'|'.join(PROFILES)}}}")
    try:
        sys.exit(asyncio.run(run(sys.argv[1])))
    except KeyboardInterrupt:
        sys.exit("\nPrueba cancelada.")


if __name__ == "__main__":
    main()
