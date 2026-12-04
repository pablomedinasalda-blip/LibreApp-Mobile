"""Punto de entrada de LibreApp Mobile."""

from dataclasses import dataclass
from typing import Callable, Optional

import flet as ft

import config
from models import ROLE_ADMIN, ROLE_READER, User
from services import Services
from services.api_client import ApiError, UnauthorizedError
from services.session_store import SessionStore
from ui import theme
from ui.components import LoadingIndicator, show_message
from ui.screens.book_form_screen import BookFormScreen
from ui.screens.books_screen import BooksScreen
from ui.screens.categories_screen import CategoriesScreen
from ui.screens.dashboard_screen import DashboardScreen
from ui.screens.departments_screen import DepartmentsScreen
from ui.screens.loans_screen import LoansScreen
from ui.screens.login_screen import LoginScreen
from ui.screens.session_error_screen import SessionErrorScreen

ROLE_LABELS = {ROLE_ADMIN: "Administrador", ROLE_READER: "Lector"}

SESSION_EXPIRED_NOTICE = "Tu sesión expiró o fue revocada. Inicia sesión nuevamente."


@dataclass(frozen=True)
class Section:
    label: str
    icon: ft.IconData
    factory: Callable[[Services], ft.Control]
    roles: tuple[str, ...] = (ROLE_ADMIN, ROLE_READER)
    reader_label: Optional[str] = None

    def label_for(self, role: str) -> str:
        return self.reader_label if role == ROLE_READER and self.reader_label else self.label


# La interfaz adapta el menú al rol, pero la autorización real la aplica la API.
SECTIONS = [
    Section("Panel", ft.Icons.DASHBOARD_OUTLINED, lambda s: DashboardScreen()),
    Section("Libros", ft.Icons.MENU_BOOK_OUTLINED, lambda s: BooksScreen(), reader_label="Catálogo"),
    Section("Registrar libro", ft.Icons.LIBRARY_ADD_OUTLINED, lambda s: BookFormScreen(), roles=(ROLE_ADMIN,)),
    Section("Categorías", ft.Icons.CATEGORY_OUTLINED, lambda s: CategoriesScreen()),
    Section("Préstamos", ft.Icons.ASSIGNMENT_OUTLINED, lambda s: LoansScreen(), reader_label="Mis préstamos"),
    Section("Departamentos", ft.Icons.MAP_OUTLINED, lambda s: DepartmentsScreen()),
]


