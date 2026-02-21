"""
WhatsApp MSSQL Bot - Main Application
FastAPI webhook server for Evolution API integration
"""
from fastapi import FastAPI, Request, HTTPException, Query
from fastapi.responses import JSONResponse, HTMLResponse
from fastapi.templating import Jinja2Templates
import uvicorn
import logging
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

# Configure Logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler("bot.log", encoding="utf-8")
    ]
)
logger = logging.getLogger("WhatsAppBot")

# Create FastAPI app
app = FastAPI(
    title="WhatsApp MSSQL Bot",
    description="WhatsApp bot for MSSQL database queries via Evolution API",
    version="1.0.0"
)

# Templates
templates_dir = os.path.join(os.path.dirname(__file__), "templates")
templates = Jinja2Templates(directory=templates_dir)


@app.on_event("startup")
async def startup_event():
    """Initialize connections on startup"""
    logger.info("Starting WhatsApp MSSQL Bot...")
    
    # Connect to database
    if db.connect():
        logger.info("Database connection established")
        # Load doctor phone→resource_key mapping
        doctor_lookup.load_doctors(db)
    else:
        logger.warning("Database connection failed - some features may not work")
    
    # Check Evolution API
    if evolution.check_connection():
        logger.info("Evolution API connection OK")
    else:
        logger.warning("Evolution API connection check failed")


@app.on_event("shutdown")
async def shutdown_event():
    """Cleanup on shutdown"""
    logger.info("Shutting down...")
    db.disconnect()


@app.get("/")
async def root():
    """Root endpoint - health check"""
    return {
        "status": "running",
        "app": "WhatsApp MSSQL Bot",
        "version": "1.0.0",
        "timestamp": datetime.now().isoformat()
    }


