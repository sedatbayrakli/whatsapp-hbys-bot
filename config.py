"""
Configuration settings for WhatsApp MSSQL Bot
Reads from /data/config.json (admin panel) first, falls back to env vars
"""
import os
from dotenv import load_dotenv

load_dotenv()


def _load():
    """Load config, preferring JSON file over env vars"""
    try:
        from core.admin_config import get_config
        return get_config()
    except Exception:
        pass
    return {}


_cfg = _load()


class Config:
    """Application configuration - JSON config takes priority over env vars"""

    # Evolution API Settings
    EVOLUTION_API_URL = _cfg.get("evolution_api_url") or os.getenv("EVOLUTION_API_URL", "http://localhost:8080")
    EVOLUTION_API_KEY = _cfg.get("evolution_api_key") or os.getenv("EVOLUTION_API_KEY", "")
    EVOLUTION_INSTANCE_NAME = _cfg.get("evolution_instance_name") or os.getenv("EVOLUTION_INSTANCE_NAME", "default")

    # MSSQL Database Settings
    DB_SERVER = _cfg.get("db_server") or os.getenv("DB_SERVER", "localhost")
    DB_PORT = int(_cfg.get("db_port") or os.getenv("DB_PORT", "1433"))
    DB_USER = _cfg.get("db_user") or os.getenv("DB_USER", "sa")
    DB_PASSWORD = _cfg.get("db_password") or os.getenv("DB_PASSWORD", "")
    DB_NAME = _cfg.get("db_name") or os.getenv("DB_NAME", "HBYS_DB")

    # Security Settings
    _allowed_raw = _cfg.get("allowed_numbers") or os.getenv("ALLOWED_NUMBERS", "")
    ALLOWED_NUMBERS = [n.strip() for n in _allowed_raw.split(",") if n.strip()]

    _admin_raw = _cfg.get("admin_numbers") or os.getenv("ADMIN_NUMBERS", "")
    ADMIN_NUMBERS = [n.strip() for n in _admin_raw.split(",") if n.strip()]

    # Webhook Settings
    WEBHOOK_VERIFY_TOKEN = _cfg.get("webhook_verify_token") or os.getenv("WEBHOOK_VERIFY_TOKEN", "default_token")

    # App Settings
    APP_HOST = os.getenv("APP_HOST", "0.0.0.0")
    APP_PORT = int(os.getenv("APP_PORT", "8001"))
    DEBUG = os.getenv("DEBUG", "false").lower() == "true"


# Global settings instance
settings = Config()