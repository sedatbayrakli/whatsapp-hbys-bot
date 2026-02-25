import time
import logging
from typing import Dict, Any, Optional

logger = logging.getLogger("SessionManager")

class SessionState:
    IDLE = "IDLE"
    WAITING_TC = "WAITING_TC"
    WAITING_ACCOUNT = "WAITING_ACCOUNT"
    WAITING_CODE = "WAITING_CODE"
    WAITING_NEW_PASS = "WAITING_NEW_PASS"

class SessionManager:
    """WhatsApp kullanıcı oturumlarını (state) yönetir"""
    
    def __init__(self, expiry_seconds: int = 45):
        self.sessions: Dict[str, Dict[str, Any]] = {}
        self.expiry_seconds = expiry_seconds

    def get_session(self, sender: str) -> Optional[Dict[str, Any]]:
        """Kullanıcının mevcut oturumunu döner, süresi dolmuşsa EXPIRED döner"""
        if sender in self.sessions:
            session = self.sessions[sender]
            if time.time() - session["last_activity"] > self.expiry_seconds:
                logger.info(f"Oturum zaman aşımına uğradı: {sender}")
                del self.sessions[sender]
                return {"state": "EXPIRED"}
            return session
        return None

    def create_session(self, sender: str, state: str, data: Dict[str, Any] = None):
        """Yeni bir oturum başlatır veya mevcudu günceller"""
        self.sessions[sender] = {
            "state": state,
            "data": data or {},
            "last_activity": time.time(),
            "attempts": 0
        }
        logger.info(f"Yeni oturum başladı: {sender} - State: {state}")

    def update_session(self, sender: str, state: str = None, data_update: Dict[str, Any] = None, reset_attempts: bool = True):
        """Oturumun durumunu veya verisini günceller"""
        if sender in self.sessions:
            if state:
                self.sessions[sender]["state"] = state
            if data_update:
                self.sessions[sender]["data"].update(data_update)
            if reset_attempts:
                self.sessions[sender]["attempts"] = 0
            self.sessions[sender]["last_activity"] = time.time()

    def clear_session(self, sender: str):
        """Oturumu sonlandırır"""
        if sender in self.sessions:
            del self.sessions[sender]
            logger.info(f"Oturum sonlandırıldı: {sender}")

    def increment_attempts(self, sender: str) -> int:
        """Deneme sayısını artırır"""
        if sender in self.sessions:
            self.sessions[sender]["attempts"] += 1
            return self.sessions[sender]["attempts"]
        return 0

# Global session manager instance (45 saniye timeout)
sessions = SessionManager(expiry_seconds=45)
