"""
WhatsApp Botu için MSSQL Veritabanı Bağlayıcısı
"""
import pymssql
import logging
from typing import List, Dict, Any, Optional, Tuple
from contextlib import contextmanager
from config import settings

logger = logging.getLogger("Database")


class MSSQLDatabase:
    """MSSQL Veritabanı bağlantısı ve sorgu yürütücü"""
    
    def __init__(self):
        self.server = settings.DB_SERVER
        self.port = settings.DB_PORT
        self.user = settings.DB_USER
        self.password = settings.DB_PASSWORD
        self.database = settings.DB_NAME
        self._conn = None
        
    def connect(self) -> bool:
        """Veritabanı bağlantısını kurar"""
        try:
            self._conn = pymssql.connect(
                server=self.server,
                port=self.port,
                user=self.user,
                password=self.password,
                database=self.database,
                charset='utf8', # Emojiler için utf8 gerekli
                login_timeout=30,
                timeout=30
            )
            logger.info(f"MSSQL bağlantısı kuruldu: {self.server}:{self.port}/{self.database}")
            return True
        except Exception as e:
            logger.error(f"MSSQL bağlantısı başarısız: {e}")
            return False
    
    def disconnect(self):
        """Veritabanı bağlantısını kapatır"""
        if self._conn:
            self._conn.close()
            self._conn = None
            logger.info("MSSQL bağlantısı kesildi")
    
    @contextmanager
    def get_cursor(self, as_dict: bool = True):
        """Veritabanı imleci (cursor) için context manager"""
        if not self._conn:
            if not self.connect():
                raise ConnectionError("Veritabanı sunucusuna bağlanılamadı.")
        
        cursor = self._conn.cursor(as_dict=as_dict)
        try:
            yield cursor
        finally:
            cursor.close()
    
    def execute_query(
        self, 
        query: str, 
        params: Optional[Tuple] = None
    ) -> List[Dict[str, Any]]:
        """
        SELECT sorgusunu yürütür ve sonuçları sözlük listesi olarak döner
        
        Argümanlar:
            query: SQL sorgu metni
            params: Sorgu parametreleri demeti
            
        Dönüş:
            Sütun isimlerini anahtar olarak kullanan sözlük listesi
        """
        try:
            with self.get_cursor(as_dict=True) as cursor:
                if params:
                    cursor.execute(query, params)
                else:
                    cursor.execute(query)
                
                results = cursor.fetchall()
                logger.debug(f"Sorgu yürütüldü, {len(results)} satır döndü")
                return results
                
        except (pymssql.OperationalError, pymssql.InterfaceError) as conn_err:
            logger.warning(f"Bağlantı düştü, yeniden bağlanılıyor... ({conn_err})")
            self.disconnect()
            self.connect()
            # 1 kere tekrar dene
            with self.get_cursor(as_dict=True) as cursor:
                if params:
                    cursor.execute(query, params)
                else:
                    cursor.execute(query)
                results = cursor.fetchall()
                return results

        except Exception as e:
            logger.error(f"Sorgu yürütme hatası: {e}")
            raise
    
    def execute_procedure(
        self, 
        proc_name: str, 
        params: Optional[Tuple] = None
    ) -> List[Dict[str, Any]]:
        """
        Saklı yordam (Stored Procedure) yürütür
        
        Argümanlar:
            proc_name: Saklı yordam adı
            params: Yordam parametreleri demeti
            
        Dönüş:
            Sonuçları içeren sözlük listesi
        """
        try:
            with self.get_cursor(as_dict=True) as cursor:
                # Yordam çağırma metnini oluştur
                if params:
                    placeholders = ", ".join(["%s"] * len(params))
                    call_str = f"EXEC {proc_name} {placeholders}"
                    cursor.execute(call_str, params)
                else:
                    cursor.execute(f"EXEC {proc_name}")
                
                # Sonuçları almaya çalış (bazı yordamlar veri dönmeyebilir)
                try:
                    results = cursor.fetchall()
                    logger.debug(f"Yordam {proc_name} yürütüldü, {len(results)} satır döndü")
                    return results
                except:
                    # Alınacak sonuç yok (INSERT/UPDATE yordamları)
                    if self._conn:
                        self._conn.commit()
                    return []
                    
        except Exception as e:
            logger.error(f"Yordam yürütme hatası ({proc_name}): {e}")
            raise
    
    def execute_non_query(
        self, 
        query: str, 
        params: Optional[Tuple] = None
    ) -> int:
        """
        INSERT, UPDATE, DELETE sorgularını yürütür
        
        Argümanlar:
            query: SQL sorgu metni
            params: Sorgu parametreleri demeti
            
        Dönüş:
            Etkilenen satır sayısı
        """
        try:
            with self.get_cursor(as_dict=False) as cursor:
                if params:
                    cursor.execute(query, params)
                else:
                    cursor.execute(query)
                
                self._conn.commit()
                affected = cursor.rowcount
                logger.debug(f"Sorgu (non-query) yürütüldü, {affected} satır etkilendi")
                return affected
                
        except (pymssql.OperationalError, pymssql.InterfaceError) as conn_err:
            logger.warning(f"Bağlantı düştü, yeniden bağlanılıyor... ({conn_err})")
            self.disconnect()
            self.connect()
            with self.get_cursor(as_dict=False) as cursor:
                if params:
                    cursor.execute(query, params)
                else:
                    cursor.execute(query)
                self._conn.commit()
                return cursor.rowcount

        except Exception as e:
            if self._conn:
                self._conn.rollback()
            logger.error(f"Sorgu yürütme hatası: {e}")
            raise
    
    def test_connection(self) -> Tuple[bool, str]:
        """Veritabanı bağlantısını test eder"""
        try:
            with self.get_cursor(as_dict=False) as cursor:
                cursor.execute("SELECT @@VERSION")
                result = cursor.fetchone()
                return True, str(result[0]) if result else "Bağlı"
        except Exception as e:
            return False, str(e)


# Global veritabanı nesnesi
db = MSSQLDatabase()