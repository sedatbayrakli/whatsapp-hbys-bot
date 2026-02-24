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
        # Telefonu olsun olmasın tüm aktif personeli yükle (ama Resource_Key'i olanları)
        # ISNULL kullanarak NULL isim/soyisim birleştirme hatasını önle
        results = db.execute_query("""
            SELECT 
                CAST(ISNULL(Name, '') + ' ' + ISNULL(Surname, '') AS NVARCHAR(MAX)) AS FullName,
                ISNULL(Mobile_Tel1, '') AS Phone,
                Resource_Key
            FROM T_PersonMast WITH (NOLOCK)
            WHERE Is_Active = 1
              AND Resource_Key IS NOT NULL
              AND Resource_Key > 0
        """)
        
        _cache = {}
        for row in results:
            full_name = row.get("FullName", "").strip()
            if not full_name:
                continue
                
            res_key = row.get("Resource_Key")
            phone_raw = row.get("Phone", "")
            phone_norm = _normalize_phone(phone_raw) if phone_raw else None
            
            # Veriyi sakla
            doc_data = {
                "name": full_name,
                "resource_key": res_key,
                "phone": phone_norm
            }
            
            # Telefon varsa telefona göre de indeksle (eski mantık için)
            if phone_norm and len(phone_norm) >= 10:
                _cache[phone_norm] = doc_data
            
            # İsim araması için Resource_Key ile de saklayabiliriz veya ayrı bir liste tutabiliriz
            # Şimdilik find_doctors_by_name tüm değerleri gezdiği için her halükarda bulunur.
            # Ama her doktorun en azından telefonsuz da olsa aranabilmesi için liste bazlı saklayalım.
            _cache[f"rk_{res_key}"] = doc_data
        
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
    matches = {} # resource_key -> info
    for info in _cache.values():
        if query in info["name"].lower():
            matches[info["resource_key"]] = info
    
    return list(matches.values())


def is_loaded() -> bool:
    """Listenin yüklenip yüklenmediğini döner"""
    return _cache_loaded
