"""
Configuration settings for WhatsApp MSSQL Bot
"""
import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    """Application configuration from environment variables"""
    
    # Evolution API Settings
    EVOLUTION_API_URL = os.getenv("EVOLUTION_API_URL", "http://localhost:8080")
    EVOLUTION_API_KEY = os.getenv("EVOLUTION_API_KEY", "")
    EVOLUTION_INSTANCE_NAME = os.getenv("EVOLUTION_INSTANCE_NAME", "default")
    
    # MSSQL Database Settings
    DB_SERVER = os.getenv("DB_SERVER", "localhost")
    DB_PORT = int(os.getenv("DB_PORT", "1433"))
    DB_USER = os.getenv("DB_USER", "sa")
    DB_PASSWORD = os.getenv("DB_PASSWORD", "")
    DB_NAME = os.getenv("DB_NAME", "HBYS_DB")
    
    # Security Settings
    ALLOWED_NUMBERS = [
        n.strip() for n in os.getenv("ALLOWED_NUMBERS", "").split(",") if n.strip()
    ]
    ADMIN_NUMBERS = [
        n.strip() for n in os.getenv("ADMIN_NUMBERS", "").split(",") if n.strip()
    ]
    
    # Webhook Settings
    WEBHOOK_VERIFY_TOKEN = os.getenv("WEBHOOK_VERIFY_TOKEN", "default_token")
    
    # App Settings
    APP_HOST = os.getenv("APP_HOST", "0.0.0.0")
    APP_PORT = int(os.getenv("APP_PORT", "8001"))
    DEBUG = os.getenv("DEBUG", "false").lower() == "true"


# Global settings instance
settings = Config()