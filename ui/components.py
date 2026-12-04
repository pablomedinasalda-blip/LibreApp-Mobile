"""Componentes visuales reutilizables con la identidad de LibreApp Web.

Todas las pantallas se construyen con estos componentes y con las constantes
de ``ui.theme``; ninguna pantalla define colores ni medidas propias.
"""

from dataclasses import field
from typing import Awaitable, Callable, Optional

import flet as ft

from ui import theme
from ui.theme import Palette, Radius, Size, Space

# ------------------------------------------------------------- tipografía


def page_title(value: str, size: int = Size.PAGE_TITLE) -> ft.Text:
    return ft.Text(value, size=size, weight=ft.FontWeight.W_800, color=theme.TITLE)


def section_title(value: str) -> ft.Text:
    return ft.Text(value, size=Size.SECTION, weight=ft.FontWeight.W_800, color=theme.TITLE)


def body_text(value: str, **kwargs) -> ft.Text:
    return ft.Text(value, size=Size.BODY, color=theme.TEXT, **kwargs)


def muted_text(value: str, size: int = Size.SMALL, **kwargs) -> ft.Text:
    return ft.Text(value, size=size, color=theme.MUTED, **kwargs)


def eyebrow(value: str) -> ft.Text:
    """Etiqueta dorada en mayúsculas (BIENVENIDO A LIBREAPP, MENÚ PRINCIPAL)."""
    return ft.Text(
        value.upper(),
        size=Size.EYEBROW,
        weight=ft.FontWeight.W_700,
        color=Palette.GOLD,
        style=ft.TextStyle(letter_spacing=1.5),
    )


# ------------------------------------------------------------- superficies


def card(content: ft.Control, mobile: bool = False, **kwargs) -> ft.Container:
    """Tarjeta blanca con borde y sombra (.libre-card / tarjetas del dashboard)."""
    return ft.Container(
        content=content,
        padding=Space.CARD_MOBILE if mobile else Space.CARD,
        bgcolor=theme.SURFACE,
        border=ft.Border.all(1, theme.BORDER),
        border_radius=Radius.CARD,
        shadow=theme.Shadow.CARD,
        **kwargs,
    )


def icon_tile(icon: ft.IconData, size: int = 40) -> ft.Container:
    """Icono sobre fondo dorado suave (tarjetas de estadísticas del dashboard)."""
    return ft.Container(
        width=size,
        height=size,
        border_radius=11,
        bgcolor=theme.ACCENT_SOFT,
        alignment=ft.Alignment.CENTER,
        content=ft.Icon(icon, size=size * 0.52, color=theme.ACCENT_ON_SOFT),
    )


@ft.control
class PageHeader(ft.Container):
    """Encabezado de página en tarjeta blanca (.libre-page-header de la web)."""

    title: str = ""
    subtitle: str = ""
    mobile: bool = False

    def init(self):
        self.padding = Space.CONTENT_MOBILE if self.mobile else ft.Padding.symmetric(horizontal=28, vertical=24)
        self.bgcolor = theme.SURFACE
        self.border = ft.Border.all(1, theme.BORDER)
        self.border_radius = Radius.CARD
        self.shadow = theme.Shadow.CARD
        self.content = ft.Column(
            spacing=Space.XS,
            controls=[
                page_title(self.title, size=Size.PAGE_TITLE - (4 if self.mobile else 0)),
                *([muted_text(self.subtitle)] if self.subtitle else []),
            ],
        )


@ft.control
class HeroBanner(ft.Container):
    """Banner con degradado navy → azul (bienvenida del dashboard y catálogo)."""

    eyebrow_text: str = ""
    title: str = ""
    subtitle: str = ""
    mobile: bool = False

    def init(self):
        self.padding = Space.XXL if self.mobile else 32
        self.border_radius = Radius.HERO
        self.gradient = theme.HERO_GRADIENT
        self.shadow = theme.Shadow.HERO
        self.content = ft.Column(
            spacing=Space.S,
            controls=[
                eyebrow(self.eyebrow_text),
                ft.Text(
                    self.title,
                    size=Size.HERO - (5 if self.mobile else 0),
                    weight=ft.FontWeight.W_800,
                    color=Palette.WHITE,
                ),
                *([ft.Text(self.subtitle, size=Size.BODY, color=Palette.HERO_SUBTITLE)] if self.subtitle else []),
            ],
        )


