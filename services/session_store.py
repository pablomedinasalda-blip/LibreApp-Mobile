"""Persistencia local del token de sesión.

El token se guarda en el almacenamiento seguro del sistema operativo
(Keychain, Keystore, Credential Manager o libsecret) mediante
flet-secure-storage. Nunca se guardan correos ni contraseñas.
"""

from typing import Optional

from flet_secure_storage import SecureStorage

import config


class SessionStore:
    """Debe crearse dentro de la sesión de Flet (por ejemplo, en ``main``)."""

    def __init__(self):
        self._storage = SecureStorage()

    async def load_token(self) -> Optional[str]:
        return await self._storage.get(config.STORAGE_TOKEN_KEY)

    async def save_token(self, token: str) -> None:
        await self._storage.set(config.STORAGE_TOKEN_KEY, token)

    async def clear(self) -> None:
        await self._storage.remove(config.STORAGE_TOKEN_KEY)
