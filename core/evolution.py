"""
Evolution API Client for WhatsApp messaging
"""
import requests
import logging
from typing import Optional, Dict, Any
from config import settings

logger = logging.getLogger("EvolutionAPI")


class EvolutionClient:
    """Client for Evolution WhatsApp API"""
    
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
        Send a text message via WhatsApp
        
        Args:
            number: WhatsApp number (with country code, e.g., 905XXXXXXXXX)
                   Can be with or without @s.whatsapp.net suffix
            text: Message text to send
            delay: Delay in milliseconds between messages
            link_preview: Whether to show link previews
            
        Returns:
            API response as dictionary
        """
        # Ensure proper JID format
        if "@" not in number:
            number = f"{number}@s.whatsapp.net"
        
        url = f"{self.base_url}/message/sendText/{self.instance}"
        
        # Ensure text is never completely empty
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
            logger.info(f"Sending message to {number}")
            response = requests.post(
                url, 
                json=payload, 
                headers=self.headers,
                timeout=30
            )
            
            if response.status_code in [200, 201]:
                logger.info(f"Message sent successfully to {number}")
                return response.json()
            else:
                logger.error(f"Failed to send message: {response.status_code} - {response.text}")
                return {"error": response.text, "status_code": response.status_code}
                
        except requests.exceptions.Timeout:
            logger.error(f"Timeout sending message to {number}")
            return {"error": "Request timeout"}
        except Exception as e:
            logger.error(f"Error sending message: {e}")
            return {"error": str(e)}
    
    def send_image(
        self,
        number: str,
        image_url: str,
        caption: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Send an image message via WhatsApp
        
        Args:
            number: WhatsApp number
            image_url: URL of the image to send
            caption: Optional caption for the image
            
        Returns:
            API response as dictionary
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
            logger.info(f"Sending image to {number}")
            response = requests.post(
                url,
                json=payload,
                headers=self.headers,
                timeout=30
            )
            
            if response.status_code in [200, 201]:
                logger.info(f"Image sent successfully to {number}")
                return response.json()
            else:
                logger.error(f"Failed to send image: {response.status_code} - {response.text}")
                return {"error": response.text, "status_code": response.status_code}
                
        except Exception as e:
            logger.error(f"Error sending image: {e}")
            return {"error": str(e)}
    
    def get_instance_info(self) -> Dict[str, Any]:
        """Get information about the current instance"""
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
            logger.error(f"Error getting instance info: {e}")
            return {"error": str(e)}
    
    def check_connection(self) -> bool:
        """Check if the WhatsApp instance is connected"""
        info = self.get_instance_info()
        
        if "error" in info:
            return False
        
        # API responded with data - try to find our instance state
        instances = info if isinstance(info, list) else [info]
        
        for data in instances:
            inst_data = data.get("instance", data)
            instance_name = inst_data.get("name") or inst_data.get("instanceName", "")
            
            # If we find our exact instance, check its state
            if instance_name == self.instance:
                state = inst_data.get("connectionStatus", "") or data.get("connectionStatus", "")
                if state:
                    return state.lower() in ["open", "connected", "connecting"]
                # Found instance but no state → assume connected since API responded
                return True
        
        # Couldn't find exact instance name but API responded fine → assume connected
        return len(instances) > 0


# Global client instance
evolution = EvolutionClient()