@app.get("/health")
async def health_check():
    """Detailed health check endpoint"""
    db_ok, db_msg = db.test_connection()
    api_ok = evolution.check_connection()
    
    return {
        "database": {
            "status": "ok" if db_ok else "error",
            "message": db_msg if not db_ok else "Connected"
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
    Webhook verification endpoint for Evolution API setup
    """
    if hub_mode == "subscribe" and hub_verify_token == settings.WEBHOOK_VERIFY_TOKEN:
        logger.info("Webhook verified successfully")
        return int(hub_challenge)
    
    logger.warning(f"Webhook verification failed: mode={hub_mode}, token={hub_verify_token}")
    raise HTTPException(status_code=403, detail="Verification failed")


@app.post("/webhook")
async def webhook(request: Request):
    """
    Main webhook endpoint for receiving WhatsApp messages
    Handles incoming messages from Evolution API
    """
    try:
        payload = await request.json()
        logger.info(f"Received webhook payload")
        
        # Log raw payload for debugging
        logger.warning(f"Raw Payload: {payload}")
        
        # Extract message type (supports old 'type' and new 'event' fields)
        msg_type = payload.get("event") or payload.get("type")
        
        # Handle different message types
        if msg_type == "messages.upsert":
            return await _handle_message(payload)
        elif msg_type == "connection.update":
            return await _handle_connection_update(payload)
        else:
            logger.debug(f"Unhandled message type: {msg_type}")
            return {"status": "ignored", "type": msg_type}
            
    except Exception as e:
        logger.error(f"Webhook error: {e}", exc_info=True)
        return JSONResponse(
            status_code=500,
            content={"status": "error", "message": str(e)}
        )


async def _handle_message(payload: dict) -> dict:
    """Handle incoming WhatsApp message"""
    data = payload.get("data", {})
    
    # Extract message key information
    key = data.get("key", {})
    remote_jid = key.get("remoteJid", "")
    from_me = key.get("fromMe", False)
    
    # Allow messages sent by the bot itself (useful for testing or self-reminders)
    # The command processor will naturally ignore non-commands so it won't infinite-loop.
    
    # Extract message content
    message = data.get("message", {})
    
    # Get text from different message types
    text = (
        message.get("conversation") or
        message.get("extendedTextMessage", {}).get("text") or
        message.get("imageMessage", {}).get("caption") or
        ""
    )
    
    if not text:
        return {"status": "no_text"}
    
    # Extract sender number
    sender_number = remote_jid.split("@")[0]
    
    # Check if group message
    is_group = "@g.us" in remote_jid
    if is_group:
        logger.debug(f"Ignoring group message from {remote_jid}")
        return {"status": "ignored_group"}
    
    logger.info(f"Message from {sender_number}: {text[:50]}...")
    
    # Process command
    response_text = processor.process(text, sender_number)
    
    # Send response if any
    if response_text:
        # For groups, mention the user
        if is_group:
            response_text = f"@{sender_number}\n{response_text}"
        
        result = evolution.send_text(remote_jid, response_text)
        
        if "error" in result:
            logger.error(f"Failed to send response: {result['error']}")
            return {"status": "send_error", "error": result["error"]}
        
        return {"status": "processed", "response_sent": True}
    
    return {"status": "processed", "response_sent": False}


async def _handle_connection_update(payload: dict) -> dict:
    """Handle Evolution API connection status updates"""
    data = payload.get("data", {})
    state = data.get("state", "unknown")
    instance = data.get("instance", "")
    
    logger.info(f"Connection update: {instance} - {state}")
    
    return {"status": "connection_update", "state": state}


# ── Admin Panel ─────────────────────────────────────────────────────────

@app.get("/admin", response_class=HTMLResponse)
async def admin_panel(request: Request):
    """Serve the admin panel HTML"""
    return templates.TemplateResponse("admin.html", {"request": request})


@app.post("/admin/login")
async def admin_login(request: Request):
    """Authenticate admin and return JWT token"""
    body = await request.json()
    username = body.get("username", "")
    password = body.get("password", "")
    cfg = get_config()
    if verify_credentials(username, password, cfg):
        return {"token": create_token(username)}
    raise HTTPException(status_code=401, detail="Geçersiz kullanıcı adı veya şifre")


@app.get("/admin/config")
async def admin_get_config(request: Request):
    """Return current config (JWT required)"""
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer ") or not verify_token(auth[7:]):
        raise HTTPException(status_code=401, detail="Yetkisiz erişim")
    cfg = get_config()
    # Mask password fields for display
    safe = dict(cfg)
    safe["admin_password"] = "\u2022" * 8 if safe.get("admin_password") else ""
    return safe


@app.post("/admin/config")
async def admin_save_config(request: Request):
    """Save config to persistent JSON file (JWT required)"""
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer ") or not verify_token(auth[7:]):
        raise HTTPException(status_code=401, detail="Yetkisiz erişim")
    body = await request.json()
    if save_config(body):
        return {"status": "ok", "message": "Ayarlar kaydedildi"}
    raise HTTPException(status_code=500, detail="Kayıt başarısız")


@app.post("/admin/restart")
async def admin_restart(request: Request):
    """Restart the bot process (JWT required)"""
    import asyncio, sys, os
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer ") or not verify_token(auth[7:]):
        raise HTTPException(status_code=401, detail="Yetkisiz erişim")
    
    async def do_restart():
        await asyncio.sleep(1)
        os.execv(sys.executable, [sys.executable] + sys.argv)
    
    asyncio.create_task(do_restart())
    return {"status": "ok", "message": "Bot yeniden başlatılıyor..."}


# ── Legacy Admin endpoints ─────────────────────────────────────────────
@app.get("/admin/commands")
async def list_commands():
    """List all available commands"""
    return {
        "predefined_queries": list(processor.queries.keys()),
        "procedures": list(processor.procedures.keys())
    }


@app.post("/admin/send")
async def send_message(
    request: Request,
    number: str = Query(..., description="WhatsApp number"),
    message: str = Query(..., description="Message to send")
):
    """Admin endpoint to send messages"""
    # Simple auth check
    auth_header = request.headers.get("Authorization", "")
    if auth_header != f"Bearer {settings.WEBHOOK_VERIFY_TOKEN}":
        raise HTTPException(status_code=401, detail="Unauthorized")
    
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
    query: str = Query(..., description="SQL query to execute")
):
    """Admin endpoint to execute SQL queries"""
    # Simple auth check
    auth_header = request.headers.get("Authorization", "")
    if auth_header != f"Bearer {settings.WEBHOOK_VERIFY_TOKEN}":
        raise HTTPException(status_code=401, detail="Unauthorized")
    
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