@ft.control
class StatusBadge(ft.Container):
    """Estado de préstamo con los colores de los badges de la web."""

    status: str = ""

    def init(self):
        label, background, foreground = theme.LOAN_STATUS_STYLES.get(self.status, (self.status, Palette.NEUTRAL_BG, Palette.NEUTRAL_TEXT))
        self.padding = ft.Padding.symmetric(horizontal=11, vertical=6)
        self.border_radius = Radius.BADGE
        self.bgcolor = background
        self.content = ft.Text(label, size=11, weight=ft.FontWeight.W_800, color=foreground)


# ----------------------------------------------------------------- botones


def _button_style(bgcolor, color, border_color=None, radius: int = Radius.BUTTON) -> ft.ButtonStyle:
    return ft.ButtonStyle(
        bgcolor=bgcolor,
        color=color,
        icon_color=color,
        shape=ft.RoundedRectangleBorder(radius=radius),
        padding=ft.Padding.symmetric(horizontal=20, vertical=14),
        side=ft.BorderSide(width=1, color=border_color) if border_color else None,
        text_style=ft.TextStyle(size=Size.NAV, weight=ft.FontWeight.W_700, font_family=theme.FONT_FAMILY),
        elevation=0,
    )


def primary_button(text: str, on_click=None, icon: Optional[ft.IconData] = None, **kwargs) -> ft.FilledButton:
    """Botón navy (.libre-btn-primary)."""
    return ft.FilledButton(content=text, icon=icon, on_click=on_click, style=_button_style(ft.Colors.PRIMARY, ft.Colors.ON_PRIMARY), **kwargs)


def gold_button(text: str, on_click=None, icon: Optional[ft.IconData] = None, **kwargs) -> ft.FilledButton:
    """Botón dorado (.libre-btn-gold)."""
    return ft.FilledButton(content=text, icon=icon, on_click=on_click, style=_button_style(Palette.GOLD, Palette.NAVY), **kwargs)


def secondary_button(text: str, on_click=None, icon: Optional[ft.IconData] = None, **kwargs) -> ft.OutlinedButton:
    """Botón blanco con borde (.libre-btn-secondary)."""
    return ft.OutlinedButton(
        content=text, icon=icon, on_click=on_click, style=_button_style(theme.SURFACE, theme.TEXT, theme.BORDER), **kwargs
    )


def danger_button(text: str, on_click=None, icon: Optional[ft.IconData] = None, **kwargs) -> ft.FilledButton:
    """Botón rojo (.libre-btn-danger)."""
    return ft.FilledButton(content=text, icon=icon, on_click=on_click, style=_button_style(Palette.DANGER, Palette.WHITE), **kwargs)


def link_button(text: str, url: Optional[str] = None, on_click=None) -> ft.TextButton:
    """Enlace azul en negrita, como los enlaces del login web."""
    return ft.TextButton(
        content=text,
        url=url,
        on_click=on_click,
        style=ft.ButtonStyle(
            color=ft.Colors.TERTIARY,
            text_style=ft.TextStyle(size=Size.SMALL + 1, weight=ft.FontWeight.W_700, font_family=theme.FONT_FAMILY),
        ),
    )


# --------------------------------------------------------------- formularios


def labeled_field(label: str, control: ft.Control) -> ft.Column:
    """Etiqueta en negrita sobre el campo, como en los formularios de la web."""
    return ft.Column(
        spacing=Space.S,
        horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
        controls=[ft.Text(label, size=Size.LABEL + 1, weight=ft.FontWeight.W_600, color=theme.TITLE), control],
    )


def text_field(**kwargs) -> ft.TextField:
    """Campo con el estilo de los formularios de la web (gris claro, radio 12)."""
    defaults = dict(
        border_radius=Radius.INPUT,
        filled=True,
        border_color=ft.Colors.OUTLINE,
        focused_border_color=Palette.BLUE,
        focused_border_width=2,
        text_size=Size.BODY,
        cursor_color=Palette.BLUE,
    )
    defaults.update(kwargs)
    return ft.TextField(**defaults)


# --------------------------------------------------------- estados y avisos


@ft.control
class LoadingIndicator(ft.Row):
    """Indicador de carga con mensaje."""

    message: str = "Cargando..."

    def init(self):
        self.alignment = ft.MainAxisAlignment.CENTER
        self.controls = [
            ft.ProgressRing(width=20, height=20, stroke_width=2.5, color=Palette.GOLD),
            muted_text(self.message, size=Size.NAV),
        ]


