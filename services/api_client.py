"""Cliente HTTP centralizado para la API LibreApp v1.

Centraliza URL base, encabezados, token Bearer, tiempo de espera, JSON,
multipart y la traducción de errores HTTP a excepciones con mensajes en
español. Las pantallas nunca realizan peticiones HTTP directamente.
"""

from typing import Any, Callable, Optional

import httpx

import config
from services.messages import translate, translate_errors


class ApiError(Exception):
    """Error base de la API. ``status`` es None cuando no hubo respuesta HTTP."""

    default_message = "Ocurrió un error inesperado al comunicarse con el servidor."

    def __init__(
        self,
        message: Optional[str] = None,
        status: Optional[int] = None,
        errors: Optional[dict[str, list[str]]] = None,
        payload: Optional[dict[str, Any]] = None,
        retry_after: Optional[int] = None,
    ):
        self.message = message or self.default_message
        self.status = status
        self.errors = errors or {}
        self.payload = payload or {}
        # Segundos indicados por la cabecera Retry-After (respuestas 429).
        self.retry_after = retry_after
        super().__init__(self.message)

    @property
    def server_message(self) -> Optional[str]:
        """Mensaje original devuelto por la API (en inglés), si existe."""
        return self.payload.get("message")

    def field_error(self, field: str) -> Optional[str]:
        messages = self.errors.get(field)
        return messages[0] if messages else None


class ConnectionFailedError(ApiError):
    default_message = "No hay conexión con el servidor. Revisa tu conexión a internet e inténtalo de nuevo."


class RequestTimeoutError(ApiError):
    default_message = "El servidor tardó demasiado en responder. Inténtalo de nuevo."


class UnauthorizedError(ApiError):
    default_message = "Tu sesión no es válida o expiró. Inicia sesión nuevamente."


class ForbiddenError(ApiError):
    default_message = "No tienes permisos para realizar esta acción."


class NotFoundError(ApiError):
    default_message = "El recurso solicitado no existe."


class ConflictError(ApiError):
    default_message = "La operación no es posible por el estado actual del registro."


class ValidationError(ApiError):
    default_message = "Revisa los datos ingresados."


class TooManyRequestsError(ApiError):
    default_message = "Demasiadas solicitudes. Espera un momento e inténtalo de nuevo."


class ServiceUnavailableError(ApiError):
    default_message = "El servicio no está disponible en este momento. Inténtalo más tarde."


class ServerError(ApiError):
    default_message = "El servidor encontró un error. Inténtalo más tarde."


_STATUS_ERRORS: dict[int, type[ApiError]] = {
    401: UnauthorizedError,
    403: ForbiddenError,
    404: NotFoundError,
    409: ConflictError,
    422: ValidationError,
    429: TooManyRequestsError,
    503: ServiceUnavailableError,
}


class ApiClient:
    """Cliente asíncrono compartido por todos los servicios."""

    def __init__(
        self,
        base_url: str = config.API_BASE_URL,
        timeout: float = config.API_TIMEOUT,
        transport: Optional[httpx.AsyncBaseTransport] = None,
    ):
        """``transport`` permite inyectar un transporte simulado en pruebas."""
        self.base_url = base_url
        self._token: Optional[str] = None
        self._client = httpx.AsyncClient(
            base_url=base_url,
            timeout=timeout,
            headers={"Accept": "application/json"},
            transport=transport,
        )
        # Se invoca cuando la API responde 401 en una ruta protegida.
        self.on_unauthorized: Optional[Callable[[], Any]] = None

    @property
    def token(self) -> Optional[str]:
        return self._token

    def set_token(self, token: Optional[str]) -> None:
        self._token = token

    async def close(self) -> None:
        await self._client.aclose()

    async def get(self, path: str, params: Optional[dict[str, Any]] = None) -> dict[str, Any]:
        return await self.request("GET", path, params=params)

    async def post(self, path: str, json: Optional[dict[str, Any]] = None, **kwargs) -> dict[str, Any]:
        return await self.request("POST", path, json=json, **kwargs)

    async def patch(self, path: str, json: Optional[dict[str, Any]] = None, **kwargs) -> dict[str, Any]:
        return await self.request("PATCH", path, json=json, **kwargs)

    async def delete(self, path: str) -> dict[str, Any]:
        return await self.request("DELETE", path)

    async def request(
        self,
        method: str,
        path: str,
        *,
        params: Optional[dict[str, Any]] = None,
        json: Optional[dict[str, Any]] = None,
        data: Optional[dict[str, Any]] = None,
        files: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        """Ejecuta una petición y devuelve el JSON de la respuesta.

        ``data`` + ``files`` envían multipart/form-data (portadas de libros).
        """
        headers = {}
        if self._token:
            headers["Authorization"] = f"Bearer {self._token}"
        # Una portada de hasta 2 MB puede tardar más que una petición JSON en datos móviles.
        timeout = max(self._client.timeout.read or 0, config.UPLOAD_TIMEOUT) if files else httpx.USE_CLIENT_DEFAULT

        try:
            response = await self._client.request(
                method,
                path,
                params=_clean_params(params),
                json=json if files is None else None,
                data=data,
                files=files,
                headers=headers,
                timeout=timeout,
            )
        except httpx.TimeoutException as exc:
            raise RequestTimeoutError() from exc
        except httpx.TransportError as exc:
            raise ConnectionFailedError() from exc

        return await self._handle_response(response)

    async def _handle_response(self, response: httpx.Response) -> dict[str, Any]:
        try:
            payload = response.json() if response.content else {}
        except ValueError:
            payload = {}
        if not isinstance(payload, dict):
            payload = {"data": payload}

        if response.is_success:
            return payload

        status = response.status_code
        error_cls = _STATUS_ERRORS.get(status, ServerError if status >= 500 else ApiError)
        errors = payload.get("errors") if isinstance(payload.get("errors"), dict) else None
        if errors:
            errors = translate_errors(errors)
        retry_after = response.headers.get("Retry-After")
        error = error_cls(
            # El mensaje del servidor, traducido, es más específico que el genérico
            # (por ejemplo, «No se puede eliminar esta categoría porque tiene libros asociados.»).
            message=self._specific_message(status, payload),
            status=status,
            errors=errors,
            payload=payload,
            retry_after=int(retry_after) if retry_after and retry_after.isdigit() else None,
        )

        if isinstance(error, UnauthorizedError) and self._token and self.on_unauthorized:
            result = self.on_unauthorized()
            if hasattr(result, "__await__"):
                await result

        raise error


    @staticmethod
    def _specific_message(status: int, payload: dict[str, Any]) -> Optional[str]:
        """Mensaje del servidor traducido para 403, 404, 409 y 422; None usa el genérico."""
        server = payload.get("message")
        if status not in (403, 404, 409, 422) or not server:
            return None
        translated = translate(server)
        # Mensajes técnicos sin traducción (p. ej. «No query results for model…»): usar el genérico.
        return translated if translated != server else None


def _clean_params(params: Optional[dict[str, Any]]) -> Optional[dict[str, Any]]:
    """Elimina parámetros vacíos y convierte booleanos al formato de Laravel."""
    if not params:
        return None
    cleaned = {}
    for key, value in params.items():
        if value is None or value == "":
            continue
        cleaned[key] = int(value) if isinstance(value, bool) else value
    return cleaned
