# WhatsApp MSSQL Bot

WhatsApp üzerinden MSSQL veritabanında sorgu ve stored procedure (saklı yordam) çalıştırmak için geliştirilmiş bir bottur. Evolution API ile entegre bir şekilde çalışır.

## Özellikler

- WhatsApp üzerinden MSSQL sorgularını anlık çalıştırma
- Ön tanımlı ve modüler rapor komutları (günlük ciro, hasta sayısı, stok sorgulama vb.)
- Stored procedure (saklı yordam) desteği
- Yönetici (Admin) numaraları için doğrudan ham SQL çalıştırma yetkisi
- Grup mesajlarını destekler
- Güvenli erişim kontrolü (Yetkili numaralar listesi)

## Kurulum

### 1. Gereksinimler

```bash
# Python 3.9 veya daha güncel bir sürüm gereklidir
python --version

# Sanal ortam (virtual environment) oluşturun
python -m venv venv
source venv/bin/activate  # Linux/Mac için
# veya
venv\Scripts\activate  # Windows için

# Bağımlılıkları yükleyin
pip install -r requirements.txt
```

### 2. Yapılandırma (Konfigürasyon)

`.env.example` dosyasını `.env` olarak kopyalayın ve değerleri kendi sisteminize göre düzenleyin:

```bash
cp .env.example .env
```

Tipik bir `.env` dosyası içeriği şu şekildedir:

```env
# Evolution API Ayarları
EVOLUTION_API_URL=https://sizin-evolution-api-adresiniz.com
EVOLUTION_API_KEY=api-anahtarınız
EVOLUTION_INSTANCE_NAME=ornek-instance

# MSSQL Veritabanı Ayarları
DB_SERVER=192.168.1.100
DB_PORT=1433
DB_USER=sa
DB_PASSWORD=sifreniz
DB_NAME=HBYS_DB

# Güvenlik ve Yetkilendirme
ALLOWED_NUMBERS=905XXXXXXXXX,905YYYYYYYYY
ADMIN_NUMBERS=905XXXXXXXXX

# Webhook Güvenliği
WEBHOOK_VERIFY_TOKEN=guvenli-token-degeriniz
```

### 3. Evolution API Webhook Ayarı

Evolution API panelinize giriş yapıp, mesajların iletileceği webhook URL'ini ayarlayın:

```
https://sizin-sunucunuz.com/webhook
```

Webhook doğrulaması için `WEBHOOK_VERIFY_TOKEN` değeri kullanılır.

### 4. Botu Çalıştırma

```bash
# Geliştirme (development) modunda çalıştırmak için:
python main.py

# veya Uvicorn ile çalıştırmak için:
uvicorn main:app --host 0.0.0.0 --port 8001 --reload
```

## Kullanım

### Temel Komutlar

| Komut | Açıklama |
|-------|----------|
| `!help` veya `!yardım` | Tüm komutları, kullanım örnekleriyle birlikte WhatsApp üzerinden listeler |
| `!test` | Veritabanı ve API bağlantı durumunu kontrol eder |

### Rapor Komutları

| Komut | Açıklama |
|-------|----------|
| `!ciro` | Günlük ciro özeti |
| `!aylikciro` | Aylık ciro özeti |
| `!muayene` | Günlük muayene istatistiklerini birim ve poliklinik bazlı gruplar |
| `!hasta` | Günlük hasta sayısı |
| `!randevu` | Günlük randevu listesi |
| `!stok parol` | İçerisinde 'parol' geçen ve bakiyesi bulunan stokları listeler |
| `!tahsilat` | Günlük tahsilat özeti |
| `!doktor` | Doktor performans istatistikleri |
| `!lab` | Bekleyen laboratuvar istekleri |
| `!fatura` | Günlük fatura özeti |
| `!yatak` | Yatak doluluk durumu |

### Tarih ve Aralık Parametreleri

Kayıtlı rapor komutlarının çoğu geçmiş tarihteki verileri veya iki tarih aralığını getirmek için parametre alabilir. **Sistem performansını korumak için aralıklar en fazla 31 gün (1 Ay) olabilir.**

