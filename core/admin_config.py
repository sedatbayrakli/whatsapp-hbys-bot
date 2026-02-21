"""
Admin Config Manager - Persistent JSON-based configuration
"""
import json
import os
import logging
from typing import Optional

logger = logging.getLogger("AdminConfig")

CONFIG_FILE = os.getenv("CONFIG_FILE", "/data/config.json")


def _safe_url(value: str, default: str = "") -> str:
    """Return value only if it looks like a real URL, otherwise return default"""
    if not value:
        return default
    # If it doesn't start with http/https it's probably an unexpanded env var name
    if not value.startswith(("http://", "https://")):
        return default
    return value


def _env_defaults() -> dict:
    """Load defaults from environment variables"""
    return {
        "evolution_api_url": _safe_url(os.getenv("EVOLUTION_API_URL", ""), ""),
        "evolution_api_key": os.getenv("EVOLUTION_API_KEY", ""),
        "evolution_instance_name": os.getenv("EVOLUTION_INSTANCE_NAME", "default"),
        "db_server": os.getenv("DB_SERVER", "localhost"),
        "db_port": int(os.getenv("DB_PORT", "1433")),
        "db_user": os.getenv("DB_USER", "sa"),
        "db_password": os.getenv("DB_PASSWORD", ""),
        "db_name": os.getenv("DB_NAME", "HBYS_DB"),
        "allowed_numbers": os.getenv("ALLOWED_NUMBERS", ""),
        "admin_numbers": os.getenv("ADMIN_NUMBERS", ""),
        "webhook_verify_token": os.getenv("WEBHOOK_VERIFY_TOKEN", "default_token"),
        "admin_username": os.getenv("ADMIN_USERNAME", "admin"),
        "admin_password": os.getenv("ADMIN_PASSWORD", "hbys_admin_2024"),
    }


def get_config() -> dict:
    """Read config from JSON file, fall back to env defaults"""
    try:
        if os.path.exists(CONFIG_FILE):
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                stored = json.load(f)
                # Merge with env defaults (stored values take priority)
                defaults = _env_defaults()
                defaults.update(stored)
                return defaults
    except Exception as e:
        logger.warning(f"Could not read config file: {e}")
    
    return _env_defaults()


def save_config(data: dict) -> bool:
    """Save config to JSON file"""
    try:
        os.makedirs(os.path.dirname(CONFIG_FILE), exist_ok=True)
        # Never store admin password in plain, keep it as-is if not changed
        existing = get_config()
        # If password is the masked placeholder, don't overwrite
        if data.get("admin_password") == "••••••••":
            data["admin_password"] = existing.get("admin_password", "")
        
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        logger.info("Configuration saved successfully")
        return True
    except Exception as e:
        logger.error(f"Could not save config: {e}")
        return False
