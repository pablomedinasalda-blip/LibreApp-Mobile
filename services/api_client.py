
"""Cliente HTTP centralizado para la API LibreApp v1.

Centraliza URL base, encabezados, token Bearer, tiempo de espera, JSON,
multipart, descarga de archivos y traducción de errores HTTP.
"""

from typing import Any, Callable, Optional
from urllib.parse import unquote
import re

import httpx

import config
from services.messages import translate, translate_errors


class ApiError(Exception):
    """Error base de la API. status es None cuando no hubo respuesta HTTP."""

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
        self.retry_after = retry_after
        super().__init__(self.message)

    @property
    def server_message(self) -> Optional[str]:
        return self.payload.get("message")

    def field_error(self, field: str) -> Optional[str]:
        messages = self.errors.get(field)
        return messages[0] if messages else None


class ConnectionFailedError(ApiError):
    default_message = (
        "No hay conexión con el servidor. "
        "Revisa tu conexión a internet e inténtalo de nuevo."
    )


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
        self.base_url = base_url
        self._token: Optional[str] = None

        self._client = httpx.AsyncClient(
            base_url=base_url,
            timeout=timeout,
            headers={"Accept": "application/json"},
            transport=transport,
        )

        self.on_unauthorized: Optional[Callable[[], Any]] = None

    @property
    def token(self) -> Optional[str]:
        return self._token

    def set_token(self, token: Optional[str]) -> None:
        self._token = token

    async def close(self) -> None:
        await self._client.aclose()

    async def get(
        self,
        path: str,
        params: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        return await self.request("GET", path, params=params)

    async def post(
        self,
        path: str,
        json: Optional[dict[str, Any]] = None,
        **kwargs,
    ) -> dict[str, Any]:
        return await self.request("POST", path, json=json, **kwargs)

    async def patch(
        self,
        path: str,
        json: Optional[dict[str, Any]] = None,
        **kwargs,
    ) -> dict[str, Any]:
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
        headers: Optional[dict[str, str]] = None,
    ) -> dict[str, Any]:
        """Ejecuta una petición y devuelve el JSON de la respuesta."""

        request_headers = {
            key: value
            for key, value in (headers or {}).items()
            if key.lower() != "authorization"
        }

        if self._token:
            request_headers["Authorization"] = f"Bearer {self._token}"

        timeout = (
            max(self._client.timeout.read or 0, config.UPLOAD_TIMEOUT)
            if files
            else httpx.USE_CLIENT_DEFAULT
        )

        try:
            response = await self._client.request(
                method,
                path,
                params=_clean_params(params),
                json=json if files is None else None,
                data=data,
                files=files,
                headers=request_headers,
                timeout=timeout,
            )

        except httpx.TimeoutException as exc:
            await self._report_monitoring_event("timeout", method=method)
            raise RequestTimeoutError() from exc

        except httpx.TransportError as exc:
            await self._report_monitoring_event("network_error", method=method)
            raise ConnectionFailedError() from exc

        return await self._handle_response(response)

    async def download(
        self,
        path: str,
        params: Optional[dict[str, Any]] = None,
    ) -> tuple[bytes, str]:
        """Descarga un archivo utilizando el token Bearer."""

        request_headers = {
            "Accept": (
                "application/vnd.openxmlformats-officedocument."
                "spreadsheetml.sheet, application/pdf, application/json"
            )
        }

        if self._token:
            request_headers["Authorization"] = f"Bearer {self._token}"

        try:
            response = await self._client.request(
                "GET",
                path,
                params=_clean_params(params),
                headers=request_headers,
                timeout=max(
                    self._client.timeout.read or 0,
                    config.UPLOAD_TIMEOUT,
                ),
            )

        except httpx.TimeoutException as exc:
            await self._report_monitoring_event("timeout", method="GET")
            raise RequestTimeoutError() from exc

        except httpx.TransportError as exc:
            await self._report_monitoring_event("network_error", method="GET")
            raise ConnectionFailedError() from exc

        if not response.is_success:
            await self._handle_response(response)

        filename = self._extract_filename(
            response.headers.get("content-disposition", "")
        )

        if not filename:
            content_type = response.headers.get("content-type", "")

            if "pdf" in content_type.lower():
                filename = "reporte.pdf"
            elif "spreadsheet" in content_type.lower():
                filename = "reporte.xlsx"
            else:
                filename = "reporte"

        # Evita nombres con rutas o caracteres no válidos.
        filename = filename.replace("\\", "/").split("/")[-1]
        filename = re.sub(r'[<>:"|?*\x00-\x1f]', "_", filename)

        return response.content, filename

    @staticmethod
    def _extract_filename(disposition: str) -> Optional[str]:
        """Obtiene el nombre del archivo desde Content-Disposition."""

        encoded = re.search(
            r"filename\*=UTF-8''([^;]+)",
            disposition,
            re.IGNORECASE,
        )

        if encoded:
            return unquote(encoded.group(1).strip().strip('"'))

        ordinary = re.search(
            r'filename="?([^";]+)"?',
            disposition,
            re.IGNORECASE,
        )

        if ordinary:
            return ordinary.group(1).strip()

        return None

    async def _report_monitoring_event(
        self,
        event_type: str,
        *,
        method: Optional[str] = None,
        status: Optional[int] = None,
    ) -> None:
        """Env?a telemetr?a m?nima sin interrumpir la operaci?n original."""

        if not self._token:
            return

        payload: dict[str, Any] = {"event_type": event_type}

        allowed_methods = {"GET", "POST", "PUT", "PATCH", "DELETE"}
        if method and method.upper() in allowed_methods:
            payload["method"] = method.upper()

        if status is not None and 500 <= status <= 599:
            payload["status"] = status

        try:
            await self._client.post(
                "mobile-errors",
                json=payload,
                headers={
                    "Authorization": f"Bearer {self._token}",
                    "Accept": "application/json",
                },
            )
        except Exception:
            # Un fallo de telemetr?a no debe alterar la petici?n original.
            return

    async def _handle_response(
        self,
        response: httpx.Response,
    ) -> dict[str, Any]:
        try:
            payload = response.json() if response.content else {}
        except ValueError:
            payload = {}

        if not isinstance(payload, dict):
            payload = {"data": payload}

        if response.is_success:
            return payload

        status = response.status_code

        if 500 <= status <= 599:
            await self._report_monitoring_event(
                "http_error",
                method=response.request.method,
                status=status,
            )

        error_cls = _STATUS_ERRORS.get(
            status,
            ServerError if status >= 500 else ApiError,
        )

        errors = (
            payload.get("errors")
            if isinstance(payload.get("errors"), dict)
            else None
        )

        if errors:
            errors = translate_errors(errors)

        retry_after = response.headers.get("Retry-After")

        error = error_cls(
            message=self._specific_message(status, payload),
            status=status,
            errors=errors,
            payload=payload,
            retry_after=(
                int(retry_after)
                if retry_after and retry_after.isdigit()
                else None
            ),
        )

        if (
            isinstance(error, UnauthorizedError)
            and self._token
            and self.on_unauthorized
        ):
            result = self.on_unauthorized()

            if hasattr(result, "__await__"):
                await result

        raise error

    @staticmethod
    def _specific_message(
        status: int,
        payload: dict[str, Any],
    ) -> Optional[str]:
        server = payload.get("message")

        if status not in (403, 404, 409, 422) or not server:
            return None

        translated = translate(server)

        return translated if translated != server else None


def _clean_params(
    params: Optional[dict[str, Any]],
) -> Optional[dict[str, Any]]:
    """Elimina parámetros vacíos y convierte booleanos al formato Laravel."""

    if not params:
        return None

    cleaned = {}

    for key, value in params.items():
        if value is None or value == "":
            continue

        cleaned[key] = int(value) if isinstance(value, bool) else value

    return cleaned
