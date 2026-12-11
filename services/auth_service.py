
"""Autenticación con Laravel Sanctum: /login, /me y /logout."""

from typing import Optional

import config
from models import User
from services.api_client import (
    ApiClient,
    ApiError,
    ConnectionFailedError,
    RequestTimeoutError,
)


class AuthService:
    def __init__(self, client: ApiClient):
        self.client = client
        self.current_user: Optional[User] = None

    async def login(self, email: str, password: str) -> tuple[str, User]:
        payload = await self.client.post(
            "/login",
            json={
                "email": email,
                "password": password,
                "device_name": config.DEVICE_NAME,
            },
        )

        token = payload["token"]
        self.client.set_token(token)
        self.current_user = User.from_json(payload["user"])

        return token, self.current_user

    async def restore(self, token: str) -> User:
        """Valida el token guardado sin descartarlo por fallos de conexión."""
        self.client.set_token(token)

        try:
            return await self.me()

        except (ConnectionFailedError, RequestTimeoutError):
            # Si no hay conexión, conservar el token para reintentar.
            raise

        except ApiError:
            # Si el servidor rechaza el token, descartarlo del cliente.
            self.client.set_token(None)
            self.current_user = None
            raise

    async def me(self) -> User:
        payload = await self.client.get("/me")
        self.current_user = User.from_json(payload["user"])
        return self.current_user

    async def logout(self) -> None:
        """Revoca el token en el servidor y limpia la sesión del cliente."""
        try:
            if self.client.token:
                await self.client.post("/logout")

        except ApiError:
            pass

        finally:
            self.client.set_token(None)
            self.current_user = None
