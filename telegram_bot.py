# -*- coding: utf-8 -*-
"""
TELEGRAM KANAL ENTEGRASYONU
===========================
Telegram kanalından mesajları okuyup analiz eden bot.

Kurulum:
    pip install python-telegram-bot requests

Kullanım:
    1. .env dosyasına TELEGRAM_BOT_TOKEN ekle
    2. python telegram_bot.py
"""

import asyncio
import logging
import requests
import os
import socket
from dotenv import load_dotenv
import json
from datetime import datetime
from telegram import Update
from telegram.ext import Application, MessageHandler, CommandHandler, ContextTypes, filters
from telegram.request import HTTPXRequest

# Logging ayarları
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# ===========================================
# AYARLAR - BU DEĞERLERİ DEĞİŞTİR!
# ===========================================
load_dotenv()
# BotFather'dan aldığın token
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")

# Flask API adresi (local)
API_URL = "http://localhost:5000/api"

# İzlenecek kanal ID'leri (- ile başlar, örn: -1001234567890)
# Birden fazla kanal ekleyebilirsin
WATCHED_CHANNELS = []  # Boş bırakırsan tüm mesajları işler

# ===========================================
# API FONKSİYONLARI
# ===========================================

def is_bot_active() -> bool:
    """
    API'den bot durumunu kontrol et.
    """
    try:
        response = requests.get(f"{API_URL}/bot/status", timeout=5)
        if response.status_code == 200:
            return response.json().get("active", True)
    except:
        pass
    return True  # Bağlantı yoksa varsayılan olarak aktif

def analyze_message(text: str) -> dict:
    """
    Mesajı Flask API'ye gönderip analiz sonucunu al.
    """
    try:
        response = requests.post(
            f"{API_URL}/analyze",
            json={"text": text},
            timeout=30
        )
        
        if response.status_code == 200:
            return response.json()
        else:
            logger.error(f"API Error: {response.status_code} - {response.text}")
            return None
            
    except requests.exceptions.RequestException as e:
        logger.error(f"Connection Error: {e}")
        return None

def send_to_dashboard(result: dict, original_text: str, source: str = "telegram"):
    """
    Analiz sonucunu dashboard'a gönder (WebSocket veya API ile).
    """
    try:
        # Tweet olarak ekle
        tweet_data = {
            "text": original_text,
            "source": source,
            "timestamp": datetime.now().isoformat(),
            "analysis": result
        }
        
        response = requests.post(
            f"{API_URL}/tweets",
            json=tweet_data,
            timeout=10
        )
        
        return response.status_code == 200 or response.status_code == 201
        
    except Exception as e:
        logger.error(f"Dashboard Error: {e}")
        return False

# ===========================================
# TELEGRAM HANDLERS
# ===========================================

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Gelen her mesajı işle.
    """
    # Bot aktif mi kontrol et
    if not is_bot_active():
        return
    
    # Mesaj içeriğini al
    message = update.effective_message
    
    if not message or not message.text:
        return
    
    text = message.text
    chat_id = message.chat_id
    chat_title = message.chat.title if message.chat.title else "Bilinmeyen Kaynak"
    
    # Eğer belirli kanallar izleniyorsa, sadece onları işle
    if WATCHED_CHANNELS and chat_id not in WATCHED_CHANNELS:
        logger.debug(f"Skipping message from {chat_id}")
        return
    
    logger.info(f"📩 Yeni mesaj [{chat_title}]: {text[:50]}...")
    
    # Mesajı analiz et
    result = analyze_message(text)
    
    if result is None:
        logger.warning("Analiz başarısız!")
        return
    
    is_help = result.get("is_help_request", False)
    confidence = result.get("confidence", 0)
    entities = result.get("entities", {})
    
    # Sonucu logla
    status = "🚨 YARDIM TALEBİ" if is_help else "ℹ️ Normal Mesaj"
    logger.info(f"{status} (Güven: {confidence*100:.1f}%)")
    
    if entities:
        logger.info(f"   Bulunan Varlıklar: {entities}")
    
    # TÜM mesajları dashboard'a gönder (yardım talebi olsun veya olmasın)
    success = send_to_dashboard(result, text, f"telegram:{chat_title}")
    if success:
        logger.info("✅ Dashboard'a gönderildi!")
    else:
        logger.warning("⚠️ Dashboard'a gönderilemedi")
        
        # İsteğe bağlı: Bot'un mesaja tepki vermesi
        # await message.reply_text("🚨 Bu mesaj yardım talebi olarak algılandı ve koordinasyon ekibine iletildi.")

async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    /start komutu
    """
    await update.message.reply_text(
        "🤖 Afet Koordinasyon Bot\n\n"
        "Bu bot, Telegram kanallarındaki mesajları analiz ederek "
        "yardım taleplerini otomatik olarak tespit eder.\n\n"
        "Bot bir kanala eklendiğinde, o kanaldaki tüm mesajları "
        "gerçek zamanlı olarak analiz edecektir."
    )

