"""
WhatsApp mesajlaşma için Evolution API İstemcisi
"""
import requests
import logging
from typing import Optional, Dict, Any
from config import settings

logger = logging.getLogger("EvolutionAPI")


class EvolutionClient:
    """Evolution WhatsApp API için istemci sınıfı"""
    
    def __init__(self):
        self.base_url = settings.EVOLUTION_API_URL.rstrip('/')
        self.api_key = settings.EVOLUTION_API_KEY
        self.instance = settings.EVOLUTION_INSTANCE_NAME
        self.headers = {
            "apikey": self.api_key,
            "Content-Type": "application/json"
        }
    
    def send_text(
        self, 
        number: str, 
        text: str,
        delay: int = 1200,
        link_preview: bool = False
    ) -> Dict[str, Any]:
        """
        WhatsApp üzerinden metin mesajı gönderir
        
        Argümanlar:
            number: WhatsApp numarası (ülke koduyla, örn: 905XXXXXXXXX)
            text: Gönderilecek mesaj metni
            delay: Mesajlar arasındaki milisaniye cinsinden gecikme
            link_preview: Bağlantı önizlemesi gösterilip gösterilmeyeceği
            
        Dönüş:
            Sözlük olarak API yanıtı
        """
        # Uygun JID formatını sağla
        if "@" not in number:
            number = f"{number}@s.whatsapp.net"
        
        url = f"{self.base_url}/message/sendText/{self.instance}"
        
        # Metnin tamamen boş olmadığından emin ol
        if not text or not text.strip():
            text = "📌 Bilgi: Herhangi bir metin dönmedi."
            
        payload = {
            "number": number,
            "options": {
                "delay": delay,
                "presence": "composing",
                "linkPreview": link_preview
            },
            "text": str(text)
        }
        
        try:
            logger.info(f"Mesaj gönderiliyor: {number}")
            response = requests.post(
                url, 
                json=payload, 
                headers=self.headers,
                timeout=30
            )
            
            if response.status_code in [200, 201]:
                logger.info(f"Mesaj başarıyla gönderildi: {number}")
                return response.json()
            else:
                logger.error(f"Mesaj gönderimi başarısız: {response.status_code} - {response.text}")
                return {"error": response.text, "status_code": response.status_code}
                
        except requests.exceptions.Timeout:
            logger.error(f"Zaman aşımı ({number})")
            return {"error": "İstek zaman aşımına uğradı"}
        except Exception as e:
            logger.error(f"Mesaj gönderim hatası: {e}")
            return {"error": str(e)}
    
    def send_image(
        self,
        number: str,
        image_url: str,
        caption: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        WhatsApp üzerinden resimli mesaj gönderir
        
        Argümanlar:
            number: WhatsApp numarası
            image_url: Gönderilecek resmin URL'si
            caption: Resim için isteğe bağlı alt yazı
            
        Dönüş:
            Sözlük olarak API yanıtı
        """
        if "@" not in number:
            number = f"{number}@s.whatsapp.net"
        
        url = f"{self.base_url}/message/sendMedia/{self.instance}"
        
        payload = {
            "number": number,
            "options": {
                "delay": 1200
            },
            "mediaMessage": {
                "type": "image",
                "media": image_url,
                "caption": caption or ""
            }
        }
        
        try:
            logger.info(f"Resim gönderiliyor: {number}")
            response = requests.post(
                url,
                json=payload,
                headers=self.headers,
                timeout=30
            )
            
            if response.status_code in [200, 201]:
                logger.info(f"Resim başarıyla gönderildi: {number}")
                return response.json()
            else:
                logger.error(f"Resim gönderimi başarısız: {response.status_code} - {response.text}")
                return {"error": response.text, "status_code": response.status_code}
                
        except Exception as e:
            logger.error(f"Resim gönderim hatası: {e}")
            return {"error": str(e)}
    
    def get_instance_info(self) -> Dict[str, Any]:
        """Mevcut oturum (instance) hakkında bilgi alır"""
        url = f"{self.base_url}/instance/fetchInstances"
        
        try:
            response = requests.get(
                url,
                headers=self.headers,
                timeout=10
            )
            
            if response.status_code == 200:
                return response.json()
            return {"error": response.text}
            
        except Exception as e:
            logger.error(f"Oturum bilgisi alınamadı: {e}")
            return {"error": str(e)}
    
    def check_connection(self) -> bool:
        """WhatsApp oturumunun bağlı olup olmadığını kontrol eder"""
        info = self.get_instance_info()
        
        if "error" in info:
            return False
        
        # API veri döndü - oturum durumunu bulmaya çalış
        instances = info if isinstance(info, list) else [info]
        
        for data in instances:
            inst_data = data.get("instance", data)
            instance_name = inst_data.get("name") or inst_data.get("instanceName", "")
            
            # Eşleşen oturumu bulursak durumunu kontrol et
            if instance_name == self.instance:
                state = inst_data.get("connectionStatus", "") or data.get("connectionStatus", "")
                if state:
                    return state.lower() in ["open", "connected", "connecting"]
                # Oturum bulundu ancak durum bilgisi yoksa API cevap verdiği için bağlı varsay
                return True
        
        # Kesin oturum adı bulunamadı ama API sorunsuz cevap verdi → bağlı varsay
        return len(instances) > 0


# Global istemci nesnesi
evolution = EvolutionClient()