"""
WhatsApp MSSQL Botu - Ana Uygulama
Evolution API entegrasyonu için FastAPI webhook sunucusu
"""
from fastapi import FastAPI, Request, HTTPException, Query
from fastapi.responses import JSONResponse, HTMLResponse
from fastapi.templating import Jinja2Templates
import uvicorn
import logging
import logging.handlers
from datetime import datetime
from typing import Optional
import os

from config import settings
from core.database import db
from core.evolution import evolution
from core.commands import processor
from core.admin_config import get_config, save_config
from core.auth import create_token, verify_token, verify_credentials
from core import doctor_lookup

# Loglama Ayarları
os.makedirs("logs", exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.handlers.TimedRotatingFileHandler("logs/bot.log", when="midnight", interval=1, backupCount=30, encoding="utf-8")
    ]
)
logger = logging.getLogger("WhatsAppBot")

# Ortam bilgisi
env = os.getenv("APP_ENV", "prod")

# FastAPI uygulamasını oluştur
app = FastAPI(
    title="WhatsApp MSSQL Botu",
    description="Evolution API üzerinden MSSQL veritabanı sorguları için WhatsApp botu",
    version=os.getenv("APP_VERSION", "1.0.1"),
    docs_url="/docs" if env == "dev" else None,
    redoc_url="/redoc" if env == "dev" else None,
    openapi_url="/openapi.json" if env == "dev" else None
)

# Şablonlar (Templates)
templates_dir = os.path.join(os.path.dirname(__file__), "templates")
templates = Jinja2Templates(directory=templates_dir)


@app.on_event("startup")
async def startup_event():
    """Başlangıçta bağlantıları ilklendir"""
    logger.info("WhatsApp MSSQL Botu başlatılıyor...")
    
    # Veritabanına bağlan
    if db.connect():
        logger.info("Veritabanı bağlantısı kuruldu")
        # Doktor telefon numarası → resource_key eşleşmelerini yükle
        doctor_lookup.load_doctors(db)
    else:
        logger.warning("Veritabanı bağlantısı başarısız - bazı özellikler çalışmayabilir")
    
    # Evolution API kontrolü
    if evolution.check_connection():
        logger.info("Evolution API bağlantısı TAMAM")
    else:
        logger.warning("Evolution API bağlantı kontrolü başarısız")


@app.on_event("shutdown")
async def shutdown_event():
    """Kapanışta temizlik yap"""
    logger.info("Kapatılıyor...")
    db.disconnect()


@app.get("/")
async def root():
    """Kök uç nokta - sağlık kontrolü"""
    return {
        "status": "running",
        "app": "WhatsApp MSSQL Botu",
        "version": "1.0.0",
        "timestamp": datetime.now().isoformat()
    }


@app.get("/health")
async def health_check():
    """Detaylı sağlık kontrolü uç noktası"""
    db_ok, db_msg = db.test_connection()
    api_ok = evolution.check_connection()
    
    return {
        "database": {
            "status": "ok" if db_ok else "error",
            "message": db_msg if not db_ok else "Bağlı"
        },
        "evolution_api": {
            "status": "ok" if api_ok else "error"
        },
        "timestamp": datetime.now().isoformat()
    }


@app.get("/webhook/verify")
async def webhook_verify(
    hub_mode: str = Query(None, alias="hub.mode"),
    hub_challenge: str = Query(None, alias="hub.challenge"),
    hub_verify_token: str = Query(None, alias="hub.verify_token")
):
    """
    Evolution API kurulumu için Webhook doğrulama uç noktası
    """
    if hub_mode == "subscribe" and hub_verify_token == settings.WEBHOOK_VERIFY_TOKEN:
        logger.info("Webhook başarıyla doğrulandı")
        return int(hub_challenge)
    
    logger.warning(f"Webhook doğrulaması başarısız: mod={hub_mode}, token={hub_verify_token}")
    raise HTTPException(status_code=403, detail="Doğrulama başarısız")


@app.post("/webhook")
async def webhook(request: Request):
    """
    WhatsApp mesajlarını almak için ana webhook uç noktası
    Evolution API'den gelen mesajları işler
    """
    try:
        payload = await request.json()
        logger.info(f"Webhook verisi alındı")
        
        # Hata ayıklama için ham veriyi logla
        logger.warning(f"Ham Veri: {payload}")
        
        # Mesaj tipini ayıkla (eski 'type' ve yeni 'event' alanlarını destekler)
        msg_type = payload.get("event") or payload.get("type")
        
        # Farklı mesaj tiplerini işle
        if msg_type == "messages.upsert":
            return await _handle_message(payload)
        elif msg_type == "connection.update":
            return await _handle_connection_update(payload)
        else:
            logger.debug(f"İşlenmeyen mesaj tipi: {msg_type}")
            return {"status": "ignored", "type": msg_type}
            
    except Exception as e:
        logger.error(f"Webhook hatası: {e}", exc_info=True)
        return JSONResponse(
            status_code=500,
            content={"status": "error", "message": str(e)}
        )