async def status_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    /status komutu - API durumunu kontrol et
    """
    try:
        response = requests.get(f"{API_URL}/health", timeout=5)
        if response.status_code == 200:
            await update.message.reply_text("✅ API Durumu: Çalışıyor")
        else:
            await update.message.reply_text(f"⚠️ API Durumu: Hata ({response.status_code})")
    except:
        await update.message.reply_text("❌ API Durumu: Bağlantı Yok")

# ===========================================
# MAIN
# ===========================================

def main():
    """
    Bot'u başlat.
    """
    if TELEGRAM_BOT_TOKEN == "YOUR_BOT_TOKEN_HERE":
        print("=" * 50)
        print("❌ HATA: Lütfen TELEGRAM_BOT_TOKEN değerini ayarla!")
        print("=" * 50)
        print("\n1. Telegram'da @BotFather ile konuş")
        print("2. /newbot komutu ile yeni bot oluştur")
        print("3. Aldığın token'ı bu dosyaya yapıştır")
        print("\nÖrnek: TELEGRAM_BOT_TOKEN = '123456789:ABCdefGHIjklMNOpqrsTUVwxyz'")
        return
    
    # ===========================================
    # WINDOWS ORTAM DÜZELTMELERİ
    # ===========================================
    # Windows'ta event loop ve timeout sorunlarını düzelt
    try:
        # Windows event loop policy düzelt
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
        logger.info("✓ Windows event loop policy ayarlandı")
    except Exception as e:
        logger.warning(f"Event loop policy ayarlanamadı: {e}")
    
    # IPv6'yı devre dışı bırak (Windows'ta timeout sorunlarına yol açabilir)
    try:
        socket.has_ipv6 = False
        logger.info("✓ IPv6 devre dışı bırakıldı")
    except Exception as e:
        logger.warning(f"IPv6 devre dışı bırakılamadı: {e}")
    
    print("=" * 50)
    print("🤖 AFET KOORDİNASYON TELEGRAM BOT")
    print("=" * 50)
    print(f"📡 API: {API_URL}")
    print(f"📢 İzlenen Kanallar: {len(WATCHED_CHANNELS) if WATCHED_CHANNELS else 'Tümü'}")
    print("=" * 50)
    print("\n🚀 Bot başlatılıyor...\n")
    
    # HTTPX timeout ayarları (Windows'ta daha uzun timeout gerekiyor)
    request = HTTPXRequest(
        connect_timeout=20.0,
        read_timeout=20.0,
        write_timeout=20.0,
        pool_timeout=20.0
    )
    logger.info("✓ HTTPX timeout ayarları yapılandırıldı")
    
    # Bot uygulamasını oluştur (özel request ayarlarıyla)
    app = (
        Application.builder()
        .token(TELEGRAM_BOT_TOKEN)
        .request(request)
        .build()
    )
    
    # Komut handler'ları
    app.add_handler(CommandHandler("start", start_command))
    app.add_handler(CommandHandler("status", status_command))
    
    # Mesaj handler'ı (tüm text mesajları)
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    
    # Bot'u çalıştır
    print("✅ Bot aktif! Mesajlar dinleniyor...")
    print("   Durdurmak için Ctrl+C\n")
    
    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()
