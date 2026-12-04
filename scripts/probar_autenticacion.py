"""Prueba de autenticación por perfil (admin / reader) contra la API LibreApp.

Uso (desde la raíz del proyecto, con el entorno virtual activado):

    python scripts/probar_autenticacion.py admin
    python scripts/probar_autenticacion.py reader

Las credenciales se piden de forma interactiva (la contraseña no se muestra).
Opcionalmente se pueden definir en la sesión de la terminal:

    LIBREAPP_ADMIN_EMAIL / LIBREAPP_ADMIN_PASSWORD
    LIBREAPP_READER_EMAIL / LIBREAPP_READER_PASSWORD

Seguridad:
- Nunca guarda credenciales ni tokens en disco y nunca los imprime.
- Solo realiza lecturas. Al final llama a POST /logout para revocar el token
  creado por la prueba.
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
from services.api_client import ApiError  # noqa: E402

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


async def run(profile: str) -> int:
    email, password = read_credentials(profile)
    services = Services()
    report = Report()
    print(f"\nAPI: {config.API_BASE_URL}\nPerfil esperado: {profile}\n")

    try:
        print("1. POST /login")
        try:
            _, user = await services.auth.login(email, password)
        except ApiError as error:
            report.error("inicio de sesión", error)
            return 1
        report.check("token recibido", bool(services.client.token))
        report.check("rol del usuario", user.role == profile, f"recibido: {user.role}")

        print("2. GET /me")
        try:
            me = await services.auth.me()
            report.check("valida el token", me.id == user.id, f"usuario #{me.id}")
        except ApiError as error:
            report.error("/me", error)

        print("3. GET /resumen")
        try:
            summary = await services.dashboard.summary()
            report.check("indicadores", True, f"libros: {summary.books.get('total')}, préstamos: {summary.loans.get('total')}")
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

        print("5. GET /categories")
        try:
            categories = await services.categories.list(per_page=config.MAX_PER_PAGE)
            report.check("listado", True, f"{categories.total} categorías")
        except ApiError as error:
            report.error("/categories", error)

        print("6. GET /loans")
        try:
            loans = await services.loans.list(per_page=config.MAX_PER_PAGE)
            report.check("listado", True, f"{loans.total} préstamos visibles")
            if profile == "reader":
                report.check("el lector solo ve sus préstamos", all(l.user_id == user.id for l in loans.items))
        except ApiError as error:
            report.error("/loans", error)
    finally:
        if services.client.token:
            print("7. POST /logout (revoca el token de la prueba)")
            await services.auth.logout()
            report.check("token local eliminado", services.client.token is None)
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