@ft.control
class InfoNotice(ft.Container):
    """Aviso dentro de una tarjeta: icono dorado, título y texto."""

    icon: ft.IconData = ft.Icons.INFO_OUTLINE
    title: str = ""
    message: str = ""
    mobile: bool = False

    def init(self):
        notice = card(
            ft.Row(
                spacing=Space.L,
                vertical_alignment=ft.CrossAxisAlignment.START,
                controls=[
                    icon_tile(self.icon),
                    ft.Column(
                        expand=True,
                        spacing=Space.XS,
                        controls=[
                            ft.Text(self.title, size=Size.BODY + 1, weight=ft.FontWeight.W_800, color=theme.TITLE),
                            muted_text(self.message, size=Size.NAV),
                        ],
                    ),
                ],
            ),
            mobile=self.mobile,
        )
        self.content = notice.content
        for attr in ("padding", "bgcolor", "border", "border_radius", "shadow"):
            setattr(self, attr, getattr(notice, attr))


@ft.control
class PendingScreen(ft.Column):
    """Pantalla de un módulo aún no implementado, con la estructura de la web.

    No muestra datos ficticios: solo el encabezado de la sección, un aviso y
    los endpoints de la API que usará el módulo.
    """

    title: str = ""
    subtitle: str = ""
    icon: ft.IconData = ft.Icons.CONSTRUCTION
    description: str = ""
    endpoints: list[str] | None = None
    mobile: bool = False
    show_header: bool = True
    # Contenido opcional de la sección (por ejemplo, el banner de bienvenida).
    lead: list[ft.Control] | None = field(default=None, metadata={"skip": True})

    def init(self):
        self.spacing = Space.XL if not self.mobile else Space.L
        self.scroll = ft.ScrollMode.AUTO
        self.expand = True
        # Encabezados, banners y tarjetas ocupan todo el ancho, como en la web.
        self.horizontal_alignment = ft.CrossAxisAlignment.STRETCH
        endpoint_rows = [
            ft.Row(
                spacing=Space.S,
                controls=[
                    ft.Icon(ft.Icons.CIRCLE, size=6, color=Palette.GOLD),
                    ft.Text(e, size=Size.SMALL, font_family="monospace", color=theme.TEXT, selectable=True),
                ],
            )
            for e in self.endpoints or []
        ]
        self.controls = [
            *([PageHeader(title=self.title, subtitle=self.subtitle, mobile=self.mobile)] if self.show_header else []),
            *(self.lead or []),
            InfoNotice(icon=self.icon, title="Módulo en desarrollo", message=self.description, mobile=self.mobile),
            *(
                [
                    card(
                        ft.Column(
                            spacing=Space.S,
                            controls=[
                                ft.Text("Endpoints de la API", size=Size.BODY, weight=ft.FontWeight.W_800, color=theme.TITLE),
                                *endpoint_rows,
                            ],
                        ),
                        mobile=self.mobile,
                    )
                ]
                if endpoint_rows
                else []
            ),
        ]


# ------------------------------------------------------- menú y navegación


@ft.control
class BrandMark(ft.Row):
    """Marca: cuadrado dorado con «L», LIBREAPP y Biblioteca Virtual."""

    show_description: bool = True

    def init(self):
        self.spacing = 13
        self.controls = [
            ft.Container(
                width=44,
                height=44,
                border_radius=Radius.BRAND_ICON,
                bgcolor=Palette.GOLD,
                alignment=ft.Alignment.CENTER,
                content=ft.Text("L", size=24, weight=ft.FontWeight.W_800, color=Palette.NAVY),
            ),
            ft.Column(
                spacing=2,
                controls=[
                    brand_name(),
                    *([ft.Text("Biblioteca Virtual", size=Size.CAPTION, color=Palette.SIDEBAR_SUBTITLE)] if self.show_description else []),
                ],
            ),
        ]


def brand_name(size: int = Size.BRAND) -> ft.Text:
    return ft.Text(
        "LIBREAPP", size=size, weight=ft.FontWeight.W_800, color=Palette.WHITE, style=ft.TextStyle(letter_spacing=1.5)
    )


