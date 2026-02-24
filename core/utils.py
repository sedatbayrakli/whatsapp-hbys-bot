import hashlib
import random
import string

def md5_hash(text: str) -> str:
    """Metni MD5 formatında hashler (Medware uyumlu)"""
    return hashlib.md5(text.encode('utf-8')).hexdigest().upper()

def generate_2fa_code(length: int = 6) -> str:
    """6 haneli sayısal doğrulama kodu üretir"""
    return ''.join(random.choices(string.digits, k=length))
