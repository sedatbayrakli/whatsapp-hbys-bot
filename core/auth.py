"""
Yönetim Paneli için JWT Kimlik Doğrulaması
"""
import jwt
import time
import logging
from typing import Optional

logger = logging.getLogger("AdminAuth")

SECRET_KEY = "hbys_bot_admin_secret_key_2024_change_in_production"
ALGORITHM = "HS256"
TOKEN_EXPIRE_HOURS = 8


def create_token(username: str) -> str:
    """Yönetim kullanıcısı için bir JWT token oluşturur"""
    payload = {
        "sub": username,
        "iat": int(time.time()),
        "exp": int(time.time()) + TOKEN_EXPIRE_HOURS * 3600,
    }
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def verify_token(token: str) -> Optional[str]:
    """JWT token'ı doğrular ve kullanıcı adını döner, geçersizse None döner"""
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload.get("sub")
    except jwt.ExpiredSignatureError:
        logger.warning("Token süresi dolmuş")
        return None
    except jwt.InvalidTokenError:
        logger.warning("Geçersiz token")
        return None


def verify_credentials(username: str, password: str, config: dict) -> bool:
    """Admin kullanıcı adı ve şifresini konfigürasyona göre kontrol eder"""
    return (
        username == config.get("admin_username", "admin") and
        password == config.get("admin_password", "")
    )
