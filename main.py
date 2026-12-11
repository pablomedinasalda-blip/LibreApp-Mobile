
"""Punto de entrada de LibreApp Mobile."""

import json
from pathlib import Path
from typing import Optional

import flet as ft

import config
from models import ROLE_ADMIN, ROLE_READER, User
from ui.navigation import ScreenContext, Section, sections_for
from services import Services
from services.api_client import (
    ApiError,
    UnauthorizedError,
    ConnectionFailedError,
    RequestTimeoutError,
)
from services.session_store import SessionStore
from services.local_database import LocalDatabase
from services.sync_service import SyncService
from ui import theme
from ui.components import (
    LoadingIndicator,
    Sidebar,
    confirm_dialog,
    mobile_top_bar,
    show_message,
)
from ui.screens.login_screen import LoginScreen
from ui.screens.session_error_screen import SessionErrorScreen

ROLE_LABELS = {
    ROLE_ADMIN: "Administrador",
    ROLE_READER: "Lector",
}

SESSION_EXPIRED_NOTICE = (
    "Tu sesión expiró o fue revocada. Inicia sesión nuevamente."
)


class LibreApp:
    """Controlador principal de LibreApp Mobile."""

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

        # Servicios locales.
        self.storage_paths = None
        self.connectivity = None
        self.local_db: Optional[LocalDatabase] = None
        self.sync_service: Optional[SyncService] = None

        self.network_types = []
        self.has_network = False
        self._sync_running = False

    async def start(self) -> None:
        page = self.page

        # Inicializar servicios nativos de Flet.
        self.storage_paths = ft.StoragePaths()
        self.connectivity = ft.Connectivity(
            on_change=self.on_connectivity_change
        )

        # Crear SQLite en el directorio privado de la aplicación.
        database_directory = (
            await self.storage_paths.get_application_support_directory()
        )
        database_path = Path(database_directory) / "libreapp.db"

        self.local_db = LocalDatabase(database_path)
        self.local_db.initialize()

        print("[DATABASE] SQLite inicializada:", database_path)

        # Crear servicio de sincronización.
        self.sync_service = SyncService(
            self.local_db,
            self.services.loans,
        )

        print("[SYNC] Servicio de sincronización inicializado.")

        # Consultar conectividad inicial.
        self.network_types = await self.connectivity.get_connectivity()
        self.has_network = self._detect_network(self.network_types)

        print("[NETWORK] Conexión inicial:", self.has_network)
        print("[NETWORK] Tipos:", self.network_types)

        # Configuración visual.
        page.title = config.APP_NAME
        page.padding = 0
        page.spacing = 0

        saved_mode = await self.prefs.get(config.STORAGE_THEME_KEY)

        theme.apply_themes(
            page,
            ft.ThemeMode.DARK
            if saved_mode == "dark"
            else ft.ThemeMode.LIGHT,
        )

        self.mobile = theme.is_mobile(page.width)
        page.on_resize = self.on_resize
        page.on_close = self.on_close
        page.add(ft.SafeArea(content=self.body, expand=True))

        await self.restore_session()

    @staticmethod
    def _detect_network(network_types: list) -> bool:
        """Comprueba si el dispositivo informa alguna interfaz de red."""

        return any(
            connection in (
                ft.ConnectivityType.WIFI,
                ft.ConnectivityType.MOBILE,
                ft.ConnectivityType.ETHERNET,
                ft.ConnectivityType.VPN,
                ft.ConnectivityType.OTHER,
            )
            for connection in network_types
        )

    async def on_connectivity_change(
        self,
        e: ft.ConnectivityChangeEvent,
    ) -> None:
        """Actualiza la conectividad y activa la sincronización al reconectar."""

        previous_network = self.has_network

        self.network_types = e.connectivity
        self.has_network = self._detect_network(self.network_types)

        print("[NETWORK] Cambio de conexión:", self.has_network)
        print("[NETWORK] Tipos:", self.network_types)

        # Sincronizar solamente cuando se detecta una reconexión.
        if (
            self.has_network
            and not previous_network
            and self.user is not None
        ):
            print("[SYNC] Conexión recuperada. Iniciando sincronización.")

            self.page.run_task(
                self.sync_pending_operations
            )

    async def sync_pending_operations(self) -> None:
        """Envía a la API las operaciones pendientes del usuario."""

        if self._sync_running:
            print("[SYNC] Ya existe una sincronización en ejecución.")
            return

        if self.user is None:
            print("[SYNC] No hay usuario autenticado.")
            return

        if self.local_db is None or self.sync_service is None:
            print("[SYNC] Los servicios locales no están disponibles.")
            return

        if not self.has_network:
            print("[SYNC] No hay conexión de red.")
            return

        self._sync_running = True

        try:
            print(
                "[SYNC] Procesando operaciones del usuario:",
                self.user.id,
            )

            result = await self.sync_service.sync_pending(
                self.user.id
            )

            print("[SYNC] Resultado:", result)

            synchronized = result.get("synchronized", 0)
            failed = result.get("failed", 0)
            remaining = result.get("remaining", 0)

            if synchronized:
                show_message(
                    self.page,
                    (
                        f"Se sincronizaron {synchronized} "
                        "operación(es) pendiente(s)."
                    ),
                    "success",
                )

            if failed:
                show_message(
                    self.page,
                    (
                        f"No se pudieron sincronizar {failed} "
                        "operación(es). Revisa los datos."
                    ),
                    "warning",
                )

            if remaining:
                print(
                    "[SYNC] Operaciones que continúan pendientes:",
                    remaining,
                )

            # Actualizar el aviso local si la pantalla de préstamos
            # está abierta.
            if self.content_holder is not None:
                screen = self.content_holder.content

                refresh_alert = getattr(
                    screen,
                    "_refresh_local_queue_alert",
                    None,
                )

                if refresh_alert is not None:
                    await refresh_alert()

        except ApiError as error:
            print(
                "[SYNC] Error de API:",
                type(error).__name__,
                error.message,
            )

        except Exception as error:
            print(
                "[SYNC] Error inesperado:",
                type(error).__name__,
                str(error),
            )

        finally:
            self._sync_running = False

    @property
    def dark_mode(self) -> bool:
        return self.page.theme_mode == ft.ThemeMode.DARK

    # ---- sesión -------------------------------------------------------

    def _save_session_user(self, user: User) -> None:
        """Guarda los datos básicos del usuario para restaurar la sesión offline."""

        if self.local_db is None:
            return

        user_data = {
            "id": user.id,
            "name": user.name,
            "email": user.email,
            "role": user.role,
            "loans_count": user.loans_count,
        }

        self.local_db.set_metadata(
            0,
            "session_user",
            json.dumps(user_data, ensure_ascii=False),
        )

        print("[SESSION] Usuario guardado en SQLite.")

    def _load_session_user(self) -> Optional[User]:
        """Recupera el usuario guardado localmente."""

        if self.local_db is None:
            print("[SESSION] SQLite no está inicializada.")
            return None

        cached_user = self.local_db.get_metadata(
            0,
            "session_user",
        )

        if not cached_user:
            print("[SESSION] No existe usuario guardado en SQLite.")
            return None

        user_data = json.loads(cached_user)
        user = User.from_json(user_data)

        print("[SESSION] Usuario recuperado desde SQLite:", user.email)

        return user

    def _clear_cached_session_user(self) -> None:
        """Elimina únicamente la copia local del usuario de la sesión."""

        if self.local_db is None:
            return

        try:
            self.local_db.delete_metadata(0, "session_user")
            print("[SESSION] Usuario de sesión eliminado de SQLite.")

        except Exception as error:
            print(
                "[SESSION] ERROR AL ELIMINAR USUARIO DE SQLITE:",
                type(error).__name__,
                str(error),
            )

    async def restore_session(self) -> None:
        """Recupera la sesión segura y permite restaurarla sin Internet."""

        self._clear_chrome()
        self.view = "loading"

        self._show(
            ft.Column([
                ft.Container(height=48),
                LoadingIndicator(message="Verificando sesión..."),
            ])
        )

        # PASO 1: recuperar el token del almacenamiento seguro.
        print("[SESSION] Intentando recuperar token de SecureStorage...")

        try:
            token = await self.session.load_token()

            print(
                "[SESSION] Resultado de SecureStorage:",
                "Token encontrado" if token else "No hay token guardado",
            )

        except Exception as error:
            print(
                "[SESSION] ERROR AL LEER SECURE STORAGE:",
                type(error).__name__,
                str(error),
            )

            self.view = "error"

            self._show(
                SessionErrorScreen(
                    message=(
                        "No se pudo recuperar la sesión guardada "
                        "en este dispositivo.\n\n"
                        f"Error: {type(error).__name__}: {error}"
                    ),
                    mobile=self.mobile,
                    on_retry=self.restore_session,
                    on_logout=lambda: self.show_login(
                        notice="Puedes intentar iniciar sesión nuevamente."
                    ),
                )
            )
            return

        # PASO 2: si no existe token, mostrar inicio de sesión.
        if not token:
            print("[SESSION] No existe token. Mostrando inicio de sesión.")
            self.show_login()
            return

        # PASO 3: validar el token con el servidor.
        print("[SESSION] Intentando validar token con la API...")

        try:
            user = await self.services.auth.restore(token)

            print("[SESSION] Token validado correctamente.")

        except UnauthorizedError:
            print("[SESSION] El servidor rechazó el token.")
            return

        except (ConnectionFailedError, RequestTimeoutError) as error:
            print(
                "[SESSION] API no disponible:",
                type(error).__name__,
                str(error),
            )

            # Sin conexión: recuperar usuario desde SQLite.
            try:
                user = self._load_session_user()

                if user is not None:
                    self.services.client.set_token(token)
                    self.services.auth.current_user = user

                    print("[SESSION] Sesión restaurada usando SQLite.")

                    self.show_shell(user)

                    show_message(
                        self.page,
                        (
                            "Sesión restaurada sin conexión. "
                            "Algunos datos pueden estar desactualizados."
                        ),
                        "warning",
                    )
                    return

            except (
                ValueError,
                TypeError,
                KeyError,
                json.JSONDecodeError,
            ) as cache_error:
                print(
                    "[SESSION] ERROR AL RECUPERAR USUARIO DE SQLITE:",
                    type(cache_error).__name__,
                    str(cache_error),
                )

            self.view = "error"

            self._show(
                SessionErrorScreen(
                    message=(
                        f"{error.message} "
                        "No hay una sesión local disponible "
                        "para acceder sin conexión."
                    ),
                    mobile=self.mobile,
                    on_retry=self.restore_session,
                    on_logout=lambda: self.logout(saved_token=token),
                )
            )
            return

        except ApiError as error:
            print(
                "[SESSION] ERROR DE API:",
                type(error).__name__,
                str(error),
            )

            self.view = "error"

            self._show(
                SessionErrorScreen(
                    message=(
                        f"{error.message} "
                        "No es posible confirmar si tu sesión sigue activa."
                    ),
                    mobile=self.mobile,
                    on_retry=self.restore_session,
                    on_logout=lambda: self.logout(saved_token=token),
                )
            )
            return

        # PASO 4: actualizar copia local del usuario.
        try:
            self._save_session_user(user)

        except Exception as error:
            print(
                "[SESSION] No se pudo actualizar usuario en SQLite:",
                type(error).__name__,
                str(error),
            )

        self.show_shell(user)

    async def on_login(self, token: str, user: User) -> None:
        """Guarda el token seguro y la copia local del usuario."""

        print("[SESSION] Inicio de sesión exitoso. Guardando token...")

        try:
            await self.session.save_token(token)
            print("[SESSION] Token guardado en SecureStorage.")

        except Exception as error:
            print(
                "[SESSION] ERROR AL GUARDAR TOKEN:",
                type(error).__name__,
                str(error),
            )

            show_message(
                self.page,
                (
                    "No se pudo guardar la sesión en este dispositivo: "
                    "tendrás que iniciar sesión al volver a abrir la app."
                ),
                "warning",
            )

        try:
            self._save_session_user(user)

        except Exception as error:
            print(
                "[SESSION] ERROR AL GUARDAR USUARIO EN SQLITE:",
                type(error).__name__,
                str(error),
            )

            show_message(
                self.page,
                (
                    "No se pudo guardar la información de la sesión "
                    "para el acceso offline."
                ),
                "warning",
            )

        self.show_shell(user)

        show_message(
            self.page,
            f"Bienvenido, {user.name}.",
            "success",
        )

    async def on_session_expired(self) -> None:
        """Borra la sesión ante una respuesta 401."""

        if self._logging_out:
            return

        print("[SESSION] Sesión expirada o revocada.")

        self.services.client.set_token(None)
        self.services.auth.current_user = None

        await self._clear_saved_token()
        self._clear_cached_session_user()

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
        """Cierra la sesión local aunque no haya conexión con la API."""

        self._logging_out = True

        try:
            if saved_token and not self.services.client.token:
                self.services.client.set_token(saved_token)

            try:
                await self.services.auth.logout()

            except Exception as error:
                print(
                    "[SESSION] No se pudo completar el cierre remoto:",
                    type(error).__name__,
                    str(error),
                )

            finally:
                # La limpieza local no depende de que responda la API.
                await self._clear_saved_token()
                self._clear_cached_session_user()

                self.services.client.set_token(None)
                self.services.auth.current_user = None

        finally:
            self._logging_out = False

        self.show_login(notice="Sesión cerrada.")

    async def _clear_saved_token(self) -> None:
        try:
            await self.session.clear()
            print("[SESSION] Token eliminado de SecureStorage.")

        except Exception as error:
            print(
                "[SESSION] ERROR AL ELIMINAR TOKEN:",
                type(error).__name__,
                str(error),
            )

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
        self.sections = sections_for(user)
        self._build_shell(index)

        # Intentar sincronizar al entrar con sesión válida y conexión.
        if self.has_network:
            self.page.run_task(
                self.sync_pending_operations
            )

    def _build_shell(self, index: int) -> None:
        """Escritorio/tablet: menú lateral fijo. Móvil: barra y menú desplegable."""

        user = self.user

        self.content_holder = ft.Container(
            expand=True,
            padding=theme.content_padding(self.page.width),
        )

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
            self.page.appbar = mobile_top_bar(
                self.open_drawer,
                self.toggle_theme,
                self.dark_mode,
            )

            self.page.drawer = ft.NavigationDrawer(
                bgcolor=theme.Palette.NAVY,
                controls=[self.sidebar],
            )

            self.body.content = self.content_holder

        else:
            self.page.appbar = None
            self.page.drawer = None

            self.body.content = ft.Row(
                expand=True,
                spacing=0,
                vertical_alignment=ft.CrossAxisAlignment.STRETCH,
                controls=[
                    self.sidebar,
                    self.content_holder,
                ],
            )

        self.show_section(index)

    def show_section(self, index: int) -> None:
        self.section_index = index

        if self.sidebar:
            self.sidebar.select(index)

        context = ScreenContext(
            services=self.services,
            user=self.user,
            mobile=self.mobile,
            navigate=self.navigate_to,
            local_db=self.local_db,
        )

        self.content_holder.content = self.sections[index].factory(context)
        self.page.update()

    def navigate_to(self, label: str) -> None:
        """Abre la sección del menú con esa etiqueta."""

        labels = [
            s.label_for(self.user.role)
            for s in self.sections
        ]

        if label in labels:
            self.show_section(labels.index(label))

    def nav_labels(self) -> list[str]:
        """Etiquetas visibles del menú (las usan las pruebas)."""

        return (
            [item.label for item in self.sidebar.items]
            if self.sidebar
            else []
        )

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
            self.content_holder.padding = theme.content_padding(
                self.page.width
            )
            self.content_holder.update()

    async def toggle_theme(self, e=None) -> None:
        dark = not self.dark_mode

        self.page.theme_mode = (
            ft.ThemeMode.DARK
            if dark
            else ft.ThemeMode.LIGHT
        )

        if self.view == "shell":
            self._build_shell(self.section_index)

        elif self.view == "login" and self.login_screen:
            self.login_screen._theme_button.icon = (
                ft.Icons.LIGHT_MODE_OUTLINED
                if dark
                else ft.Icons.DARK_MODE_OUTLINED
            )
            self.page.update()

        else:
            self.page.update()

        await self.prefs.set(
            config.STORAGE_THEME_KEY,
            "dark" if dark else "light",
        )

    async def on_close(self, e) -> None:
        await self.services.client.close()


async def main(page: ft.Page) -> None:
    await LibreApp(page).start()


if __name__ == "__main__":
    ft.run(main)
