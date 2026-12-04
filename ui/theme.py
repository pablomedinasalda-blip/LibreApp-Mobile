"""Sistema visual de LibreApp Mobile.

Los valores provienen del frontend de LibreApp Web (``resources/css/app.css``,
``layouts/app.blade.php``, ``layouts/navigation.blade.php``,
``layouts/guest.blade.php``, ``auth/login.blade.php`` y ``dashboard.blade.php``)
para que la app móvil conserve la misma identidad gráfica. Las pantallas no
definen colores ni medidas propias: usan las constantes de este módulo.

Los colores que deben adaptarse al tema claro/oscuro se expresan con roles de
Material (``ft.Colors.PRIMARY``, ``ft.Colors.SURFACE``...), que se resuelven con
los esquemas definidos aquí. Los colores de marca (menú navy, banner, fondo del
login) son iguales en ambos temas, como en la web.
"""

import flet as ft

# ---------------------------------------------------------------- tipografía

FONT_FAMILY = "Figtree"
FONTS = {FONT_FAMILY: "fonts/Figtree-VariableFont_wght.ttf"}


class Palette:
    """Colores de marca de LibreApp Web (variables --libre-* y vistas Blade)."""

    NAVY = "#172b4d"
    NAVY_DEEP = "#10213b"
    BLUE = "#294c72"
    GOLD = "#d9a441"
    GOLD_HOVER = "#c18d2d"
    GOLD_SOFT = "#fdf5e5"
    GOLD_TEXT = "#b88627"
    BG = "#f4f6fa"
    WHITE = "#ffffff"
    TEXT = "#263449"
    MUTED = "#718096"
    BORDER = "#e5e9f0"
    INPUT_BORDER = "#d1d5db"
    INPUT_BG = "#f9fafb"
    SUCCESS = "#16845b"
    DANGER = "#dc4545"
    WARNING = "#98670c"
    HERO_SUBTITLE = "#e2e8f0"      # texto secundario sobre el banner navy
    NEUTRAL_BG = "#f1f5f9"         # badge neutro (estado desconocido)
    NEUTRAL_TEXT = "#475569"

    # Menú lateral (navigation.blade.php)
    SIDEBAR_TEXT = "#dce5f1"
    SIDEBAR_MUTED = "#bdc9d9"
    SIDEBAR_SUBTITLE = "#cbd5e1"
    SIDEBAR_LINE = ft.Colors.with_opacity(0.12, "#ffffff")
    SIDEBAR_BUTTON_BORDER = ft.Colors.with_opacity(0.2, "#ffffff")

    # Tema oscuro (la web no tiene; se deriva de la misma paleta navy)
    DARK_BG = "#0f1b2e"
    DARK_SURFACE = "#17263d"
    DARK_SURFACE_LOW = "#1d2e48"
    DARK_BORDER = "#2a3d5c"
    DARK_TEXT = "#e6ecf5"
    DARK_MUTED = "#9eafc5"
    DARK_TITLE = "#e3ebf7"


class Size:
    """Tamaños de texto (px) usados en la web."""

    HERO = 29          # ¡Hola, …! / Catálogo de LibreApp
    PAGE_TITLE = 24    # encabezado de página
    LOGIN_TITLE = 30   # Bienvenido a LibreApp (text-3xl)
    SECTION = 20       # Estadísticas generales, Accesos administrativos
    STAT = 32          # cifra de las tarjetas de estadísticas
    BRAND = 19         # LIBREAPP
    BODY = 15
    NAV = 14
    SMALL = 13
    LABEL = 13
    CAPTION = 12
    EYEBROW = 12       # BIENVENIDO A LIBREAPP
    MENU_LABEL = 11    # MENÚ PRINCIPAL


class Space:
    """Espaciados (px)."""

    XS = 4
    S = 8
    M = 12
    L = 16
    XL = 20
    XXL = 24
    SECTION = 30
    CONTENT_DESKTOP = 30   # .libre-main padding
    CONTENT_TABLET = 24
    CONTENT_MOBILE = 18    # @media (max-width: 767px)
    CARD = 23
    CARD_MOBILE = 17


class Radius:
    BUTTON = 9
    INPUT = 12
    NAV = 10
    BRAND_ICON = 12
    CARD = 15
    HERO = 18
    LOGIN_CARD = 20
    BADGE = 20


class Breakpoint:
    """Mismos puntos de corte que la web (767 px y 1024 px)."""

    MOBILE_MAX = 767
    TABLET_MAX = 1024


SIDEBAR_WIDTH = 270
CONTENT_MAX_WIDTH = 1500
LOGIN_CARD_MAX_WIDTH = 460
MIN_TOUCH_TARGET = 46


class Shadow:
    CARD = [ft.BoxShadow(blur_radius=15, offset=ft.Offset(0, 4), color=ft.Colors.with_opacity(0.05, Palette.NAVY))]
    HERO = [ft.BoxShadow(blur_radius=25, offset=ft.Offset(0, 8), color=ft.Colors.with_opacity(0.15, Palette.NAVY))]
    LOGIN_CARD = [ft.BoxShadow(blur_radius=60, offset=ft.Offset(0, 20), color=ft.Colors.with_opacity(0.30, "#000000"))]
    SIDEBAR = [ft.BoxShadow(blur_radius=25, offset=ft.Offset(5, 0), color=ft.Colors.with_opacity(0.15, "#0f1e37"))]


# Degradados de marca
HERO_GRADIENT = ft.LinearGradient(
    begin=ft.Alignment.CENTER_LEFT, end=ft.Alignment.CENTER_RIGHT, colors=[Palette.NAVY, Palette.BLUE]
)
LOGIN_GRADIENT = ft.LinearGradient(
    begin=ft.Alignment.TOP_LEFT,
    end=ft.Alignment.BOTTOM_RIGHT,
    colors=[Palette.NAVY_DEEP, Palette.NAVY, Palette.BLUE],
    stops=[0.0, 0.55, 1.0],
)

