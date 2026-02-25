"""
WhatsApp Botu için Komut İşlemcisi
Önceden tanımlanmış SQL sorgularını ve saklı yordamları yönetir
"""
import logging
from typing import Optional, List, Dict, Any
from datetime import datetime, date, timedelta
from decimal import Decimal
from core.database import db
from config import settings
from core.queries import QUERIES
from core.queries.examination import PERSONAL_RANDEVU_QUERY
from core.queries.auth import GET_USER_BY_INPUT, UPDATE_PASSWORD
from core.sessions import sessions, SessionState
from core.utils import md5_hash, generate_2fa_code
from core.evolution import evolution
from core import doctor_lookup

logger = logging.getLogger("CommandProcessor")


class CommandProcessor:
    """WhatsApp komutlarını işler ve SQL sorgularını yürütür"""
    
    def __init__(self):
        # Önceden tanımlanmış sorgu şablonları
        self.queries = QUERIES
        
        # Saklı yordam (Stored Procedure) eşleştirmeleri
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
        Gelen mesajı işler ve yanıt döner
        """
        text = text.strip()
        parts = text.split()
        
        if not parts:
            return None
        
        # 0. Aktif oturum (session) kontrolü
        session = sessions.get_session(sender)
        if session and not text.startswith(("!", "/")):
            return self._handle_session_reply(sender, session, text)
            
        # '!' ve '/' öneklerini destekle
        if not (text.startswith("!") or text.startswith("/")):
            return None
            
        # Komutu normalize et: '/' olanları içerde '!' gibi davran
        command = parts[0].lower()
        if command.startswith("/"):
            command = "!" + command[1:]
            
        args = parts[1:] if len(parts) > 1 else []
        if settings.ALLOWED_NUMBERS and sender not in settings.ALLOWED_NUMBERS:
            if not doctor_lookup.find_doctor(sender):
                logger.warning(f"Unauthorized access from {sender}")
                return "Yetkisiz erişim. Bu botu kullanma izniniz yok."
        
        # 2. Komut bazlı özel yetki kontrolü
        if not self._is_authorized(command, sender):
            logger.warning(f"Permission denied for {sender} on command {command}")
            return f"❌ '{command}' komutunu kullanma yetkiniz bulunmuyor."
        
        # Yardım komutu
        if command in ["!help", "!yardim", "!yardım", "!komutlar"]:
            return self._get_help_text(sender)
        
        # Test komutu
        if command == "!test":
            return self._test_connection()
        
        # Ham SQL komutu (sadece admin)
        if command == "!sql":
            return self._handle_raw_sql(text, sender, args)
        
        # Saklı yordamları işle
        if command in self.procedures:
            return self._handle_procedure(command, args, sender)
        
        # Önceden tanımlanmış sorguları kontrol et
        for query_name, config in self.queries.items():
            if command in config["keywords"]:
                # Özel durum: !randevu (Kişisel/Genel ayrımı)
                if command in ["!randevu", "!randevular", "!appointment"]:
                    # 1. Önce numara eşleşmesiyle doktor mu bak
                    doctor = doctor_lookup.find_doctor(sender)
                    if doctor:
                        return self._execute_doctor_appointments(doctor, args, sender)
                    
                    # 2. Eğer doktor değilse ancak ADMIN ise genel raporu dön
                    if sender in settings.ADMIN_NUMBERS:
                        return self._execute_predefined_query(query_name, config, args, sender)
                    
                    # 3. İkisi de değilse güvenlik hatası dön
                    return "❌ Güvenlik kontrolü başarısız. Telefon numaranız sistemde doktor veya yönetici olarak kayıtlı değil."

                return self._execute_predefined_query(query_name, config, args, sender)

        # Yeni Komut: !randevudr (İsimle doktor sorgulama)
        if command in ["!randevudr", "/randevudr"]:
            if not args:
                return "Kullanım: !randevudr <doktor_adı>\nÖrnek: !randevudr ahmet"
            
            # Tarih olabilecek anahtar kelimeler
            date_keywords = ["dun", "dün", "yarin", "yarın", "bugun", "bugün", "hafta", "ay", "buay", "buhafta", "tomorrow", "yesterday", "today"]
            
            # İsmi ve tarih parametresini ayıkla
            name_parts = []
            date_param = None
            
            for arg in args:
                # Eğer argüman bir tarih formatında (YYYY-MM-DD) veya anahtar kelimeyse
                if arg.lower() in date_keywords or "-" in arg or ":" in arg or "/" in arg:
                    date_param = arg
                    break
                else:
                    name_parts.append(arg)
            
            if not name_parts:
                return "Kullanım: !randevudr <doktor_adı> [tarih]\nÖrnek: !randevudr ahmet dün"
                
            full_search_name = " ".join(name_parts)
            doctors = doctor_lookup.find_doctors_by_name(full_search_name)
            
            if not doctors:
                return f"🔍 '{full_search_name}' isminde bir doktor bulunamadı."
            
            if len(doctors) > 1:
                # Tam eşleşme var mı bak (küçük-büyük harf duyarsız)
                exact_matches = [d for d in doctors if d["name"].lower() == full_search_name.lower()]
                if len(exact_matches) == 1:
                    doctors = exact_matches
                else:
                    doc_list = "\n".join([f"• {d['name']}" for d in doctors])
                    return f"🔍 Birden fazla '{full_search_name}' bulundu:\n\n{doc_list}\n\nLütfen daha spesifik bir isim yazın."
            
            # Tek bir doktor bulundu
            target_doctor = doctors[0]
            remaining_args = [date_param] if date_param else []
            return self._execute_doctor_appointments(target_doctor, remaining_args, sender)
        
        # Şifre Sıfırlama Akışı
        if command in ["!pass", "!sifre", "!şifre"]:
            return self._handle_pass_flow(sender)
        
        # Eşleşen komut yok
        return None
    
    def _handle_pass_flow(self, sender: str) -> str:
        """Şifre sıfırlama akışını başlatır"""
        sessions.create_session(sender, SessionState.WAITING_TC)
        return "🏥 *Medware Sistemine Hoş Geldiniz*\n\nLütfen T.C. Kimlik Numaranızı veya Kullanıcı Kodunuzu giriniz:"

    def _handle_session_reply(self, sender: str, session: dict, text: str) -> str:
        """Aktif oturumdaki kullanıcı yanıtlarını işler"""
        state = session["state"]
        data = session["data"]
        text = text.strip()

        if state == "EXPIRED":
            return "❌ 45 saniye içinde işlem yapmadığınız için işleminiz zaman aşımına uğradı ve iptal edildi. Baştan başlamak için lütfen tekrar komut giriniz."

        if state == SessionState.WAITING_TC:
            if len(text) < 3:
                return "❌ Çok kısa bir giriş yaptınız. Lütfen geçerli bir T.C. Kimlik Numarası veya Kullanıcı Kodu giriniz:"
            
            try:
                query = GET_USER_BY_INPUT.replace('{INPUT}', text)
                results = db.execute_query(query)
                if not results:
                    attempts = sessions.increment_attempts(sender)
                    if attempts >= 3:
                        sessions.clear_session(sender)
                        return "❌ 3 kez hatalı giriş yaptınız. Güvenlik nedeniyle işleminiz iptal edildi. `!pass` yazarak baştan başlayabilirsiniz."
                    return f"❌ Kayıt bulunamadı. Lütfen bilgilerinizi kontrol edip tekrar giriniz (Kalan hak: {3-attempts}):"
                
                sessions.update_session(sender, SessionState.WAITING_ACCOUNT, {"users": results})
                msg = f"👤 *{results[0]['FullName']}*\n\nHangi hesabı sıfırlamak istiyorsunuz?\n"
                for idx, user in enumerate(results):
                    code_val = user.get('Code', 'Bilinmiyor')
                    desc_val = user.get('Description', '')
                    # Bozuk Medware karakterlerini düzelt ve Title Case yap
                    desc_val = desc_val.replace('Ý', 'İ').replace('Þ', 'Ş').replace('Ð', 'Ğ').replace('ý', 'i').replace('þ', 'ş').replace('ð', 'ğ').title()
                    
                    display_text = f"{code_val} ({desc_val})" if desc_val else code_val
                    msg += f"{idx + 1}. Kullanıcı Adı: *{display_text}*\n"
                msg += "0. Seçimi İptal Et\n"
                msg += "\nLütfen bir hesap numarası tuşlayınız (örn: 1 veya 0):"
                return msg
            except Exception as e:
                logger.error(f"TC query error: {e}", exc_info=True)
                return f"❌ Bir hata oluştu. Hata Detayı:\n`{str(e)}`"

        elif state == SessionState.WAITING_ACCOUNT:
            if text == "0":
                sessions.clear_session(sender)
                return "İşlem iptal edildi."
                
            users = data.get("users", [])
            if text.isdigit() and 1 <= int(text) <= len(users):
                selected_user = users[int(text) - 1]
                
                # Telefon Numarası Doğrulaması (Admin hariç)
                if sender not in settings.ADMIN_NUMBERS:
                    db_phone = str(selected_user.get("Phone", ""))
                    norm_db_phone = doctor_lookup._normalize_phone(db_phone)
                    norm_sender = doctor_lookup._normalize_phone(sender)
                    
                    if not norm_db_phone or norm_db_phone != norm_sender:
                        sessions.clear_session(sender)
                        return "❌ *Güvenlik Onayı Başarısız*\nSeçilen hesabın İletişim numarası ile işlemin yapıldığı WhatsApp numarası eşleşmiyor. Lütfen Bilgi işlem birimi ile iletişime geçip sistemdeki telefon bilginizi güncelletiniz."
                    
                    code = generate_2fa_code()
                    sessions.update_session(sender, SessionState.WAITING_CODE, {"code": code, "user": selected_user})
                    
                    # Kodu WhatsApp ile gönder
                    evolution.send_text(sender + "@s.whatsapp.net", f"🔐 Medware şifre sıfırlama kodunuz: *{code}*")
                    return f"✅ Hesap seçildi: *{selected_user.get('Code', '')}*\n\n🔐 6 haneli doğrulama kodu telefonunuza WhatsApp ile gönderildi. Lütfen kodu buraya yazınız:"
                else:
                    # Admin yetkisi: 2FA Kod atla, doğrudan şifre sorma ekranına geç
                    sessions.update_session(sender, SessionState.WAITING_NEW_PASS, {"user": selected_user})
                    return f"✅ Hesap seçildi: *{selected_user.get('Code', '')}*\n\n🛠️ *Admin Yetkisiyle 2FA Doğrulaması Atlandı.*\n\nLütfen *yeni şifrenizi* giriniz:\n• En az 6 karakter\n• En az 1 büyük harf\n• En az 1 rakam"
            else:
                return "❌ Geçersiz seçim. Lütfen listedeki hesap numaralarından birini tuşlayınız."

        elif state == SessionState.WAITING_CODE:
            expected_code = data.get("code")
            if text == expected_code:
                sessions.update_session(sender, SessionState.WAITING_NEW_PASS)
                return "✅ Kod doğrulandı!\n\nLütfen *yeni şifrenizi* giriniz:\n• En az 6 karakter\n• En az 1 büyük harf\n• En az 1 rakam"
            else:
                attempts = sessions.increment_attempts(sender)
                if attempts >= 3:
                    sessions.clear_session(sender)
                    return "❌ 3 kez hatalı kod girdiniz. Güvenlik nedeniyle işlem iptal edildi."
                return f"❌ Hatalı kod. Lütfen tekrar deneyiniz (Kalan hak: {3-attempts}):"

        elif state == SessionState.WAITING_NEW_PASS:
            # Şifre validasyonu
            if len(text) < 6 or not any(c.isupper() for c in text) or not any(c.isdigit() for c in text):
                return "❌ Şifre kriterlere uygun değil. Lütfen tekrar giriniz:\n• En az 6 karakter\n• En az 1 büyük harf\n• En az 1 rakam"
            
            try:
                hashed_pass = md5_hash(text)
                user_key = data["user"]["UserKey"]
                query = UPDATE_PASSWORD.replace('{NEW_PASSWORD}', hashed_pass).replace('{USER_KEY}', str(user_key))
                db.execute_non_query(query)
                sessions.clear_session(sender)
                return "✅ *Şifreniz başarıyla güncellendi!* Medware sistemine yeni şifrenizle giriş yapabilirsiniz."
            except Exception as e:
                logger.error(f"Password update error: {e}")
                return "❌ Şifre güncellenirken bir hata oluştu. Lütfen daha sonra tekrar deneyiniz."

        return "Anlaşılamadı. İşleme devam etmek için lütfen istenen bilgiyi giriniz."
    
    def _get_help_text(self, sender: str = "") -> str:
        """Kullanılabilir komutlarla yardım metni oluşturur"""
        help_text = "🤖 *HBYS WhatsApp Asistanı*\n"
        help_text += "━━━━━━━━━━━━━━━━━━━\n\n"
        
        help_text += "Aşağıdaki komutları kullanarak hastane verilerine anında ulaşabilirsiniz:\n\n"
        
        help_text += "🏥 *MUAYENE VE HASTA SÜREÇLERİ*\n"
        help_text += "👉 `!muayene` (Poliklinik hasta sayılarını branş bazlı getirir)\n"
        help_text += "👉 `!hasta` (Bugünkü toplam hasta ve birim sayıları)\n"
        help_text += "👉 `!tahsilat` (Günlük genel tahsilat özeti)\n"
        help_text += "👉 `!randevu` (Kendi randevularınız veya genel özet)\n"
        help_text += "👉 `!randevudr [isim]` (İsimle doktor randevusu sorgulama)\n"
        help_text += "💡 _Örnek: `!muayene dün`, `!randevu yarın`, `!hasta 2024-05-15`_\n\n"
        
        help_text += "💰 *CİRO VE FİNANS*\n"
        help_text += "👉 `!ciro` (Net kasa cirosunu getirir)\n"
        help_text += "👉 `!kurum` (Kurum bazlı hakediş/tahsilat özeti)\n"
        help_text += "💡 _Örnek: `!ciro dün`, `!kurum 2024-05-01:2024-05-15`_\n\n"
        
        help_text += "📦 *STOK SORGULAMA*\n"
        help_text += "👉 `!stok [kelime]` (İlaç/malzeme stok durumunu getirir)\n"
        help_text += "👉 `!pass` (Sistem şifrenizi WhatsApp üzerinden sıfırlar)\n"
        help_text += "💡 _Örnek: `!stok parol`, `!ilac sargı`, `!pass`_\n\n"
        
        # Admin komutları
        if sender in settings.ADMIN_NUMBERS:
            help_text += "⚙️ *ADMİN KOMUTLARI*\n"
            help_text += "👉 `!sql [sorgu]` (Ham SQL sorgusu çalıştırır)\n"
            help_text += "👉 `!test` (Sistem bağlantılarını kontrol eder)\n"
            help_text += "👉 `!proc_bakiye [id]` (Hasta bakiye sorgulama)\n\n"
        
        help_text += "━━━━━━━━━━━━━━━━━━━\n"
        help_text += "🛠️ *DİĞER BİLGİLER*\n"
        help_text += "👉 `!yardim` (Bu menüyü gösterir)\n"
        help_text += "👉 `!komut yardim` (Komut kullanımı hakkında detaylı bilgi)\n"
        help_text += "👉 `/` veya `!` ile komut başlatabilirsiniz.\n"
        
        return help_text

    def _is_authorized(self, command: str, sender: str) -> bool:
        """Kullanıcının belirtilen komutu çalıştırma yetkisi olup olmadığını kontrol eder"""
        # Adminler her şeyi yapabilir
        if sender in settings.ADMIN_NUMBERS:
            return True
            
        # Yardım, test ve randevu (doktor kontrolü içerde yapılıyor) komutları temel komutlardır
        if command in ["!yardim", "!help", "!yardım", "!komutlar", "!test"]:
            return True
        
        if command in ["!randevu", "!randevular", "!appointment"]:
            # Randevu için ya admin olmalı ya da sistemde kayıtlı doktor
            return doctor_lookup.find_doctor(sender) is not None
            
        # Özel tanımlanmış yetkileri kontrol et
        allowed_cmds = settings.COMMAND_PERMISSIONS.get(sender, [])
        if command in allowed_cmds:
            return True
            
        # Bazı komutların aliaslarını (keywords) kontrol et
        for query_name, config in self.queries.items():
            if command in config["keywords"]:
                # Bu query'nin ana keyword'ü listede var mı?
                main_keyword = config["keywords"][0]
                if main_keyword in allowed_cmds:
                    return True
        
        return False
    
    def _test_connection(self) -> str:
        """Veritabanı ve API bağlantılarını test eder"""
        db_ok, db_msg = db.test_connection()
        api_ok = evolution.check_connection()
        
        response = "Bağlantı Durumu:\n\n"
        response += f"Veritabanı: {'Tamam' if db_ok else 'HATA'}\n"
        if not db_ok:
            response += f"Hata: {db_msg[:100]}\n"
        response += f"WhatsApp API: {'Tamam' if api_ok else 'HATA'}\n"
        
        return response
    
    def _handle_raw_sql(self, text: str, sender: str, args: list) -> str:
        """Ham SQL komutunu işler (sadece admin)"""
        # Admin kontrolü
        if sender not in settings.ADMIN_NUMBERS:
            return "Bu komut sadece adminler tarafından kullanılabilir."
        
        if not args:
            return "Kullanım: !sql <sorgu>\nÖrnek: !sql SELECT TOP 5 * FROM T_PatientMast"
        
        query = " ".join(args)
        
        # Güvenlik kontrolü - tehlikeli işlemleri engelle
        dangerous_keywords = ["DROP", "TRUNCATE", "DELETE FROM", "ALTER"]
        for keyword in dangerous_keywords:
            if keyword in query.upper():
                return f"Güvenlik uyarısı: '{keyword}' komutu yasak."
        
        try:
            results = db.execute_query(query)
            return self._format_results(results, "SQL Sonucu")
        except Exception as e:
            return f"SQL Hatası: {str(e)}"
    
    def _handle_procedure(self, command: str, args: list, sender: str) -> str:
        """Saklı yordam (Stored Procedure) çalıştırmayı işler"""
        proc_config = self.procedures[command]
        proc_name = proc_config["proc_name"]
        required_params = proc_config["params_count"]
        
        if len(args) < required_params:
            return f"Kullanım: {command} <parametre>\n{proc_config['description']}"
        
        try:
            params = tuple(args[:required_params])
            results = db.execute_procedure(proc_name, params)
            return self._format_results(results, f"{proc_name} Sonucu")
        except Exception as e:
            return f"Procedure Hatası: {str(e)}"
    
    def _get_now(self) -> datetime:
        """Sistem saatini TIMEZONE_OFFSET ile yerel saate çevirir"""
        now_utc = datetime.utcnow()
        local_now = now_utc + timedelta(hours=settings.TIMEZONE_OFFSET)
        logger.info(f"Timezone Check: UTC={now_utc}, Offset={settings.TIMEZONE_OFFSET}, Local={local_now}")
        return local_now

    def _execute_doctor_appointments(
        self,
        doctor: dict,
        args: list,
        sender: str
    ) -> str:
        """Doktor için kişisel randevu sorgusunu çalıştırır"""
        now = self._get_now()
        start_date = now
        end_date = now

        if args:
            param = args[0].lower()
            if param in ["dun", "dün", "yesterday"]:
                start_date = end_date = now - timedelta(days=1)
            elif param in ["yarin", "yarın", "tomorrow"]:
                start_date = end_date = now + timedelta(days=1)
            elif param in ["hafta", "buhafta", "week"]:
                start_date = now - timedelta(days=now.weekday())
            elif param in ["ay", "buay", "month"]:
                start_date = now.replace(day=1)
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
        
        logger.info(f"Executing Doctor Appointments: Doctor={doctor.get('name')}, Start={start_date}, End={end_date}")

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
        """Önceden tanımlanmış bir sorguyu çalıştırır"""
        query = config["query"]
        
        # Alt komut yardımı: örn. !ciro yardim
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
            
        # Arama terimi gerekiyorsa kontrol et
        if "{SEARCH_TERM}" in query:
            if not args:
                return f"📌 Lütfen aramak istediğiniz kelimeyi komutun yanına yazın.\nÖrnek: {config['keywords'][0]} parol"
            
            # Basit SQL injection önlemi
            search_term = " ".join(args).replace("'", "''")
            query = query.replace("{SEARCH_TERM}", search_term)
            
        now = self._get_now()
        start_date = now
        end_date = now
        
        # Tarih parametrelerini işle
        if args and "{SEARCH_TERM}" not in config["query"]:
            param = args[0].lower()
            if param in ["dun", "dün", "yesterday"]:
                start_date = now - timedelta(days=1)
                end_date = start_date
            elif param in ["yarin", "yarın", "tomorrow"]:
                if any(k in config["keywords"] for k in ["!randevu", "!randevular"]):
                    start_date = now + timedelta(days=1)
                    end_date = start_date
            elif param in ["hafta", "buhafta", "week"]:
                start_date = now - timedelta(days=now.weekday())
                end_date = now
            elif param in ["ay", "buay", "month"]:
                start_date = now.replace(day=1)
                end_date = now
            else:
                try:
                    if ":" in param or "/" in param:
                        separator = ":" if ":" in param else "/"
                        start_str, end_str = param.split(separator)
                        start_date = datetime.strptime(start_str, "%Y-%m-%d")
                        end_date = datetime.strptime(end_str, "%Y-%m-%d")
                        
                        if (end_date - start_date).days > 31:
                            return "⚠️ *Performans Uyarısı:*\nMaksimum 1 aylık sorgulama yapabilirsiniz. Lütfen tarih aralığını kısaltın."
                        if start_date > end_date:
                            return "⚠️ Hata: Başlangıç tarihi bitiş tarihinden büyük olamaz."
                    else:
                        param_date = datetime.strptime(param, "%Y-%m-%d")
                        start_date = end_date = param_date
                except ValueError:
                    pass

        is_randevu = any(k in config["keywords"] for k in ["!randevu", "!randevular", "!appointment"])
        today = self._get_now()
        
        if not is_randevu:
            if start_date > today:
                start_date = today
            if end_date > today:
                end_date = today

        query = query.replace("{START_DATE}", start_date.strftime("%Y-%m-%d 00:00:00"))
        query = query.replace("{END_DATE}", end_date.strftime("%Y-%m-%d 23:59:59"))
        
        try:
            results = db.execute_query(query)
            
            if not results:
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
        """Sorgu sonuçlarını WhatsApp mesajı için biçimlendirir"""
        if not results:
            return f"Sonuç bulunamadı."
        
        response = ""
        date_subtitle = ""
        if start_date and end_date:
            if start_date.date() == end_date.date():
                date_subtitle = f" ({start_date.strftime('%d.%m.%Y')})"
            else:
                date_subtitle = f" ({start_date.strftime('%d.%m.%Y')} - {end_date.strftime('%d.%m.%Y')})"

        has_only_raw = len(results) > 0 and all(k.startswith("__RAW__") for k in results[0].keys())
        
        if not has_only_raw:
            response += f" *{title}{date_subtitle}*\n"
            response += "━━━━━━━━━━━━━━━━━━━\n"
        else:
            if "muayene" in title.lower():
                response += f"🏥 *MUAYENE SAYILARI RAPORU{date_subtitle}*\n"
                response += "━━━━━━━━━━━━━━━━━━━\n\n"
        
        max_rows = 100
        for i, row in enumerate(results[:max_rows]):
            row_parts = []
            for key, value in row.items():
                if value is None:
                    if str(key).startswith("__RAW__"):
                        if start_date and end_date:
                            _dlabel = start_date.strftime('%d.%m.%Y') if start_date.date() == end_date.date() else f"{start_date.strftime('%d.%m.%Y')} - {end_date.strftime('%d.%m.%Y')}"
                            value = f"📌 {_dlabel} tarihi için kayıt bulunamadı."
                        else:
                            value = "📌 Kayıt bulunamadı."
                    else:
                        value = "-"
                        
                if isinstance(value, (int, float, Decimal)):
                    if isinstance(value, float) or isinstance(value, Decimal):
                        value = f"{float(value):,.2f}"
                    else:
                        value = f"{value:,}"
                        
                if str(key).startswith("__RAW__"):
                    if isinstance(value, str):
                        read_more_block = "\u200e\u200f" * 3000
                        value = value.replace("[READ_MORE_TRICK]", read_more_block)
                    row_parts.append(str(value))
                else:
                    k_label = str(key).replace("_", " ").title()
                    row_parts.append(f"• *{k_label}:* {value}")
            
            response += "\n".join(row_parts) + "\n\n"
            
        if not response.strip():
            response = "📌 Kayıt bulunamadı."
        
        if len(results) > max_rows:
            response += f"... (+{len(results) - max_rows} satır daha)\n"
        
        if not has_only_raw:
            response += "━━━━━━━━━━━━━━━━━━━"
        
        return response


processor = CommandProcessor()
from core.evolution import evolution