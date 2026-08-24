"""
Cifrado simétrico para api_key de proveedores SUNAT.
Requiere SUNAT_ENCRYPT_KEY en .env (generar con: python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())")
"""
import os

from cryptography.fernet import Fernet, InvalidToken


def _get_fernet() -> Fernet:
    key = os.getenv("SUNAT_ENCRYPT_KEY", "").strip()
    if not key:
        raise RuntimeError(
            "SUNAT_ENCRYPT_KEY no configurada — requerida para cifrar credenciales SUNAT"
        )
    return Fernet(key.encode())


def encrypt_api_key(api_key: str) -> str:
    return _get_fernet().encrypt(api_key.encode()).decode()


def decrypt_api_key(encrypted: str) -> str:
    try:
        return _get_fernet().decrypt(encrypted.encode()).decode()
    except InvalidToken as exc:
        raise ValueError("No se pudo descifrar la API key — SUNAT_ENCRYPT_KEY incorrecta") from exc