async def _handle_message(payload: dict) -> dict:
    """Gelen WhatsApp mesajını işle"""
    data = payload.get("data", {})
    
    # Mesaj anahtar bilgilerini ayıkla
    key = data.get("key", {})
    remote_jid = key.get("remoteJid", "")
    from_me = key.get("fromMe", False)
    
    # Mesaj içeriğini ayıkla
    message = data.get("message", {})
    
    # Farklı mesaj tiplerinden metni al
    text = (
        message.get("conversation") or
        message.get("extendedTextMessage", {}).get("text") or
        message.get("imageMessage", {}).get("caption") or
        ""
    )
    
    if not text:
        return {"status": "no_text"}
    
    # Gönderen numarasını ayıkla
    sender_number = remote_jid.split("@")[0]
    
    # Grup mesajı kontrolü
    is_group = "@g.us" in remote_jid
    if is_group:
        logger.debug(f"Grup mesajı yoksayılıyor: {remote_jid}")
        return {"status": "ignored_group"}
    
    logger.info(f"Mesaj ({sender_number}): {text[:50]}...")
    
    # Komutu işle
    response_text = processor.process(text, sender_number)
    
    # Varsa yanıtı gönder
    if response_text:
        # Gruplar için kullanıcıyı etiketle
        if is_group:
            response_text = f"@{sender_number}\n{response_text}"
        
        result = evolution.send_text(remote_jid, response_text)
        
        if "error" in result:
            logger.error(f"Yanıt gönderilemedi: {result['error']}")
            return {"status": "send_error", "error": result["error"]}
        
        return {"status": "processed", "response_sent": True}
    
    return {"status": "processed", "response_sent": False}


async def _handle_connection_update(payload: dict) -> dict:
    """Evolution API bağlantı durumu güncellemelerini işle"""
    data = payload.get("data", {})
    state = data.get("state", "unknown")
    instance = data.get("instance", "")
    
    logger.info(f"Bağlantı güncellemesi: {instance} - {state}")
    
    return {"status": "connection_update", "state": state}


# ── Yönetim Paneli (Admin Panel) ─────────────────────────────────────────

@app.get("/admin", response_class=HTMLResponse)
async def admin_panel(request: Request):
    """Yönetim paneli HTML'ini sunar"""
    base_version = app.version
    env = os.getenv("APP_ENV", "prod")
    if env == "dev":
        version = f"DEV {base_version}"
    else:
        version = f"PROD {base_version}"
    return templates.TemplateResponse("admin.html", {"request": request, "version": version})

@app.post("/admin/login")
async def admin_login(request: Request):
    """Admin kimlik doğrulaması yapar ve JWT token döner"""
    body = await request.json()
    username = body.get("username", "")
    password = body.get("password", "")
    cfg = get_config()
    if verify_credentials(username, password, cfg):
        return {"token": create_token(username)}
    raise HTTPException(status_code=401, detail="Geçersiz kullanıcı adı veya şifre")


@app.get("/admin/config")
async def admin_get_config(request: Request):
    """Mevcut konfigürasyonu döner (JWT gereklidir)"""
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer ") or not verify_token(auth[7:]):
        raise HTTPException(status_code=401, detail="Yetkisiz erişim")
    cfg = get_config()
    # Şifre alanlarını gizle
    safe = dict(cfg)
    safe["admin_password"] = "\u2022" * 8 if safe.get("admin_password") else ""
    return safe


@app.get("/admin/api/logs")
async def admin_get_logs_list(request: Request):
    """Mevcut log dosyalarının listesini döner (JWT gereklidir)"""
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer ") or not verify_token(auth[7:]):
        raise HTTPException(status_code=401, detail="Yetkisiz erişim")
    
    log_dir = "logs"
    if not os.path.exists(log_dir):
        return {"logs": []}
    
    log_files = []
    for f in os.listdir(log_dir):
        if f.startswith("bot.log"):
            filepath = os.path.join(log_dir, f)
            size = os.path.getsize(filepath)
            mtime = os.path.getmtime(filepath)
            log_files.append({
                "filename": f,
                "size_bytes": size,
                "size_mb": round(size / (1024 * 1024), 2),
                "modified_at": datetime.fromtimestamp(mtime).isoformat()
            })
    
    # İsme göre tersten sırala (en yeniler üstte)
    log_files.sort(key=lambda x: x["filename"], reverse=True)
    return {"logs": log_files}


