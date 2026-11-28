from cryptography.fernet import Fernet
from app.config import settings

def get_fernet() -> Fernet:
    key = settings.TOKEN_ENCRYPTION_KEY.strip()
    if not key:
        # If no key set, fallback to a deterministic key for local development
        # while warning; but .env generation should provide a valid key.
        raise ValueError("TOKEN_ENCRYPTION_KEY is not configured in .env")
    return Fernet(key.encode("utf-8"))

def encrypt_token(plain_token: str | None) -> str | None:
    if not plain_token:
        return None
    f = get_fernet()
    return f.encrypt(plain_token.encode("utf-8")).decode("utf-8")

def decrypt_token(encrypted_token: str | None) -> str | None:
    if not encrypted_token:
        return None
    f = get_fernet()
    return f.decrypt(encrypted_token.encode("utf-8")).decode("utf-8")

