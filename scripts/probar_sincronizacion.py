"""Prueba de sincronización web ↔ móvil contra la API real (pensada para producción).

Uso (desde la raíz del proyecto, con el entorno virtual activado):

    python scripts/probar_sincronizacion.py
    python scripts/probar_sincronizacion.py --con-web   # añade el paso manual web → móvil

Pide las credenciales de un administrador y de un lector de forma interactiva
(una sola vez cada una; la contraseña no se muestra). También acepta las
variables de la sesión LIBREAPP_ADMIN_EMAIL / _PASSWORD y LIBREAPP_READER_EMAIL / _PASSWORD.

Qué comprueba:

1. Móvil → web: crea con la API un autor, una categoría y un libro con portada,
   todos con el prefijo «PRUEBA-SYNC», y verifica que la web pública
   (/catalogo y /catalogo/{id}) los muestra. Al desactivar el libro desde la
   API, la web deja de mostrarlo (404).
2. Portadas: la API devuelve una URL firmada y temporal que descarga la imagen.
3. Préstamos entre roles: el lector solicita el libro, el administrador lo ve,
   lo rechaza y el lector lo elimina; el historial registra cada paso.
4. Web → móvil (solo lectura): cada libro de la primera página de /catalogo
   existe en la API con el mismo título.
5. Web → móvil (opcional, --con-web): el script muestra un nombre; lo creas
   como categoría en la web y la API debe verla. El script la elimina después.

Limpieza: al terminar (o si algo falla) elimina el préstamo, el libro (y su
portada del bucket), la categoría y el autor de prueba, y cierra ambas sesiones.
No modifica ni elimina ningún otro registro. No imprime credenciales, tokens
ni datos personales.
"""

import asyncio
import base64
import getpass
import html
import os
import re
import sys
import uuid
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config  # noqa: E402
from services import Services  # noqa: E402
from services.api_client import ApiClient, ApiError, NotFoundError  # noqa: E402

TAG = f"PRUEBA-SYNC-{uuid.uuid4().hex[:6]}"
# PNG de 1×1 píxel: portada mínima válida para la validación del backend.
PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII=")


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

    def check(self, label: str, ok: bool, detail: str = "") -> bool:
        self.failures += 0 if ok else 1
        print(f"  {'OK   ' if ok else 'FALLA'} {label}{f' ({detail})' if detail else ''}")
        return ok

    def error(self, label: str, error: Exception) -> None:
        self.failures += 1
        if isinstance(error, ApiError):
            print(f"  FALLA {label}: HTTP {error.status or '-'} — {error.message}")
        else:
            print(f"  FALLA {label}: {type(error).__name__}: {error}")


async def login(profile: str) -> Services:
    email, password = read_credentials(profile)
    services = Services(ApiClient(timeout=30))
    try:
        _, user = await services.auth.login(email, password)
    except ApiError as error:
        await services.client.close()
        raise SystemExit(f"No se pudo iniciar sesión como {profile}: {error.message}")
    finally:
        password = None
    if user.role != profile:
        await services.auth.logout()
        raise SystemExit(f"La cuenta indicada como {profile} tiene rol {user.role}.")
    return services


