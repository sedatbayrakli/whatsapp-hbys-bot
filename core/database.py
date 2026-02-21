"""
MSSQL Database Connector for WhatsApp Bot
"""
import pymssql
import logging
from typing import List, Dict, Any, Optional, Tuple
from contextlib import contextmanager
from config import settings

logger = logging.getLogger("Database")


class MSSQLDatabase:
    """MSSQL Database connection and query handler"""
    
    def __init__(self):
        self.server = settings.DB_SERVER
        self.port = settings.DB_PORT
        self.user = settings.DB_USER
        self.password = settings.DB_PASSWORD
        self.database = settings.DB_NAME
        self._conn = None
        
    def connect(self) -> bool:
        """Establish database connection"""
        try:
            self._conn = pymssql.connect(
                server=self.server,
                port=self.port,
                user=self.user,
                password=self.password,
                database=self.database,
                charset='utf8'
            )
            logger.info(f"Connected to MSSQL: {self.server}:{self.port}/{self.database}")
            return True
        except Exception as e:
            logger.error(f"Failed to connect to MSSQL: {e}")
            return False
    
    def disconnect(self):
        """Close database connection"""
        if self._conn:
            self._conn.close()
            self._conn = None
            logger.info("Disconnected from MSSQL")
    
    @contextmanager
    def get_cursor(self, as_dict: bool = True):
        """Context manager for database cursor"""
        if not self._conn:
            self.connect()
        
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
        Execute a SELECT query and return results as list of dicts
        
        Args:
            query: SQL query string
            params: Query parameters tuple
            
        Returns:
            List of dictionaries with column names as keys
        """
        try:
            with self.get_cursor(as_dict=True) as cursor:
                if params:
                    cursor.execute(query, params)
                else:
                    cursor.execute(query)
                
                results = cursor.fetchall()
                logger.debug(f"Query executed, returned {len(results)} rows")
                return results
                
        except Exception as e:
            logger.error(f"Query execution error: {e}")
            raise
    
    def execute_procedure(
        self, 
        proc_name: str, 
        params: Optional[Tuple] = None
    ) -> List[Dict[str, Any]]:
        """
        Execute a stored procedure
        
        Args:
            proc_name: Stored procedure name
            params: Procedure parameters tuple
            
        Returns:
            List of dictionaries with results
        """
        try:
            with self.get_cursor(as_dict=True) as cursor:
                # Build procedure call string
                if params:
                    placeholders = ", ".join(["%s"] * len(params))
                    call_str = f"EXEC {proc_name} {placeholders}"
                    cursor.execute(call_str, params)
                else:
                    cursor.execute(f"EXEC {proc_name}")
                
                # Try to fetch results (some procedures may not return data)
                try:
                    results = cursor.fetchall()
                    logger.debug(f"Procedure {proc_name} executed, returned {len(results)} rows")
                    return results
                except:
                    # No results to fetch (INSERT/UPDATE procedures)
                    if self._conn:
                        self._conn.commit()
                    return []
                    
        except Exception as e:
            logger.error(f"Procedure execution error ({proc_name}): {e}")
            raise
    
    def execute_non_query(
        self, 
        query: str, 
        params: Optional[Tuple] = None
    ) -> int:
        """
        Execute INSERT, UPDATE, DELETE queries
        
        Args:
            query: SQL query string
            params: Query parameters tuple
            
        Returns:
            Number of affected rows
        """
        try:
            with self.get_cursor(as_dict=False) as cursor:
                if params:
                    cursor.execute(query, params)
                else:
                    cursor.execute(query)
                
                self._conn.commit()
                affected = cursor.rowcount
                logger.debug(f"Non-query executed, {affected} rows affected")
                return affected
                
        except Exception as e:
            if self._conn:
                self._conn.rollback()
            logger.error(f"Non-query execution error: {e}")
            raise
    
    def test_connection(self) -> Tuple[bool, str]:
        """Test database connection"""
        try:
            with self.get_cursor(as_dict=False) as cursor:
                cursor.execute("SELECT @@VERSION")
                result = cursor.fetchone()
                return True, str(result[0]) if result else "Connected"
        except Exception as e:
            return False, str(e)


# Global database instance
db = MSSQLDatabase()