@ft.control
class NavItem(ft.Container):
    """Elemento del menú lateral (.libre-nav-link): activo en azul con borde dorado."""

    label: str = ""
    icon: ft.IconData = ft.Icons.CIRCLE
    selected: bool = False
    on_select: Callable[[], Awaitable[None]] | None = field(default=None, metadata={"skip": True})

    def init(self):
        self.border_radius = Radius.NAV
        self.padding = ft.Padding.symmetric(horizontal=15, vertical=13)
        self.margin = ft.Margin.symmetric(vertical=3)
        self.ink = False
        self.on_click = self._click
        self.on_hover = self._hover
        self.content = ft.Row(
            spacing=13,
            controls=[
                ft.Icon(self.icon, size=20, color=Palette.GOLD),
                ft.Text(
                    self.label,
                    size=Size.NAV,
                    weight=ft.FontWeight.W_700 if self.selected else ft.FontWeight.W_500,
                    color=Palette.WHITE if self.selected else Palette.SIDEBAR_TEXT,
                ),
            ],
        )
        self._apply_state(hover=False)

    def set_selected(self, selected: bool) -> None:
        self.selected = selected
        label = self.content.controls[1]
        label.weight = ft.FontWeight.W_700 if selected else ft.FontWeight.W_500
        label.color = Palette.WHITE if selected else Palette.SIDEBAR_TEXT
        self._apply_state(hover=False)

    def _apply_state(self, hover: bool) -> None:
        self.bgcolor = Palette.BLUE if (self.selected or hover) else None
        self.border = ft.Border.only(left=ft.BorderSide(width=4, color=Palette.GOLD)) if self.selected else None

    def _hover(self, e):
        self._apply_state(hover=e.data in (True, "true"))
        self.update()

    async def _click(self, e):
        if self.on_select:
            await self.on_select()


@ft.control
class Sidebar(ft.Container):
    """Menú lateral navy de LibreApp Web.

    En escritorio se muestra fijo a la izquierda; en móvil, el mismo
    componente se coloca dentro del NavigationDrawer.
    """

    labels: list[str] | None = None
    icons: list[ft.IconData] | None = None
    selected_index: int = 0
    user_name: str = ""
    user_email: str = ""
    role_label: str = ""
    dark_mode: bool = False
    fill_height: bool = True
    on_select: Callable[[int], Awaitable[None]] | None = field(default=None, metadata={"skip": True})
    on_logout: Callable[..., Awaitable[None]] | None = field(default=None, metadata={"skip": True})
    on_toggle_theme: Callable[..., Awaitable[None]] | None = field(default=None, metadata={"skip": True})

    def init(self):
        self.width = theme.SIDEBAR_WIDTH
        self.bgcolor = Palette.NAVY
        self.shadow = theme.Shadow.SIDEBAR if self.fill_height else None
        line = ft.Border.only(bottom=ft.BorderSide(width=1, color=Palette.SIDEBAR_LINE))
        self.items = [
            NavItem(label=label, icon=icon, selected=i == self.selected_index, on_select=self._selector(i))
            for i, (label, icon) in enumerate(zip(self.labels or [], self.icons or []))
        ]
        menu = ft.Column(spacing=0, controls=self.items)
        bottom = ft.Container(
            padding=ft.Padding.symmetric(horizontal=16, vertical=20),
            border=ft.Border.only(top=ft.BorderSide(width=1, color=Palette.SIDEBAR_LINE)),
            content=ft.Column(
                spacing=Space.XS,
                controls=[
                    ft.Text(self.user_name, size=Size.NAV, weight=ft.FontWeight.W_700, color=Palette.WHITE),
                    ft.Text(self.user_email, size=Size.CAPTION, color=Palette.SIDEBAR_MUTED),
                    ft.Container(
                        margin=ft.Margin.only(top=6),
                        padding=ft.Padding.symmetric(horizontal=10, vertical=3),
                        border_radius=Radius.BADGE,
                        bgcolor=ft.Colors.with_opacity(0.18, Palette.GOLD),
                        content=ft.Text(self.role_label, size=11, weight=ft.FontWeight.W_800, color=Palette.GOLD),
                    ),
                    ft.Container(height=Space.S),
                    NavItem(
                        label="Modo claro" if self.dark_mode else "Modo oscuro",
                        icon=ft.Icons.LIGHT_MODE_OUTLINED if self.dark_mode else ft.Icons.DARK_MODE_OUTLINED,
                        on_select=self._toggle_theme,
                    ),
                    ft.Container(
                        margin=ft.Margin.only(top=6),
                        border=ft.Border.all(1, Palette.SIDEBAR_BUTTON_BORDER),
                        border_radius=Radius.NAV,
                        padding=ft.Padding.symmetric(horizontal=15, vertical=12),
                        on_click=self._logout,
                        content=ft.Row(
                            spacing=Space.S,
                            controls=[
                                ft.Icon(ft.Icons.LOGOUT, size=18, color=Palette.WHITE),
                                ft.Text("Cerrar sesión", size=Size.NAV, weight=ft.FontWeight.W_600, color=Palette.WHITE),
                            ],
                        ),
                    ),
                ],
            ),
        )
        self.content = ft.Column(
            spacing=0,
            expand=self.fill_height,
            controls=[
                ft.Container(padding=ft.Padding.symmetric(horizontal=22, vertical=25), border=line, content=BrandMark()),
                ft.Container(
                    padding=ft.Padding.only(left=22, right=22, top=25, bottom=12),
                    content=ft.Text(
                        "MENÚ PRINCIPAL",
                        size=Size.MENU_LABEL,
                        weight=ft.FontWeight.W_700,
                        color=Palette.GOLD,
                        style=ft.TextStyle(letter_spacing=1.5),
                    ),
                ),
                ft.Container(
                    padding=ft.Padding.symmetric(horizontal=13),
                    expand=self.fill_height,
                    content=ft.Column(spacing=0, scroll=ft.ScrollMode.AUTO, controls=[menu]),
                ),
                bottom,
            ],
        )

    def select(self, index: int) -> None:
        """Marca la sección activa (azul con borde dorado) sin reconstruir el menú."""
        self.selected_index = index
        for i, item in enumerate(self.items):
            item.set_selected(i == index)

    def _selector(self, index: int):
        async def select():
            if self.on_select:
                await self.on_select(index)

        return select

    async def _toggle_theme(self):
        if self.on_toggle_theme:
            await self.on_toggle_theme()

    async def _logout(self, e):
        if self.on_logout:
            await self.on_logout(e)


