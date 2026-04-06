import base64

from cryptography.fernet import Fernet

from agentforge.config import settings


def _get_fernet() -> Fernet:
    key = settings.encryption_key
    if not key:
        raise ValueError("ENCRYPTION_KEY not configured")
    # Si la key no es base64 válida de 32 bytes, la derivamos
    if len(key) == 44 and key.endswith("="):
        return Fernet(key.encode())
    # Generar key válida desde el string dado
    padded = base64.urlsafe_b64encode(key.encode().ljust(32, b"\0")[:32])
    return Fernet(padded)


def encrypt_value(plaintext: str) -> bytes:
    """Cifra un valor con AES-256 (Fernet) y retorna bytes cifrados."""
    f = _get_fernet()
    return f.encrypt(plaintext.encode())


def decrypt_value(encrypted: bytes) -> str:
    """Descifra bytes cifrados y retorna el valor original."""
    f = _get_fernet()
    return f.decrypt(encrypted).decode()


def generate_encryption_key() -> str:
    """Genera una nueva clave de cifrado Fernet válida."""
    return Fernet.generate_key().decode()
