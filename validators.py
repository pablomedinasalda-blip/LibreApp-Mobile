"""Validaciones locales de formularios.

Reflejan las reglas de los Form Requests de la API para dar retroalimentación
inmediata, pero nunca reemplazan la validación del servidor. Cada función
devuelve ``None`` si el valor es válido o un mensaje de error en español.
"""

import re
from datetime import date
from typing import Optional

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
ISBN_PATTERN = re.compile(r"^[0-9Xx-]+$")
SLUG_PATTERN = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def required(value: Optional[str], label: str = "Este campo") -> Optional[str]:
    if value is None or not str(value).strip():
        return f"{label} es obligatorio."
    return None


def max_length(value: Optional[str], limit: int, label: str = "Este campo") -> Optional[str]:
    if value and len(value) > limit:
        return f"{label} no puede superar {limit} caracteres."
    return None


def min_length(value: Optional[str], limit: int, label: str = "Este campo") -> Optional[str]:
    if value and len(value.strip()) < limit:
        return f"{label} debe tener al menos {limit} caracteres."
    return None


def email(value: Optional[str]) -> Optional[str]:
    if value and not EMAIL_PATTERN.match(value.strip()):
        return "Ingresa un correo electrónico válido."
    return None


def integer_in_range(
    value: Optional[str],
    minimum: Optional[int] = None,
    maximum: Optional[int] = None,
    label: str = "Este campo",
) -> Optional[str]:
    if value is None or str(value).strip() == "":
        return None
    try:
        number = int(str(value).strip())
    except ValueError:
        return f"{label} debe ser un número entero."
    if minimum is not None and number < minimum:
        return f"{label} debe ser mayor o igual a {minimum}."
    if maximum is not None and number > maximum:
        return f"{label} debe ser menor o igual a {maximum}."
    return None


def isbn(value: Optional[str]) -> Optional[str]:
    if value and not ISBN_PATTERN.match(value.strip()):
        return "El ISBN solo puede contener números, guiones y la letra X."
    return None


def slug(value: Optional[str]) -> Optional[str]:
    if value and not SLUG_PATTERN.match(value.strip()):
        return "El slug solo admite minúsculas, números y guiones."
    return None


def date_not_after(value: Optional[date], limit: date, label: str = "La fecha") -> Optional[str]:
    if value and value > limit:
        return f"{label} no puede ser posterior a {limit.isoformat()}."
    return None


def first_error(*results: Optional[str]) -> Optional[str]:
    """Devuelve el primer mensaje de error de una cadena de validaciones."""
    return next((r for r in results if r), None)


# ---- formularios de la app (mismas reglas que los Form Requests de la API) ----


def _int(value) -> Optional[int]:
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        return None


def validate_book(values: dict) -> dict[str, str]:
    """Reglas de StoreBookRequest/UpdateBookRequest. Devuelve {campo: mensaje}."""
    errors: dict[str, str] = {}
    title = (values.get("title") or "").strip()
    isbn_value = (values.get("isbn") or "").strip()
    checks = {
        "title": first_error(required(title, "El título"), max_length(title, 191, "El título")),
        "isbn": first_error(required(isbn_value, "El ISBN"), max_length(isbn_value, 191, "El ISBN"), isbn(isbn_value)),
        "author_id": None if values.get("author_id") else "Selecciona un autor.",
        "category_id": None if values.get("category_id") else "Selecciona una categoría.",
        "year": integer_in_range(values.get("year"), 1000, 9999, "El año"),
        "copies_total": first_error(
            required(str(values.get("copies_total") or ""), "El total de ejemplares"),
            integer_in_range(values.get("copies_total"), 1, None, "El total de ejemplares"),
        ),
        "copies_available": first_error(
            required(str(values.get("copies_available") if values.get("copies_available") is not None else ""), "Los ejemplares disponibles"),
            integer_in_range(values.get("copies_available"), 0, None, "Los ejemplares disponibles"),
        ),
    }
    errors = {k: v for k, v in checks.items() if v}
    total, available = _int(values.get("copies_total")), _int(values.get("copies_available"))
    if "copies_available" not in errors and total is not None and available is not None and available > total:
        errors["copies_available"] = "Los ejemplares disponibles no pueden superar el total."
    return errors


def validate_category(values: dict) -> dict[str, str]:
    """Reglas de StoreCategoryRequest/UpdateCategoryRequest."""
    name = (values.get("name") or "").strip()
    slug_value = (values.get("slug") or "").strip()
    checks = {
        "name": first_error(required(name, "El nombre"), max_length(name, 191, "El nombre")),
        "slug": first_error(required(slug_value, "El slug"), max_length(slug_value, 191, "El slug"), slug(slug_value)),
    }
    return {k: v for k, v in checks.items() if v}


def validate_author(values: dict) -> dict[str, str]:
    """Reglas de StoreAuthorRequest/UpdateAuthorRequest."""
    name = (values.get("name") or "").strip()
    nationality = (values.get("nationality") or "").strip()
    checks = {
        "name": first_error(required(name, "El nombre"), max_length(name, 191, "El nombre")),
        "nationality": max_length(nationality, 100, "La nacionalidad"),
    }
    return {k: v for k, v in checks.items() if v}


def validate_loan_notes(notes: Optional[str]) -> Optional[str]:
    """Regla de StoreLoanRequest/UpdateLoanRequest: notas de hasta 1000 caracteres."""
    return max_length((notes or "").strip(), 1000, "Las notas")


def slugify(text: str) -> str:
    """Propuesta de slug a partir del nombre (minúsculas, sin tildes, con guiones)."""
    import unicodedata

    normalized = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", normalized.lower()).strip("-")
