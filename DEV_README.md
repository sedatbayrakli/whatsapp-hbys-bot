# Geliştirme (Dev) Ortamı Kullanım Rehberi

Bu proje için geliştirme süreçlerini canlı (production) ortamdan ayırmak amacıyla bir `dev` ortamı oluşturulmuştur.

## 1. Dal (Branch) Yönetimi
Geliştirme yaparken her zaman `dev` dalında (branch) çalıştığınızdan emin olun:
```bash
git checkout dev
```
Geliştirmeler tamamlandığında ve test edildiğinde kodlar `main` dalına birleştirilecektir (merge edilecektir).

## 2. Ortam Değişkenleri (.env.dev)
Geliştirme ortamında kullanacağınız değişkenler `.env.dev` dosyasında tutulmaktadır. Veritabanı veya API testleriniz için bu dosyadaki ayarları kendi yerel (local) ortamınıza göre değiştirebilirsiniz. Unutmayın, bu dosya git üzerinde takip edilmez (`.gitignore`'a eklenmiştir), bu yüzden şifre vs. yazmak güvenlidir.

## 3. Geliştirme Konteynerini Başlatma (Docker)
Canlı tarafla (port 8001 vb.) ve veritabanıyla çakışmamak için özel bir `docker-compose.dev.yml` hazırlandı. Geliştirme botunuzu başlatmak için:
```bash
docker-compose -f docker-compose.dev.yml --env-file .env.dev up -d --build
```
komutunu kullanmalısınız.

Bot geliştirme portu `8002` üzerinden açılacaktır (içeride `8001` çalışsa da dışarıya `8002` yayın yapar).

Geliştirme konteynerini durdurmak için:
```bash
docker-compose -f docker-compose.dev.yml down
```
yapabilirsiniz.

## 4. Logları İzleme
Geliştirme ortamındaki botunuzun loglarını izlemek için:
```bash
docker logs -f whatsapp_hbys_bot_dev
```

İyi geliştirmeler!
