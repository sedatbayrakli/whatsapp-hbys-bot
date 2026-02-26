import asyncio
from core.database import MSSQLDatabase
from core.queries.auth import GET_USER_BY_SSN
from config import settings

def test_query():
    db = MSSQLDatabase()
    try:
        print("Bağlanıyor...")
        db.connect()
        print("Sorgu çalıştırılıyor...")
        results = db.execute_query(GET_USER_BY_SSN, '27982596154')  # No tuple
        print("Sonuç:", results)
    except Exception as e:
        print("HATA OLUŞTU:", str(e))
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_query()