def mobile_top_bar(on_menu, on_toggle_theme, dark_mode: bool) -> ft.AppBar:
    """Barra superior navy de la web en móvil: marca y botón dorado ☰."""
    return ft.AppBar(
        bgcolor=Palette.NAVY,
        toolbar_height=64,
        automatically_imply_leading=False,
        title=brand_name(size=Size.BRAND),
        actions=[
            ft.IconButton(
                icon=ft.Icons.LIGHT_MODE_OUTLINED if dark_mode else ft.Icons.DARK_MODE_OUTLINED,
                icon_color=Palette.WHITE,
                tooltip="Cambiar tema",
                on_click=on_toggle_theme,
            ),
            ft.Container(
                margin=ft.Margin.only(right=Space.L, left=Space.XS),
                content=ft.IconButton(
                    icon=ft.Icons.MENU,
                    icon_color=Palette.NAVY,
                    bgcolor=Palette.GOLD,
                    tooltip="Abrir menú",
                    style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=8)),
                    on_click=on_menu,
                ),
            ),
        ],
    )


# ------------------------------------------------------ mensajes y diálogos


def show_message(page: ft.Page, message: str, kind: str = "info") -> None:
    """SnackBar con los colores de estado de la web: info, success, error, warning."""
    colors = {"success": theme.SUCCESS, "error": theme.ERROR, "warning": theme.WARNING, "info": Palette.NAVY}
    page.show_dialog(ft.SnackBar(content=ft.Text(message, color=Palette.WHITE), bgcolor=colors.get(kind, Palette.NAVY)))


def confirm_dialog(
    page: ft.Page,
    title: str,
    message: str,
    confirm_text: str,
    on_confirm: Callable[[], Awaitable[None]],
    danger: bool = False,
) -> ft.AlertDialog:
    """Diálogo de confirmación con botones de la web (cancelar + acción)."""

    def close(e=None):
        close_dialog(page, dialog)

    async def accept(e):
        close()
        await on_confirm()

    action = danger_button if danger else primary_button
    dialog = ft.AlertDialog(
        modal=True,
        title=ft.Text(title),
        content=ft.Text(message),
        actions_alignment=ft.MainAxisAlignment.END,
        actions=[secondary_button("Cancelar", on_click=close), action(confirm_text, on_click=accept)],
    )
    page.show_dialog(dialog)
    return dialog


def close_dialog(page: ft.Page, dialog: ft.DialogControl) -> None:
    """Cierra ese diálogo en concreto (pop_dialog cerraría el último abierto, que puede ser un SnackBar)."""
    dialog.open = False
    page.update()
