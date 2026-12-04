"""Traducción al español de los mensajes que devuelve la API (Laravel en inglés).

Se aplica en ApiClient a ``message`` y a los errores por campo de las
respuestas 4xx, de modo que las pantallas siempre muestran texto en español.
Los mensajes desconocidos se devuelven sin cambios.
"""

import re
from typing import Optional

# Mensajes exactos de los controladores de LibreApp (app/Http/Controllers/Api/V1).
EXACT = {
    "Invalid credentials.": "Correo o contraseña incorrectos.",
    "Unauthenticated.": "Tu sesión no es válida o expiró. Inicia sesión nuevamente.",
    "This action is unauthorized.": "No tienes permisos para realizar esta acción.",
    "You already have three active loans.": "Ya tienes 3 préstamos activos. Debes devolver uno antes de solicitar otro.",
    "The user already has three active loans.": "No se puede aprobar: el usuario ya tiene 3 préstamos activos.",
    "This book is currently unavailable.": "Este libro no está disponible actualmente.",
    "No available copies to approve this loan.": "No hay ejemplares disponibles para aprobar este préstamo.",
    "This request has already been processed.": "Esta solicitud ya fue procesada.",
    "Only pending requests can be rejected.": "Solo se pueden rechazar solicitudes pendientes.",
    "This loan is not currently active.": "Este préstamo no se encuentra activo.",
    "The book inventory is inconsistent.": "El inventario del libro es inconsistente.",
    "Only pending loans can be updated.": "Solo se pueden editar solicitudes pendientes.",
    "Only pending or rejected loans can be deleted.": "Solo se pueden eliminar solicitudes pendientes o rechazadas.",
    "This category cannot be deleted because it has associated books.": "No se puede eliminar esta categoría porque tiene libros asociados.",
    "This book cannot be deleted because it has associated loans.": "No se puede eliminar este libro porque tiene préstamos asociados.",
    "This author cannot be deleted because it has associated books.": "No se puede eliminar este autor porque tiene libros asociados.",
    "Available copies cannot exceed total copies.": "Los ejemplares disponibles no pueden superar el total.",
    "Invalid loan status.": "Estado de préstamo no válido.",
    "The cover could not be uploaded.": "No fue posible subir la portada. Inténtalo nuevamente.",
    "The new cover could not be uploaded.": "No fue posible subir la nueva portada. Inténtalo nuevamente.",
    "The external department service is currently unavailable.": "El servicio de departamentos no está disponible en este momento.",
    "Too Many Attempts.": "Demasiados intentos. Espera un momento.",
    "Server Error": "El servidor encontró un error.",
    "Not Found": "El recurso solicitado no existe.",
}

# Nombres de campo de la API → español.
FIELDS = {
    "email": "correo",
    "password": "contraseña",
    "device name": "nombre del dispositivo",
    "title": "título",
    "isbn": "ISBN",
    "description": "descripción",
    "year": "año",
    "copies total": "ejemplares totales",
    "copies available": "ejemplares disponibles",
    "cover image": "portada",
    "category id": "categoría",
    "author id": "autor",
    "book id": "libro",
    "active": "activo",
    "name": "nombre",
    "slug": "slug",
    "nationality": "nacionalidad",
    "bio": "biografía",
    "notes": "notas",
    "date from": "fecha inicial",
    "date to": "fecha final",
    "status": "estado",
}

PATTERNS = [
    (r"^The (.+?) field is required\.$", "El campo {0} es obligatorio."),
    (r"^The (.+?) has already been taken\.$", "El valor de {0} ya está registrado."),
    (r"^The selected (.+?) is invalid\.$", "El valor seleccionado de {0} no es válido."),
    (r"^The (.+?) field must not be greater than (\d+) characters\.$", "El campo {0} no puede superar {1} caracteres."),
    (r"^The (.+?) field must not be greater than (\d+) kilobytes\.$", "El archivo de {0} no puede superar {1} KB."),
    (r"^The (.+?) field must not be greater than (\d+)\.$", "El campo {0} no puede ser mayor que {1}."),
    (r"^The (.+?) field must be at least (\d+)\.$", "El campo {0} debe ser al menos {1}."),
    (r"^The (.+?) field must be at least (\d+) characters\.$", "El campo {0} debe tener al menos {1} caracteres."),
    (r"^The (.+?) field must be an integer\.$", "El campo {0} debe ser un número entero."),
    (r"^The (.+?) field must be a string\.$", "El campo {0} debe ser texto."),
    (r"^The (.+?) field must be a valid email address\.$", "El campo {0} debe ser un correo válido."),
    (r"^The (.+?) field must be an image\.$", "El campo {0} debe ser una imagen."),
    (r"^The (.+?) field must be a file of type: (.+)\.$", "El campo {0} debe ser un archivo de tipo: {1}."),
    (r"^The (.+?) field must be true or false\.$", "El campo {0} debe ser verdadero o falso."),
    (r"^The (.+?) field must be less than or equal to (.+?)\.$", "El campo {0} debe ser menor o igual que {1}."),
    (r"^The (.+?) field must match the format (.+?)\.$", "El campo {0} debe tener el formato {1}."),
    (r"^The (.+?) field must be a date after or equal to (.+?)\.$", "El campo {0} debe ser igual o posterior a {1}."),
    (r"^The (.+?) field is invalid\.$", "El campo {0} no es válido."),
    (r"^(.+?) \(and (\d+) more errors?\)$", "{0} (y {1} errores más)"),
]


def _field(name: str) -> str:
    return FIELDS.get(name.strip().lower(), name)


def translate(message: Optional[str]) -> Optional[str]:
    if not message:
        return message
    message = message.strip()
    if message in EXACT:
        return EXACT[message]
    for pattern, template in PATTERNS:
        match = re.match(pattern, message)
        if match:
            groups = list(match.groups())
            if "(and" in pattern:
                return template.format(translate(groups[0]), groups[1])
            groups[0] = _field(groups[0])
            if len(groups) > 1 and template.count("{1}") and not groups[1].isdigit():
                groups[1] = _field(groups[1])
            return template.format(*groups)
    return message


def translate_errors(errors: dict[str, list[str]]) -> dict[str, list[str]]:
    return {field: [translate(m) for m in messages] for field, messages in errors.items()}