# ------------------------------------------------- colores semánticos (roles)

TITLE = ft.Colors.PRIMARY             # títulos navy (claro) / claro (oscuro)
TEXT = ft.Colors.ON_SURFACE
MUTED = ft.Colors.ON_SURFACE_VARIANT
BORDER = ft.Colors.OUTLINE_VARIANT
SURFACE = ft.Colors.SURFACE
ACCENT_SOFT = ft.Colors.SECONDARY_CONTAINER      # fondo de iconos de tarjetas
ACCENT_ON_SOFT = ft.Colors.ON_SECONDARY_CONTAINER

SUCCESS = Palette.SUCCESS
ERROR = Palette.DANGER
WARNING = Palette.WARNING
INFO = Palette.BLUE

# Estados de préstamo: mismos colores que los badges de loans/index.blade.php
LOAN_STATUS_STYLES = {
    "pending": ("Pendiente", "#fef3c7", "#92400e"),
    "active": ("Activo", "#dbeafe", "#1e40af"),
    "returned": ("Devuelto", "#dcfce7", "#166534"),
    "overdue": ("Vencido", "#fee2e2", "#991b1b"),
    "rejected": ("Rechazado", "#f1f5f9", "#475569"),
}
LOAN_STATUS_LABELS = {status: style[0] for status, style in LOAN_STATUS_STYLES.items()}


# ------------------------------------------------------------------ temas


def _scheme(dark: bool) -> ft.ColorScheme:
    p = Palette
    if dark:
        return ft.ColorScheme(
            primary=p.DARK_TITLE,
            on_primary=p.NAVY,
            secondary=p.GOLD,
            on_secondary=p.NAVY,
            secondary_container=ft.Colors.with_opacity(0.16, p.GOLD),
            on_secondary_container=p.GOLD,
            tertiary=p.BLUE,
            on_tertiary=p.WHITE,
            surface=p.DARK_SURFACE,
            on_surface=p.DARK_TEXT,
            on_surface_variant=p.DARK_MUTED,
            surface_container_low=p.DARK_SURFACE_LOW,
            surface_container=p.DARK_SURFACE_LOW,
            surface_container_high=p.DARK_SURFACE,
            outline=p.DARK_BORDER,
            outline_variant=p.DARK_BORDER,
            error=p.DANGER,
            on_error=p.WHITE,
        )
    return ft.ColorScheme(
        primary=p.NAVY,
        on_primary=p.WHITE,
        secondary=p.GOLD,
        on_secondary=p.NAVY,
        secondary_container=p.GOLD_SOFT,
        on_secondary_container=p.GOLD_TEXT,
        tertiary=p.BLUE,
        on_tertiary=p.WHITE,
        surface=p.WHITE,
        on_surface=p.TEXT,
        on_surface_variant=p.MUTED,
        surface_container_low=p.INPUT_BG,
        surface_container=p.BG,
        surface_container_high=p.WHITE,
        outline=p.INPUT_BORDER,
        outline_variant=p.BORDER,
        error=p.DANGER,
        on_error=p.WHITE,
    )


def _theme(dark: bool) -> ft.Theme:
    scheme = _scheme(dark)
    input_radius = ft.BorderRadius.all(Radius.INPUT)
    return ft.Theme(
        font_family=FONT_FAMILY,
        color_scheme=scheme,
        scaffold_bgcolor=Palette.DARK_BG if dark else Palette.BG,
        divider_color=scheme.outline_variant,
        input_decoration_theme=ft.InputDecorationTheme(
            filled=True,
            fill_color=scheme.surface_container_low,
            border=ft.OutlineInputBorder(border_radius=input_radius, side=ft.BorderSide(width=1, color=scheme.outline)),
            content_padding=ft.Padding.symmetric(horizontal=16, vertical=14),
            hint_style=ft.TextStyle(color=scheme.on_surface_variant, size=Size.BODY - 1),
        ),
        dialog_theme=ft.DialogTheme(
            bgcolor=scheme.surface,
            shape=ft.RoundedRectangleBorder(radius=Radius.CARD),
            title_text_style=ft.TextStyle(size=Size.SECTION, weight=ft.FontWeight.W_800, color=scheme.primary, font_family=FONT_FAMILY),
            content_text_style=ft.TextStyle(size=Size.BODY, color=scheme.on_surface, font_family=FONT_FAMILY),
        ),
        snackbar_theme=ft.SnackBarTheme(
            behavior=ft.SnackBarBehavior.FLOATING,
            shape=ft.RoundedRectangleBorder(radius=Radius.BUTTON),
            content_text_style=ft.TextStyle(size=Size.NAV, weight=ft.FontWeight.W_600, color=Palette.WHITE, font_family=FONT_FAMILY),
        ),
        progress_indicator_theme=ft.ProgressIndicatorTheme(color=Palette.GOLD),
    )


def apply_themes(page: ft.Page, mode: ft.ThemeMode = ft.ThemeMode.LIGHT) -> None:
    page.fonts = FONTS
    page.theme = _theme(dark=False)
    page.dark_theme = _theme(dark=True)
    page.theme_mode = mode


def is_mobile(width: float | None) -> bool:
    return bool(width) and width <= Breakpoint.MOBILE_MAX


def content_padding(width: float | None) -> int:
    if is_mobile(width):
        return Space.CONTENT_MOBILE
    if width and width <= Breakpoint.TABLET_MAX:
        return Space.CONTENT_TABLET
    return Space.CONTENT_DESKTOP
