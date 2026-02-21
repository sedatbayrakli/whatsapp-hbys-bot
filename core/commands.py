"""
Command Processor for WhatsApp Bot
Handles predefined SQL queries and stored procedures
"""
import logging
from typing import Optional, List, Dict, Any
from datetime import datetime, date
from decimal import Decimal
from core.database import db
from config import settings
from core.queries import QUERIES
from core.queries.examination import PERSONAL_RANDEVU_QUERY
from core import doctor_lookup

logger = logging.getLogger("CommandProcessor")


class CommandProcessor:
    """Process WhatsApp commands and execute SQL queries"""
    
    def __init__(self):
        # Predefined query templates
        self.queries = QUERIES
        
        # Stored procedure mappings
        self.procedures = {
            "!proc_bakiye": {
                "proc_name": "sp_GetBakiye",
                "params_count": 1,
                "description": "Hasta bakiye sorgulama (parametre: hasta_id)"
            },
            "!proc_istek": {
                "proc_name": "sp_GetIstekler",
                "params_count": 1,
                "description": "Hasta istekleri (parametre: hasta_id)"
            }
        }
    
    def process(self, text: str, sender: str) -> Optional[str]:
        """
        Process incoming message and return response
        
        Args:
            text: Message text
            sender: Sender phone number
            
        Returns:
            Response text or None if no matching command
        """
        text = text.strip()
        parts = text.split()
        
        if not parts:
            return None
        
        # Support both '!' and '/' as command prefixes
        if not (text.startswith("!") or text.startswith("/")):
            return None
            
        # Normalize command: treat '/' as '!' internally
        command = parts[0].lower()
        if command.startswith("/"):
            command = "!" + command[1:]
            
        args = parts[1:] if len(parts) > 1 else []
        
        # Check if sender is authorized
        # Access granted if: ALLOWED_NUMBERS is empty (open) OR sender is in ALLOWED_NUMBERS OR sender is a registered doctor
        if settings.ALLOWED_NUMBERS and sender not in settings.ALLOWED_NUMBERS:
            if not doctor_lookup.find_doctor(sender):
                logger.warning(f"Unauthorized access from {sender}")
                return "Yetkisiz erisim. Bu botu kullanma izniniz yok."
        
        # Handle help command
        if command in ["!help", "!yardim", "!yardım", "!komutlar"]:
            return self._get_help_text()
        
        # Handle test command
        if command == "!test":
            return self._test_connection()
        
        # Handle raw SQL (admin only)
        if command == "!sql":
            return self._handle_raw_sql(text, sender, args)
        
        # Handle stored procedures
        if command in self.procedures:
            return self._handle_procedure(command, args, sender)
        
        # Check for predefined queries
        for query_name, config in self.queries.items():
            if command in config["keywords"]:
                # Special: !randevu — route to personal view if doctor
                if command in ["!randevu", "!randevular", "!appointment"]:
                    doctor = doctor_lookup.find_doctor(sender)
                    if doctor:
                        return self._execute_doctor_appointments(
                            doctor, args, sender
                        )
                return self._execute_predefined_query(query_name, config, args, sender)
        
        # No matching command
        return None
    
    def _get_help_text(self) -> str:
        """Generate help text with available commands"""
        help_text = "🤖 *HBYS WhatsApp Asistanı*\n"
        help_text += "━━━━━━━━━━━━━━━━━━━\n\n"
        
        help_text += "Aşağıdaki komutları kullanarak hastane verilerine anında ulaşabilirsiniz:\n\n"
        
        help_text += "💰 *CİRO RAPORLARI*\n"
        help_text += "👉 `!ciro` (Bugünün net cirosunu getirir)\n"
        help_text += "👉 `!ciro dün` (Dünün net cirosunu getirir)\n"
        help_text += "👉 `!ciro 2024-05-15` (Belirli bir tarihin cirosunu getirir)\n"
        help_text += "👉 `!ciro 2024-05-01:2024-05-15` (İki tarih arası ciroyu getirir)\n"
        help_text += "👉 `!kurum` (Kurum bazlı tahakkuk/tahsilat hakediş özeti)\n"
        help_text += "👉 `!kurum 2024-05-01:2024-05-15` (İki tarih arası hakediş özeti - Maks 1 Ay)\n\n"
        
        help_text += "🏥 *MUAYENE SAYILARI*\n"
        help_text += "👉 `!muayene` (Bugünkü poliklinik hasta sayılarını gruplu getirir)\n"
        help_text += "👉 `!muayene dün` (Dünkü kayıtları getirir)\n"
        help_text += "👉 `!muayene 2024-05-01:2024-05-15` (İki tarih aralığını gruplar)\n\n"
        
        help_text += "📦 *STOK SORGULAMA*\n"
        help_text += "👉 `!stok parol` (İçinde 'parol' geçen tüm ilaçların depolarını ve miktarlarını getirir)\n"
        help_text += "👉 `!stok sargı` ('sargı' geçen tüm malzemeleri listeler)\n"
        help_text += "⚠️ _Stok sorgusunda kelime yazmak zorunludur. (Sanal ve Order depoları hariç tutulur.)_\n\n"
        
        help_text += "━━━━━━━━━━━━━━━━━━━\n"
        help_text += "🛠️ *DİĞER KOMUTLAR*\n"
        help_text += "👉 `!yardim` (Bu menüyü tekrar gösterir)\n"
        help_text += "👉 `!test` (Sistem bağlantılarını kontrol eder)\n"
        
        return help_text
    
    def _test_connection(self) -> str:
        """Test database and API connections"""
        db_ok, db_msg = db.test_connection()
        api_ok = evolution.check_connection()
        
        response = "Baglanti Durumu:\n\n"
        response += f"Veritabani: {'OK' if db_ok else 'HATA'}\n"
        if not db_ok:
            response += f"Hata: {db_msg[:100]}\n"
        response += f"WhatsApp API: {'OK' if api_ok else 'HATA'}\n"
        
        return response
    
    def _handle_raw_sql(self, text: str, sender: str, args: list) -> str:
        """Handle raw SQL command (admin only)"""
        # Check if sender is admin
        if sender not in settings.ADMIN_NUMBERS:
            return "Bu komut sadece adminler tarafindan kullanilabilir."
        
        if not args:
            return "Kullanim: !sql <sorgu>\nOrnek: !sql SELECT TOP 5 * FROM HASTA"
        
        query = " ".join(args)
        
        # Security check - prevent dangerous operations
        dangerous_keywords = ["DROP", "TRUNCATE", "DELETE FROM", "ALTER"]
        for keyword in dangerous_keywords:
            if keyword in query.upper():
                return f"Güvenlik uyarisi: '{keyword}' komutu yasak."
        
        try:
            results = db.execute_query(query)
            return self._format_results(results, "SQL Sonucu")
        except Exception as e:
            return f"SQL Hatasi: {str(e)}"
    
    def _handle_procedure(self, command: str, args: list, sender: str) -> str:
        """Handle stored procedure execution"""
        proc_config = self.procedures[command]
        proc_name = proc_config["proc_name"]
        required_params = proc_config["params_count"]
        
        if len(args) < required_params:
            return f"Kullanim: {command} <parametre>\n{proc_config['description']}"
        
        try:
            params = tuple(args[:required_params])
            results = db.execute_procedure(proc_name, params)
            return self._format_results(results, f"{proc_name} Sonucu")
        except Exception as e:
            return f"Procedure Hatasi: {str(e)}"
    
    def _execute_doctor_appointments(
        self,
        doctor: dict,
        args: list,
        sender: str
    ) -> str:
        """Execute personal appointment query for a matched doctor"""
        from datetime import timedelta
        start_date = datetime.now()
        end_date = datetime.now()

        if args:
            param = args[0].lower()
            if param in ["dun", "dün", "yesterday"]:
                start_date = end_date = datetime.now() - timedelta(days=1)
            elif param in ["yarin", "yarın", "tomorrow"]:
                start_date = end_date = datetime.now() + timedelta(days=1)
            elif param in ["hafta", "buhafta", "week"]:
                start_date = datetime.now() - timedelta(days=datetime.now().weekday())
            elif param in ["ay", "buay", "month"]:
                start_date = datetime.now().replace(day=1)
            else:
                try:
                    if ":" in param or "/" in param:
                        sep = ":" if ":" in param else "/"
                        s, e = param.split(sep)
                        start_date = datetime.strptime(s, "%Y-%m-%d")
                        end_date = datetime.strptime(e, "%Y-%m-%d")
                    else:
                        start_date = end_date = datetime.strptime(param, "%Y-%m-%d")
                except ValueError:
                    pass

        query = PERSONAL_RANDEVU_QUERY
        query = query.replace("{START_DATE}", start_date.strftime("%Y-%m-%d 00:00:00"))
        query = query.replace("{END_DATE}", end_date.strftime("%Y-%m-%d 23:59:59"))
        query = query.replace("{RESOURCE_KEY}", str(doctor["resource_key"]))
        query = query.replace("{DOCTOR_NAME}", doctor.get("name", "Dr."))

        try:
            results = db.execute_query(query)
            if not results:
                return f"📌 {start_date.strftime('%d.%m.%Y')} için randevu kaydı bulunamadı."
            return self._format_results(results, "Randevularım", start_date=start_date, end_date=end_date)
        except Exception as e:
            logger.error(f"Doctor appointment query error: {e}")
            return f"❌ Sorgu hatası: {str(e)}"

    def _execute_predefined_query(
        self, 
        query_name: str, 
        config: dict, 
        args: list,
        sender: str = ""
    ) -> str:
        """Execute a predefined query"""
        query = config["query"]
        
        # Sub-command help: e.g. !ciro yardim
        if args and args[0].lower() in ["yardim", "yardım", "help"]:
            help_msg = f"ℹ️ *{config['description']}*\n"
            help_msg += f"Kullanılabilir kelimeler: {', '.join(config['keywords'])}\n\n"
            help_msg += "Kullanım Şekilleri:\n"
            
            if "{SEARCH_TERM}" in query:
                help_msg += f"👉 `{config['keywords'][0]} aranan_kelime`\n"
            else:
                help_msg += f"👉 `{config['keywords'][0]}` (Bugün)\n"
                help_msg += f"👉 `{config['keywords'][0]} dün` (Dün)\n"
                if any(k in config["keywords"] for k in ["!randevu", "!randevular"]):
                    help_msg += f"👉 `{config['keywords'][0]} yarın` (Yarın)\n"
                help_msg += f"👉 `{config['keywords'][0]} hafta` (Bu Haftanın Başı - Bugün)\n"
                help_msg += f"👉 `{config['keywords'][0]} ay` (Bu Ayın Başı - Bugün)\n"
                help_msg += f"👉 `{config['keywords'][0]} YYYY-MM-DD` (Belirli tarih)\n"
                help_msg += f"👉 `{config['keywords'][0]} YYYY-MM-DD:YYYY-MM-DD` (Tarih aralığı - Maksimum 1 ay)\n"
                
            return help_msg
            
        # Check if it requires a search term
        if "{SEARCH_TERM}" in query:
            if not args:
                return f"📌 Lütfen aramak istediğiniz kelimeyi komutun yanına yazın.\nÖrnek: {config['keywords'][0]} parol"
            
            # Simple SQL injection prevention
            search_term = " ".join(args).replace("'", "''")
            query = query.replace("{SEARCH_TERM}", search_term)
            
        start_date = datetime.now()
        end_date = datetime.now()
        
        # Handle date parameters if provided (only if it doesn't have a search term)
        if args and "{SEARCH_TERM}" not in config["query"]:
            param = args[0].lower()
            if param in ["dun", "dün", "yesterday"]:
                start_date = datetime.now() - __import__("datetime").timedelta(days=1)
                end_date = start_date
                
                # Replace GETDATE() with DATEADD(day, -1, GETDATE())
                query = query.replace(
                    "CAST(GETDATE() AS DATE)",
                    "DATEADD(day, -1, CAST(GETDATE() AS DATE))"
                )
            elif param in ["yarin", "yarın", "tomorrow"]:
                # Restricted to randevu commands only
                if any(k in config["keywords"] for k in ["!randevu", "!randevular"]):
                    start_date = datetime.now() + __import__("datetime").timedelta(days=1)
                    end_date = start_date
                    
                    query = query.replace(
                        "CAST(GETDATE() AS DATE)",
                        "DATEADD(day, 1, CAST(GETDATE() AS DATE))"
                    )
            elif param in ["hafta", "buhafta", "week"]:
                start_date = datetime.now() - __import__("datetime").timedelta(days=datetime.now().weekday())
                end_date = datetime.now()
                
                query = query.replace(
                    "CAST(GETDATE() AS DATE)",
                    f"CAST('{start_date.date()}' AS DATE)"
                )
            elif param in ["ay", "buay", "month"]:
                start_date = datetime.now().replace(day=1)
                end_date = datetime.now()
                
                query = query.replace(
                    "CAST(GETDATE() AS DATE)",
                    f"CAST('{start_date.date()}' AS DATE)"
                )
            else:
                try:
                    # Check for date range format: YYYY-MM-DD:YYYY-MM-DD or YYYY-MM-DD/YYYY-MM-DD
                    if ":" in param or "/" in param:
                        separator = ":" if ":" in param else "/"
                        start_str, end_str = param.split(separator)
                        
                        start_date = datetime.strptime(start_str, "%Y-%m-%d")
                        end_date = datetime.strptime(end_str, "%Y-%m-%d")
                        
                        # Apply maximum 31 days performance limit
                        if (end_date - start_date).days > 31:
                            return "⚠️ *Performans Uyarısı:*\nSistem kaynaklarını korumak amacıyla tek seferde maksimum 1 aylık (31 gün) sorgulama yapabilirsiniz. Lütfen tarih aralığını kısaltın."
                        if start_date > end_date:
                            return "⚠️ Hata: Başlangıç tarihi bitiş tarihinden büyük olamaz."
                        
                        # Replace GETDATE() for queries not using {START_DATE}
                        query = query.replace(
                            "CAST(GETDATE() AS DATE)",
                            f"CAST('{start_date.date()}' AS DATE)"
                        )
                    else:
                        param_date = datetime.strptime(param, "%Y-%m-%d")
                        start_date = param_date
                        end_date = param_date
                        
                        query = query.replace(
                            "CAST(GETDATE() AS DATE)",
                            f"CAST('{param_date.date()}' AS DATE)"
                        )
                except ValueError:
                    pass  # Use default query (today)

        # Restriction: Only !randevu can query future dates
        is_randevu = any(k in config["keywords"] for k in ["!randevu", "!randevular", "!appointment"])
        today = datetime.now()
        
        if not is_randevu:
            if start_date > today:
                start_date = today
            if end_date > today:
                end_date = today

        # Apply standard variable replacements to support {START_DATE} format queries
        query = query.replace("{START_DATE}", start_date.strftime("%Y-%m-%d 00:00:00"))
        query = query.replace("{END_DATE}", end_date.strftime("%Y-%m-%d 23:59:59"))
        
        try:
            results = db.execute_query(query)
            
            if not results:
                # Custom "no data" message showing the date
                date_str = start_date.strftime("%d.%m.%Y")
                if start_date.date() != end_date.date():
                    date_str = f"{date_str} - {end_date.strftime('%d.%m.%Y')}"
                return f"📌 {date_str} tarihi için sonuç bulunamadı.\nKomut: {config['keywords'][0]}"
            
            return self._format_results(results, config["description"], start_date, end_date)
            
        except Exception as e:
            logger.error(f"Query execution error: {e}")
            return f"❌ Sorgu hatası: {str(e)}"
    
    def _format_results(
        self, 
        results: List[Dict[str, Any]], 
        title: str,
        start_date: datetime = None,
        end_date: datetime = None
    ) -> str:
        """Format query results for WhatsApp message"""
        if not results:
            return f"Sonuc bulunamadi."
        
        response = ""
        
        # Date subtitle formatting
        date_subtitle = ""
        if start_date and end_date:
            if start_date.date() == end_date.date():
                date_subtitle = f" ({start_date.strftime('%d.%m.%Y')})"
            else:
                date_subtitle = f" ({start_date.strftime('%d.%m.%Y')} - {end_date.strftime('%d.%m.%Y')})"

        # Sadece __RAW__ ile başlayan bir kolon varsa başlığı gizle
        has_only_raw = len(results) > 0 and all(k.startswith("__RAW__") for k in results[0].keys())
        
        if not has_only_raw:
            response += f" {title}{date_subtitle}:\n"
            response += "-" * 30 + "\n"
        else:
            if "muayene" in title.lower():
                response += f"🏥 *MUAYENE SAYILARI RAPORU{date_subtitle}*\n"
                response += "━━━━━━━━━━━━━━━━━━━\n\n"
            elif "ciro" in title.lower() or "kasa" in title.lower():
                # We let the raw SQL header handle it for Ciro if it's raw, 
                # but since we just reverted to a generic raw in earlier step, 
                # let's inject date if missing. (Actually, we handled Ciro dynamically in SQL, 
                # so we can just let it pass.)
                pass
        
        # Limit results (increased to 100 for hospital scale)
        max_rows = 100
        for i, row in enumerate(results[:max_rows]):
            row_parts = []
            for key, value in row.items():
                if value is None:
                    if str(key).startswith("__RAW__"):
                        if start_date and end_date:
                            if start_date.date() == end_date.date():
                                _dlabel = start_date.strftime('%d.%m.%Y')
                            else:
                                _dlabel = f"{start_date.strftime('%d.%m.%Y')} - {end_date.strftime('%d.%m.%Y')}"
                            value = f"📌 {_dlabel} tarihi için herhangi bir kayıt bulunamadı."
                        else:
                            value = "📌 Herhangi bir kayıt bulunamadı."
                    else:
                        value = "-"
                        
                # Format numbers
                if isinstance(value, (int, float, Decimal)):
                    if isinstance(value, float):
                        value = f"{value:,.2f}"
                    else:
                        value = f"{value:,}"
                        
                # Eğer kolon ismi "__RAW__" ile başlıyorsa, ismi gizle ve sadece veriyi göster
                if str(key).startswith("__RAW__"):
                    if isinstance(value, str):
                        # WhatsApp "Devamını Oku" (Read More) hilesi
                        # Görünmez karakterlerle boşluk doldurup aşağıyı gizleme
                        read_more_block = "\u200e\u200f" * 3000
                        value = value.replace("[READ_MORE_TRICK]", read_more_block)
                        
                    row_parts.append(str(value))
                else:
                    row_parts.append(f"{key}: {value}")
            
            response += "\n".join(row_parts) + "\n\n"
            
        if not response.strip():
            response = "📌 Kayıt bulunamadı."
        
        if len(results) > max_rows:
            response += f"... (+{len(results) - max_rows} satir daha)\n"
        
        if not has_only_raw:
            response += "-" * 30
            response += f"\nToplam: {len(results)} kayit"
        
        return response


# Global processor instance
processor = CommandProcessor()


# Import evolution for test connection
from core.evolution import evolution