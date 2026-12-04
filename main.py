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
from ui.components import LoadingIndicator, Sidebar, confirm_dialog, mobile_top_bar, show_message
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
class ScreenContext:
    services: Services
    user: User
    mobile: bool


@dataclass(frozen=True)
class Section:
    label: str
    icon: ft.IconData
    factory: Callable[[ScreenContext], ft.Control]
    roles: tuple[str, ...] = (ROLE_ADMIN, ROLE_READER)
    reader_label: Optional[str] = None

    def label_for(self, role: str) -> str:
        return self.reader_label if role == ROLE_READER and self.reader_label else self.label


# Mismos nombres e iconos (equivalentes de Material) que el menú de LibreApp Web.
# La interfaz adapta el menú al rol, pero la autorización real la aplica la API.
SECTIONS = [
    Section(
        "Dashboard",
        ft.Icons.HOME_OUTLINED,
        lambda c: DashboardScreen(user_name=c.user.name, admin=c.user.is_admin, mobile=c.mobile),
    ),
    Section(
        "Libros",
        ft.Icons.MENU_BOOK_OUTLINED,
        lambda c: BooksScreen(admin=c.user.is_admin, mobile=c.mobile),
        reader_label="Catálogo",
    ),
    Section(
        "Registrar libro",
        ft.Icons.LIBRARY_ADD_OUTLINED,
        lambda c: BookFormScreen(mobile=c.mobile),
        roles=(ROLE_ADMIN,),
    ),
    Section("Categorías", ft.Icons.GRID_VIEW, lambda c: CategoriesScreen(admin=c.user.is_admin, mobile=c.mobile)),
    Section(
        "Préstamos",
        ft.Icons.SWAP_HORIZ,
        lambda c: LoansScreen(admin=c.user.is_admin, mobile=c.mobile),
        reader_label="Mis préstamos",
    ),
    Section("Departamentos", ft.Icons.MAP_OUTLINED, lambda c: DepartmentsScreen(mobile=c.mobile)),
]