@app.get("/admin/api/logs/{filename}")
async def admin_get_log_content(request: Request, filename: str):
    """Belirtilen log dosyasının içeriğini döner (JWT gereklidir)"""
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer ") or not verify_token(auth[7:]):
        raise HTTPException(status_code=401, detail="Yetkisiz erişim")
    
    # Path traversal güvenliği
    if ".." in filename or "/" in filename or "\\" in filename or not filename.startswith("bot.log"):
        raise HTTPException(status_code=400, detail="Geçersiz dosya adı")
        
    filepath = os.path.join("logs", filename)
    if not os.path.exists(filepath):
        raise HTTPException(status_code=404, detail="Log dosyası bulunamadı")
        
    try:
        with open(filepath, "r", encoding="utf-8") as f:
            # Sadece son 5000 satırı (veya ~500KB) okuyarak tarayıcıyı dondurmayı önle
            lines = f.readlines()
            content = "".join(lines[-5000:]) if len(lines) > 5000 else "".join(lines)
            
            # İçerik çok uzunsa baştan kırpıldığını belirt
            if len(lines) > 5000:
                content = f"--- DOSYA ÇOK UZUN, YALNIZCA SON 5000 SATIR GÖSTERİLİYOR ---\n\n{content}"
                
            return HTMLResponse(content, media_type="text/plain")
    except Exception as e:
        logger.error(f"Log okuma hatası: {e}")
        raise HTTPException(status_code=500, detail="Log dosyası okunamadı")


@app.post("/admin/config")
async def admin_save_config(request: Request):
    """Konfigürasyonu kalıcı JSON dosyasına kaydeder (JWT gereklidir)"""
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer ") or not verify_token(auth[7:]):
        raise HTTPException(status_code=401, detail="Yetkisiz erişim")
    body = await request.json()
    if save_config(body):
        return {"status": "ok", "message": "Ayarlar kaydedildi"}
    raise HTTPException(status_code=500, detail="Kayıt başarısız")


@app.post("/admin/restart")
async def admin_restart(request: Request):
    """Bot sürecini yeniden başlatır (JWT gereklidir)"""
    import asyncio, sys, os
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer ") or not verify_token(auth[7:]):
        raise HTTPException(status_code=401, detail="Yetkisiz erişim")
    
    async def do_restart():
        await asyncio.sleep(1)
        os.execv(sys.executable, [sys.executable] + sys.argv)
    
    asyncio.create_task(do_restart())
    return {"status": "ok", "message": "Bot yeniden başlatılıyor..."}


# ── Eski Yönetim Uç Noktaları (Legacy) ─────────────────────────────────────────────
@app.get("/admin/commands")
async def list_commands():
    """Tüm kullanılabilir komutları listeler"""
    return {
        "predefined_queries": list(processor.queries.keys()),
        "procedures": list(processor.procedures.keys())
    }


@app.post("/admin/send")
async def send_message(
    request: Request,
    number: str = Query(..., description="WhatsApp numarası"),
    message: str = Query(..., description="Gönderilecek mesaj")
):
    """Mesaj göndermek için admin uç noktası"""
    # Basit yetki kontrolü
    auth_header = request.headers.get("Authorization", "")
    if auth_header != f"Bearer {settings.WEBHOOK_VERIFY_TOKEN}":
        raise HTTPException(status_code=401, detail="Yetkisiz")
    
    result = evolution.send_text(number, message)
    
    if "error" in result:
        return JSONResponse(
            status_code=400,
            content={"status": "error", "error": result["error"]}
        )
    
    return {"status": "sent", "result": result}


@app.get("/admin/query")
async def execute_query(
    request: Request,
    query: str = Query(..., description="Yürütülecek SQL sorgusu")
):
    """SQL sorgularını çalıştırmak için admin uç noktası"""
    # Basit yetki kontrolü
    auth_header = request.headers.get("Authorization", "")
    if auth_header != f"Bearer {settings.WEBHOOK_VERIFY_TOKEN}":
        raise HTTPException(status_code=401, detail="Yetkisiz")
    
    try:
        results = db.execute_query(query)
        return {"status": "ok", "results": results, "count": len(results)}
    except Exception as e:
        return JSONResponse(
            status_code=400,
            content={"status": "error", "error": str(e)}
        )


if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host=settings.APP_HOST,
        port=settings.APP_PORT,
        reload=settings.DEBUG
    )