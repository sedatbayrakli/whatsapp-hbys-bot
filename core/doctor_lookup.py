"""
Doctor Lookup - Matches WhatsApp numbers to resource keys from T_PersonMast
"""
import logging
import re
from typing import Optional

logger = logging.getLogger("DoctorLookup")

# Cache: {normalized_phone: {"name": str, "resource_key": int}}
_cache: dict = {}
_cache_loaded = False


def _normalize_phone(phone: str) -> str:
    """Normalize phone number to 10-digit Turkish format (5XXXXXXXXX)"""
    digits = re.sub(r'\D', '', str(phone))
    if digits.startswith('90') and len(digits) == 12:
        digits = digits[2:]   # 905xxxxxxx → 5xxxxxxx (but we keep 10 digits: 05xx→5xx logic)
    if digits.startswith('0') and len(digits) == 11:
        digits = digits[1:]   # 05xxxxxxxx → 5xxxxxxxx
    return digits  # Returns 10 digits like 5XXXXXXXXX


def load_doctors(db) -> bool:
    """Load doctor-phone mapping from database"""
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
        logger.info(f"Doctor lookup loaded: {len(_cache)} doctors with phone numbers")
        return True
    except Exception as e:
        logger.warning(f"Doctor lookup failed: {e}")
        return False


def find_doctor(sender_number: str) -> Optional[dict]:
    """
    Find doctor info by WhatsApp sender number.
    sender_number comes as '905XXXXXXXXX' format from Evolution API.
    Returns {"name": str, "resource_key": int} or None.
    """
    normalized = _normalize_phone(sender_number)
    return _cache.get(normalized)


def is_loaded() -> bool:
    return _cache_loaded