class LibreApp:
    """Controlador principal: sesión, navegación por rol, diseño responsive y tema."""

    def __init__(self, page: ft.Page):
        self.page = page
        self.services = Services()
        self.services.client.on_unauthorized = self.on_session_expired
        self.session = SessionStore()
        self.prefs = ft.SharedPreferences()
        self.body = ft.Container(expand=True)
        self.user: Optional[User] = None
        self.sections: list[Section] = []
        self.section_index = 0
        self.sidebar: Optional[Sidebar] = None
        self.content_holder: Optional[ft.Container] = None
        self.login_screen: Optional[LoginScreen] = None
        self.view = "loading"
        self.mobile = False
        self._logging_out = False

    async def start(self) -> None:
        page = self.page
        page.title = config.APP_NAME
        page.padding = 0
        page.spacing = 0
        saved_mode = await self.prefs.get(config.STORAGE_THEME_KEY)
        theme.apply_themes(page, ft.ThemeMode.DARK if saved_mode == "dark" else ft.ThemeMode.LIGHT)
        self.mobile = theme.is_mobile(page.width)
        page.on_resize = self.on_resize
        page.on_close = self.on_close
        page.add(ft.SafeArea(content=self.body, expand=True))
        await self.restore_session()

    @property
    def dark_mode(self) -> bool:
        return self.page.theme_mode == ft.ThemeMode.DARK

    # ---- sesión -------------------------------------------------------

    async def restore_session(self) -> None:
        self._clear_chrome()
        self.view = "loading"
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
            self.view = "error"
            self._show(
                SessionErrorScreen(
                    message=f"{error.message} No es posible confirmar si tu sesión sigue activa.",
                    mobile=self.mobile,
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

    async def confirm_logout(self, e=None) -> ft.AlertDialog:
        if self.page.drawer:
            await self.page.close_drawer()
        return confirm_dialog(
            self.page,
            title="Cerrar sesión",
            message="¿Quieres cerrar tu sesión en este dispositivo?",
            confirm_text="Cerrar sesión",
            on_confirm=self.logout,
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
        self.user = None
        self.view = "login"
        self._clear_chrome()
        self.login_screen = LoginScreen(
            services=self.services,
            on_success=self.on_login,
            on_toggle_theme=self.toggle_theme,
            notice=notice,
            mobile=self.mobile,
            dark_mode=self.dark_mode,
        )
        self._show(self.login_screen)

    def show_shell(self, user: User, index: int = 0) -> None:
        self.user = user
        self.view = "shell"
        self.sections = [s for s in SECTIONS if user.role in s.roles]
        self._build_shell(index)

    def _build_shell(self, index: int) -> None:
        """Escritorio/tablet: menú lateral fijo. Móvil: barra navy y menú desplegable."""
        user = self.user
        self.content_holder = ft.Container(expand=True, padding=theme.content_padding(self.page.width))
        self.sidebar = Sidebar(
            labels=[s.label_for(user.role) for s in self.sections],
            icons=[s.icon for s in self.sections],
            selected_index=index,
            user_name=user.name,
            user_email=user.email or "",
            role_label=ROLE_LABELS.get(user.role, user.role),
            dark_mode=self.dark_mode,
            fill_height=not self.mobile,
            on_select=self.on_select_section,
            on_logout=self.confirm_logout,
            on_toggle_theme=self.toggle_theme,
        )
        if self.mobile:
            self.page.appbar = mobile_top_bar(self.open_drawer, self.toggle_theme, self.dark_mode)
            self.page.drawer = ft.NavigationDrawer(bgcolor=theme.Palette.NAVY, controls=[self.sidebar])
            self.body.content = self.content_holder
        else:
            self.page.appbar = None
            self.page.drawer = None
            self.body.content = ft.Row(
                expand=True,
                spacing=0,
                vertical_alignment=ft.CrossAxisAlignment.STRETCH,
                controls=[self.sidebar, self.content_holder],
            )
        self.show_section(index)

    def show_section(self, index: int) -> None:
        self.section_index = index
        if self.sidebar:
            self.sidebar.select(index)
        context = ScreenContext(services=self.services, user=self.user, mobile=self.mobile)
        self.content_holder.content = self.sections[index].factory(context)
        self.page.update()

    def nav_labels(self) -> list[str]:
        """Etiquetas visibles del menú (las usan las pruebas)."""
        return [item.label for item in self.sidebar.items] if self.sidebar else []

    async def on_select_section(self, index: int) -> None:
        self.show_section(index)
        if self.page.drawer:
            await self.page.close_drawer()

    async def open_drawer(self, e=None) -> None:
        await self.page.show_drawer()

    def _show(self, control: ft.Control) -> None:
        self.body.content = control
        self.page.update()

    def _clear_chrome(self) -> None:
        self.page.appbar = None
        self.page.drawer = None
        self.sidebar = None
        self.content_holder = None

    # ---- diseño responsive y tema -------------------------------------

    def on_resize(self, e=None) -> None:
        mobile = theme.is_mobile(self.page.width)
        if mobile != self.mobile:
            self.mobile = mobile
            if self.view == "shell":
                self._build_shell(self.section_index)
                return
            if self.view == "login" and self.login_screen:
                self.login_screen.set_mobile(mobile)
        if self.view == "shell" and self.content_holder:
            self.content_holder.padding = theme.content_padding(self.page.width)
            self.content_holder.update()

    async def toggle_theme(self, e=None) -> None:
        dark = not self.dark_mode
        self.page.theme_mode = ft.ThemeMode.DARK if dark else ft.ThemeMode.LIGHT
        if self.view == "shell":
            self._build_shell(self.section_index)
        elif self.view == "login" and self.login_screen:
            self.login_screen._theme_button.icon = ft.Icons.LIGHT_MODE_OUTLINED if dark else ft.Icons.DARK_MODE_OUTLINED
            self.page.update()
        else:
            self.page.update()
        await self.prefs.set(config.STORAGE_THEME_KEY, "dark" if dark else "light")

    async def on_close(self, e) -> None:
        await self.services.client.close()


async def main(page: ft.Page) -> None:
    await LibreApp(page).start()


if __name__ == "__main__":
    ft.run(main)