async def run(with_web: bool) -> int:
    report = Report()
    web = httpx.AsyncClient(base_url=config.WEB_URL, timeout=30, follow_redirects=True)
    print(f"\nAPI: {config.API_BASE_URL}\nWeb: {config.WEB_URL}\nPrefijo de los registros de prueba: {TAG}\n")

    admin = await login("admin")
    reader = None
    created: dict = {}
    try:
        reader = await login("reader")

        print("1. Móvil → web: catálogo")
        created["author"] = await admin.authors.create({"name": f"{TAG} Autora", "nationality": "Colombiana"})
        created["category"] = await admin.categories.create({"name": f"{TAG} Categoría", "slug": TAG.lower()})
        created["book"] = book = await admin.books.create(
            {
                "title": f"{TAG} Libro",
                "isbn": f"{TAG}-1",
                "author_id": created["author"].id,
                "category_id": created["category"].id,
                "year": 2026,
                "copies_total": 1,
                "copies_available": 1,
                "active": True,
            },
            cover=("portada-prueba.png", PNG, "image/png"),
        )
        report.check("autor, categoría y libro creados desde la API", True, f"libro #{book.id}")

        listing = await web.get("/catalogo", params={"search": TAG})
        report.check("/catalogo?search= muestra el libro", listing.status_code == 200 and book.title in html.unescape(listing.text))
        detail = await web.get(f"/catalogo/{book.id}")
        page = html.unescape(detail.text)
        report.check(
            "/catalogo/{id} muestra título, autor y categoría",
            detail.status_code == 200 and all(t in page for t in (book.title, created["author"].name, created["category"].name)),
            f"HTTP {detail.status_code}",
        )
        found = await reader.books.list(search=TAG)
        report.check("el lector ve el libro en la API", [b.id for b in found.items] == [book.id])

        print("2. Portada firmada")
        if report.check("la API devuelve cover_url", bool(book.cover_url)):
            image = await httpx.AsyncClient(timeout=30).get(book.cover_url)
            report.check(
                "la URL temporal descarga la imagen",
                image.status_code == 200 and image.headers.get("content-type", "").startswith("image/"),
                f"HTTP {image.status_code}, {image.headers.get('content-type', '-')}",
            )
            report.check("la URL está firmada", "X-Amz-Signature=" in book.cover_url or "Signature=" in book.cover_url)

        print("3. Préstamos entre roles")
        me = await reader.auth.me()
        loan = created["loan"] = await reader.loans.create(book.id, f"{TAG} solicitud")
        report.check("el lector solicita el libro (pending)", loan.status == "pending", f"préstamo #{loan.id}")
        pending = await admin.loans.list(search=TAG, status="pending")
        report.check("el administrador ve la solicitud con su filtro", [l.id for l in pending.items] == [loan.id])
        report.check("la solicitud trae el usuario correcto", pending.items[0].user_id == me.id if pending.items else False)
        rejected = await admin.loans.reject(loan.id)
        report.check("el administrador la rechaza", rejected.status == "rejected")
        mine = await reader.loans.get(loan.id)
        report.check("el lector ve el rechazo", mine.status == "rejected")
        events = [e.type for e in await reader.loans.events(loan.id)]
        report.check("historial: creado → rechazado", events == ["created", "rejected"], ", ".join(events))
        await reader.loans.delete(loan.id)
        created.pop("loan")
        report.check("el lector elimina la solicitud rechazada", True)

        print("4. Estado del libro: la web respeta los cambios de la API")
        await admin.books.update(book.id, {"active": False})
        hidden = await web.get(f"/catalogo/{book.id}")
        report.check("libro desactivado → /catalogo/{id} responde 404", hidden.status_code == 404, f"HTTP {hidden.status_code}")
        report.check("el lector ya no lo ve en la API", (await reader.books.list(search=TAG)).total == 0)

        print("5. Web → móvil: primera página de /catalogo")
        catalog = await web.get("/catalogo")
        ids = list(dict.fromkeys(int(i) for i in re.findall(r"/catalogo/(\d+)", catalog.text)))
        mismatches = []
        for book_id in ids:
            try:
                api_book = await reader.books.get(book_id)
                if api_book.title not in html.unescape(catalog.text):
                    mismatches.append(book_id)
            except NotFoundError:
                mismatches.append(book_id)
        report.check(
            "los libros publicados en la web existen en la API con el mismo título",
            bool(ids) and not mismatches,
            f"{len(ids)} libros comparados" + (f", diferencias: {mismatches}" if mismatches else ""),
        )

        if with_web:
            print("6. Web → móvil: categoría creada en la web")
            name = f"{TAG} Web"
            input(f"  Crea en la web (Categorías → Nueva) la categoría «{name}» y pulsa Enter... ")
            web_category = await admin.categories.list(search=name)
            if report.check("la API ve la categoría creada en la web", web_category.total == 1):
                created["web_category"] = web_category.items[0]
                report.check("el lector también la ve", (await reader.categories.list(search=name)).total == 1)
    except EOFError:
        report.check("confirmación del paso en la web", False, "no se recibió la confirmación")
    except ApiError as error:
        report.error("petición a la API", error)
    except httpx.HTTPError as error:
        report.error("petición a la web", error)
    finally:
        print("Limpieza")
        cleanup = [
            ("loan", lambda o: reader.loans.delete(o.id)),
            ("book", lambda o: admin.books.delete(o.id)),
            ("category", lambda o: admin.categories.delete(o.id)),
            ("web_category", lambda o: admin.categories.delete(o.id)),
            ("author", lambda o: admin.authors.delete(o.id)),
        ]
        for key, delete in cleanup:
            if key in created:
                try:
                    await delete(created[key])
                    report.check(f"eliminado: {key} #{created[key].id}", True)
                except ApiError as error:
                    report.error(f"eliminar {key} #{created[key].id} (revísalo a mano)", error)
        if "book" in created:
            gone = await web.get(f"/catalogo/{created['book'].id}")
            report.check("el libro eliminado ya no existe en la web", gone.status_code == 404)
        for services in (admin, reader):
            if services:
                await services.auth.logout()
                await services.client.close()
        await web.aclose()

    print(f"\nResultado: {'correcto' if report.failures == 0 else f'{report.failures} comprobaciones fallidas'}")
    return 0 if report.failures == 0 else 1


def main() -> None:
    args = sys.argv[1:]
    if args not in ([], ["--con-web"]):
        raise SystemExit(f"Uso: python {Path(__file__).name} [--con-web]")
    try:
        sys.exit(asyncio.run(run(with_web=bool(args))))
    except KeyboardInterrupt:
        sys.exit("\nPrueba cancelada. Revisa en la web si quedaron registros con el prefijo PRUEBA-SYNC.")


if __name__ == "__main__":
    main()
