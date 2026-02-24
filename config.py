"""
WhatsApp MSSQL Botu için Konfigürasyon Ayarları
Önce /data/config.json (yönetim paneli) dosyasından okur, yoksa ortam değişkenlerine (env vars) başvurur.
"""
import os
from dotenv import load_dotenv

load_dotenv()


def _load():
    """Konfigürasyonu yükler, JSON dosyasını ortam değişkenlerine tercih eder"""
    try:
        from core.admin_config import get_config
        cfg = get_config()
        return cfg
    except Exception as e:
        print(f"Konfigürasyon yükleme hatası: {e}")
    return {}


_cfg = _load()


class Config:
    """Uygulama Konfigürasyonu - JSON ayarları ortam değişkenlerinden (env vars) önceliklidir"""

    def __init__(self):
        # Evolution API Ayarları
        self.EVOLUTION_API_URL = _cfg.get("evolution_api_url") or os.getenv("EVOLUTION_API_URL", "")
        self.EVOLUTION_API_KEY = _cfg.get("evolution_api_key") or os.getenv("EVOLUTION_API_KEY", "")
        self.EVOLUTION_INSTANCE_NAME = _cfg.get("evolution_instance_name") or os.getenv("EVOLUTION_INSTANCE_NAME", "default")

        # MSSQL Veritabanı Ayarları
        self.DB_SERVER = _cfg.get("db_server") or os.getenv("DB_SERVER", "localhost")
        self.DB_PORT = int(_cfg.get("db_port") or os.getenv("DB_PORT", "1433"))
        self.DB_USER = _cfg.get("db_user") or os.getenv("DB_USER", "sa")
        self.DB_PASSWORD = _cfg.get("db_password") or os.getenv("DB_PASSWORD", "")
        self.DB_NAME = _cfg.get("db_name") or os.getenv("DB_NAME", "HBYS_DB")

        # Güvenlik Ayarları
        _allowed_raw = _cfg.get("allowed_numbers") or os.getenv("ALLOWED_NUMBERS", "")
        self.ALLOWED_NUMBERS = [n.strip() for n in _allowed_raw.split(",") if n.strip()]

        _admin_raw = _cfg.get("admin_numbers") or os.getenv("ADMIN_NUMBERS", "")
        self.ADMIN_NUMBERS = [n.strip() for n in _admin_raw.split(",") if n.strip()]

        self.COMMAND_PERMISSIONS = _cfg.get("command_permissions") or {}
        self.TIMEZONE_OFFSET = int(_cfg.get("timezone_offset") or os.getenv("TIMEZONE_OFFSET", "3"))

        # Webhook Ayarları
        self.WEBHOOK_VERIFY_TOKEN = _cfg.get("webhook_verify_token") or os.getenv("WEBHOOK_VERIFY_TOKEN", "default_token")

        # Uygulama Ayarları
        self.APP_HOST = os.getenv("APP_HOST", "0.0.0.0")
        self.APP_PORT = int(os.getenv("APP_PORT", "8001"))
        self.DEBUG = os.getenv("DEBUG", "false").lower() == "true"


# Global ayar nesnesi
settings = Config()