"""
Doktor Sorgulama - WhatsApp numarasını T_PersonMast tablosundaki resource_key ile eşleştirir
"""
import logging
import re
from typing import Optional

logger = logging.getLogger("DoctorLookup")

# Önbellek: {normalize_numara: {"name": str, "resource_key": int}}
_cache: dict = {}
_cache_loaded = False


def _normalize_phone(phone: str) -> str:
    """Telefon numarasını 10 haneli Türkiye formatına (5XXXXXXXXX) getirir"""
    digits = re.sub(r'\D', '', str(phone))
    if digits.startswith('90') and len(digits) == 12:
        digits = digits[2:]   # 905xxxxxxx → 5xxxxxxx
    if digits.startswith('0') and len(digits) == 11:
        digits = digits[1:]   # 05xxxxxxxx → 5xxxxxxxx
    return digits  # 5XXXXXXXXX gibi 10 hane döner


def load_doctors(db) -> bool:
    """Doktor-telefon eşleşmesini veritabanından yükler"""
    global _cache, _cache_loaded
    try:
        results = db.execute_query("""
            SELECT 
                Name + ' ' + Surname AS FullName,
                ISNULL(Mobile_Tel1, '') AS Phone,
                Resource_Key
            FROM T_PersonMast WITH (NOLOCK)
            WHERE group_key = 1 
              AND Is_Active = 1
              AND Resource_Key IS NOT NULL
              AND Mobile_Tel1 IS NOT NULL
              AND Mobile_Tel1 != ''
        """)
        
        _cache = {}
        for row in results:
            phone = _normalize_phone(row.get("Phone", ""))
            if phone and len(phone) >= 10:
                _cache[phone] = {
                    "name": row.get("FullName", "Bilinmiyor"),
                    "resource_key": row.get("Resource_Key")
                }
        
        _cache_loaded = True
        logger.info(f"Doktor listesi yüklendi: {len(_cache)} kayıt")
        return True
    except Exception as e:
        logger.warning(f"Doktor listesi yüklenemedi: {e}")
        return False


def find_doctor(sender_number: str) -> Optional[dict]:
    """
    WhatsApp numarasından doktor bilgisini bulur.
    sender_number '905XXXXXXXXX' formatında gelir.
    """
    normalized = _normalize_phone(sender_number)
    return _cache.get(normalized)


def find_doctors_by_name(query: str) -> list:
    """
    İsim sorgusuna göre eşleşen doktorları bulur (LIKE araması gibi).
    """
    if not query or len(query) < 2:
        return []
    
    query = query.lower()
    matches = []
    for info in _cache.values():
        if query in info["name"].lower():
            matches.append(info)
    
    return matches


def is_loaded() -> bool:
    """Listenin yüklenip yüklenmediğini döner"""
    return _cache_loaded
