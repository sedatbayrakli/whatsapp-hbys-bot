"""
Yönetim Paneli Yapılandırma Yöneticisi - JSON tabanlı kalıcı konfigürasyon
"""
import json
import os
import logging
from typing import Optional

logger = logging.getLogger("AdminConfig")

CONFIG_FILE = os.getenv("CONFIG_FILE", "/data/config.json")


def _safe_url(value: str, default: str = "") -> str:
    """Değer gerçek bir URL gibi görünüyorsa döner, aksi halde varsayılanı döner"""
    if not value:
        return default
    # http/https ile başlamıyorsa muhtemelen genişletilmemiş bir env var ismidir
    if not value.startswith(("http://", "https://")):
        return default
    return value


def _env_defaults() -> dict:
    """Ortam değişkenlerinden (env vars) varsayılan değerleri yükler"""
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
        "command_permissions": {}, # Dict: { "905...": ["!ciro", "!hasta"] }
        "timezone_offset": int(os.getenv("TIMEZONE_OFFSET", "3")),
        "webhook_verify_token": os.getenv("WEBHOOK_VERIFY_TOKEN", "default_token"),
        "admin_username": os.getenv("ADMIN_USERNAME", "admin"),
        "admin_password": os.getenv("ADMIN_PASSWORD", "hbys_admin_2024"),
    }


def get_config() -> dict:
    """Yapılandırmayı JSON dosyasından okur, yoksa varsayılanlara (env) başvurur"""
    try:
        if os.path.exists(CONFIG_FILE):
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                stored = json.load(f)
                # Varsayılanlarla birleştir (kayıtlı değerler önceliklidir)
                defaults = _env_defaults()
                defaults.update(stored)
                return defaults
    except Exception as e:
        logger.warning(f"Yapılandırma dosyası okunamadı: {e}")
    
    return _env_defaults()


def save_config(data: dict) -> bool:
    """Yapılandırmayı JSON dosyasına kaydeder"""
    try:
        os.makedirs(os.path.dirname(CONFIG_FILE), exist_ok=True)
        # Admin şifresini asla ham saklama, değişmediyse olduğu gibi bırak
        existing = get_config()
        # Eğer şifre maskelenmiş bir değerse üzerine yazma
        if data.get("admin_password") == "••••••••":
            data["admin_password"] = existing.get("admin_password", "")
        
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        logger.info("Yapılandırma başarıyla kaydedildi")
        return True
    except Exception as e:
        logger.error(f"Yapılandırma kaydedilemedi: {e}")
        return False