```
!ciro dün                       # Dünün cirosunu getirir
!ciro hafta                     # Bu haftanın başından (Pzt) bugüne ciroyu getirir
!muayene ay                     # Bu ayın başından bugüne muayeneleri getirir
!kurum 2024-05-15               # Belirli bir tarihin ciro/hakedişini getirir
!muayene 2024-05-01:2024-05-15  # 15 günlük tarih aralığını getirir (:)
!kurum 2024-05-01/2024-05-15    # (Alternatif olarak / kullanılabilir)
```

### Komutlara Özel Yardım (Sub-Command)

Herhangi bir rapor komutunun detaylı kullanımını, parametrelerini ve örneklerini görmek için sonuna `yardim` yazabilirsiniz:

```
!ciro yardim
!kurum yardım
!muayene help
```

### Admin Komutları

Yönetici yetkisine sahip numaralar için ek komutlar mevcuttur:

```
!sql SELECT TOP 5 * FROM HASTA
```

**Dikkat:** Ham SQL komutları sadece `.env` dosyasında belirtilen `ADMIN_NUMBERS` listesindeki numaralardan çalıştırılabilir.

### Stored Procedure Kullanımı

```
!proc_bakiye 12345    # Hasta ID'si ile bakiye sorgulama
!proc_istek 12345     # Hasta istekleri sorgulama
```

## API Uç Noktaları (Endpoints)

### Webhook

- `GET /webhook/verify` - Webhook URL doğrulama
- `POST /webhook` - Evolution API'den gelen mesajları karşılama

### Yönetici (Admin)

- `GET /admin/commands` - Tanımlı komut listesini getirir
- `POST /admin/send?number=xxx&message=xxx` - Belirtilen numaraya WhatsApp üzerinden mesaj gönderir
- `GET /admin/query?query=xxx` - SQL sorgusu çalıştırır ve veriyi döndürür

### Sistem (Health)

- `GET /` - Ana servis durumu
- `GET /health` - Detaylı sağlık ve bağlantı kontrolü

## Sorgu Geliştirme (Modüler Yapı)

Bot sisteminin veritabanı sorguları `core/queries/` dizini altında alanlarına göre ayrılmıştır (Örn: `revenue.py`, `examination.py`, `inventory.py`). 

Yeni bir sorgu eklemek istediğinizde ilgili alandaki Python dosyasına aşağıdaki yapıda bir formül eklemeniz yeterlidir:

```python
    "ozel_sorgu": {
        "keywords": ["!ozel", "!raporum"],
        "description": "Özel raporun açıklaması",
        "query": "SELECT * FROM RAPOR_TABLOSU WHERE TARIH >= @dtStart",
        "format": "default"
    }
```

## Güvenlik Önlemleri

1. **ALLOWED_NUMBERS**: Bu alan boş bırakılırsa size mesaj atan tüm numaralar açık komutları çalıştırabilir. Belirli numaralar girilirse sadece bu numaralar botla etkileşime geçebilir.
2. **ADMIN_NUMBERS**: Sadece bu listedeki yetkili numaralar `!sql` komutuyla doğrudan veritabanına müdahale edebilir.
3. **WEBHOOK_VERIFY_TOKEN**: Webhook doğrulaması aracılığıyla, dışarıdan gelen rastgele isteklerin önüne geçilir.

## Loglama

Botun arkaplanda ne yaptığını detaylı görebilmek için tüm loglar `bot.log` dosyasına yazılır:

```bash
tail -f bot.log
```

## Hata Giderme

### Veritabanı Bağlantı Sorunları

```
WhatsApp'tan !test komutu ile durumu analiz edin.
```

### Evolution API İletişim Sorunları

- API anahtarı (`apikey`) ve Instance ismini `.env` üzerinden doğrulayın.
- Evolution API panelinden Instance'ın aktif olduğunu (Connected) kontrol edin.
- `bot.log` üzerinde `Evolution API connection check failed` uyarısını takip edin.

### Webhook Çalışmıyorsa

- `ngrok` veya sunucu IP'sinin doğru şekilde Evolution panelinde ayarlandığına emin olun.
- Token doğrulama değerlerini eşleştirin.
- FastAPI sunucusuna isteklerin düşüp düşmediğini konsoldan kontrol edin.

## Docker ile Çalıştırma

Geliştirici ortamınızı Docker ile konteynerize etmek için:

```bash
docker build -t whatsapp-mssql-bot .
docker run -p 8001:8001 --env-file .env whatsapp-mssql-bot
```

## Lisans

MIT License