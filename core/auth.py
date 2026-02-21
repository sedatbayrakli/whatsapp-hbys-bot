"""
JWT Authentication for Admin Panel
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
    """Create a JWT token for the admin user"""
    payload = {
        "sub": username,
        "iat": int(time.time()),
        "exp": int(time.time()) + TOKEN_EXPIRE_HOURS * 3600,
    }
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def verify_token(token: str) -> Optional[str]:
    """Verify JWT token and return username, or None if invalid"""
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload.get("sub")
    except jwt.ExpiredSignatureError:
        logger.warning("Token expired")
        return None
    except jwt.InvalidTokenError:
        logger.warning("Invalid token")
        return None


def verify_credentials(username: str, password: str, config: dict) -> bool:
    """Check admin username and password against config"""
    return (
        username == config.get("admin_username", "admin") and
        password == config.get("admin_password", "")
    )