class LibreApp:
    """Controlador principal: sesión, navegación por rol, tema y servicios."""

    def __init__(self, page: ft.Page):
        self.page = page
        self.services = Services()
        self.services.client.on_unauthorized = self.on_session_expired
        self.session = SessionStore()
        self.prefs = ft.SharedPreferences()
        self.body = ft.Container(expand=True, padding=16)
        self.theme_button = ft.IconButton(icon=ft.Icons.DARK_MODE_OUTLINED, tooltip="Cambiar tema", on_click=self.toggle_theme)
        self.sections: list[Section] = []
        self.drawer: Optional[ft.NavigationDrawer] = None
        self._logging_out = False

    async def start(self) -> None:
        page = self.page
        page.title = config.APP_NAME
        saved_mode = await self.prefs.get(config.STORAGE_THEME_KEY)
        theme.apply_themes(page, ft.ThemeMode.DARK if saved_mode == "dark" else ft.ThemeMode.LIGHT)
        self._sync_theme_icon()
        page.on_close = self.on_close
        page.add(ft.SafeArea(content=self.body, expand=True))
        await self.restore_session()

    # ---- sesión -------------------------------------------------------

    async def restore_session(self) -> None:
        self._set_chrome(user=None)
        self._show(ft.Column([ft.Container(height=48), LoadingIndicator(message="Verificando sesión...")]))
        try:
            token = await self.session.load_token()
        except Exception:
            token = None
        if not token:
            self.show_login()
            return
        try:
            user = await self.services.auth.restore(token)
        except UnauthorizedError:
            # on_session_expired ya limpió la sesión y mostró el login.
            return
        except ApiError as error:
            self._show(
                SessionErrorScreen(
                    message=f"{error.message} No es posible confirmar si tu sesión sigue activa.",
                    on_retry=self.restore_session,
                    on_logout=lambda: self.logout(saved_token=token),
                )
            )
            return
        self.show_shell(user)

    async def on_login(self, token: str, user: User) -> None:
        try:
            await self.session.save_token(token)
        except Exception:
            show_message(
                self.page,
                "No se pudo guardar la sesión en este dispositivo: tendrás que iniciar sesión al volver a abrir la app.",
                "warning",
            )
        self.show_shell(user)
        show_message(self.page, f"Bienvenido, {user.name}.", "success")

    async def on_session_expired(self) -> None:
        """Respuesta 401 en una ruta protegida: se borra la sesión y se vuelve al login."""
        if self._logging_out:
            return
        self.services.client.set_token(None)
        await self._clear_saved_token()
        self.show_login(notice=SESSION_EXPIRED_NOTICE)

    async def confirm_logout(self, e) -> None:
        async def accept(ev):
            self.page.pop_dialog()
            await self.logout()

        self.page.show_dialog(
            ft.AlertDialog(
                modal=True,
                title=ft.Text("Cerrar sesión"),
                content=ft.Text("¿Quieres cerrar tu sesión en este dispositivo?"),
                actions=[
                    ft.TextButton(content="Cancelar", on_click=lambda ev: self.page.pop_dialog()),
                    ft.FilledButton(content="Cerrar sesión", on_click=accept),
                ],
            )
        )

    async def logout(self, saved_token: Optional[str] = None) -> None:
        """Revoca el token en la API y lo borra localmente, aunque la API falle."""
        self._logging_out = True
        try:
            if saved_token and not self.services.client.token:
                self.services.client.set_token(saved_token)
            await self.services.auth.logout()
            await self._clear_saved_token()
        finally:
            self._logging_out = False
        self.show_login(notice="Sesión cerrada.")

    async def _clear_saved_token(self) -> None:
        try:
            await self.session.clear()
        except Exception:
            pass

    # ---- pantallas ----------------------------------------------------

    def show_login(self, notice: str = "") -> None:
        self._set_chrome(user=None)
        self._show(LoginScreen(services=self.services, on_success=self.on_login, notice=notice))

    def show_shell(self, user: User) -> None:
        self.sections = [s for s in SECTIONS if user.role in s.roles]
        self._set_chrome(user)
        self.show_section(0)

    def show_section(self, index: int) -> None:
        if self.drawer:
            self.drawer.selected_index = index
        self._show(self.sections[index].factory(self.services))

    def _show(self, control: ft.Control) -> None:
        self.body.content = control
        self.page.update()

    def _set_chrome(self, user: Optional[User]) -> None:
        """AppBar y menú lateral: solo existen con una sesión iniciada."""
        if user is None:
            self.drawer = None
            self.page.drawer = None
            self.page.appbar = ft.AppBar(title=ft.Text(config.APP_NAME), actions=[self.theme_button])
            return

        self.drawer = ft.NavigationDrawer(
            selected_index=0,
            on_change=self.on_drawer_change,
            controls=[
                ft.Container(
                    padding=ft.Padding.only(left=28, top=16, right=16, bottom=12),
                    content=ft.Column(
                        spacing=2,
                        controls=[
                            ft.Text(config.APP_NAME, size=20, weight=ft.FontWeight.BOLD),
                            ft.Text(user.name, weight=ft.FontWeight.W_600),
                            ft.Text(user.email or "", size=12),
                            ft.Container(
                                margin=ft.Margin.only(top=6),
                                padding=ft.Padding.symmetric(horizontal=8, vertical=2),
                                border_radius=12,
                                border=ft.Border.all(1, theme.INFO),
                                content=ft.Text(ROLE_LABELS.get(user.role, user.role), size=12, color=theme.INFO),
                            ),
                        ],
                    ),
                ),
                ft.Divider(),
                *[ft.NavigationDrawerDestination(label=s.label_for(user.role), icon=s.icon) for s in self.sections],
                ft.Divider(),
                ft.Container(
                    padding=ft.Padding.symmetric(horizontal=16),
                    content=ft.TextButton(content="Cerrar sesión", icon=ft.Icons.LOGOUT, on_click=self.confirm_logout),
                ),
            ],
        )
        self.page.drawer = self.drawer
        self.page.appbar = ft.AppBar(
            leading=ft.IconButton(icon=ft.Icons.MENU, tooltip="Menú", on_click=self.open_drawer),
            title=ft.Text(config.APP_NAME),
            actions=[self.theme_button],
        )

    async def open_drawer(self, e) -> None:
        await self.page.show_drawer()

    async def on_drawer_change(self, e) -> None:
        self.show_section(self.drawer.selected_index)
        await self.page.close_drawer()

    # ---- tema ---------------------------------------------------------

    async def toggle_theme(self, e) -> None:
        dark = self.page.theme_mode != ft.ThemeMode.DARK
        self.page.theme_mode = ft.ThemeMode.DARK if dark else ft.ThemeMode.LIGHT
        self._sync_theme_icon()
        self.page.update()
        await self.prefs.set(config.STORAGE_THEME_KEY, "dark" if dark else "light")

    def _sync_theme_icon(self) -> None:
        dark = self.page.theme_mode == ft.ThemeMode.DARK
        self.theme_button.icon = ft.Icons.LIGHT_MODE_OUTLINED if dark else ft.Icons.DARK_MODE_OUTLINED

    async def on_close(self, e) -> None:
        await self.services.client.close()


async def main(page: ft.Page) -> None:
    await LibreApp(page).start()


if __name__ == "__main__":
    ft.run(main)
