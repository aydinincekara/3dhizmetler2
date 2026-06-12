# Modül 3 — Backend API (3dhizmetler)

FastAPI tabanlı sipariş ve dosya motoru. Bu paket iki klasör içerir:

```
backend/    Python API (harici sunucuya kurulacak)
frontend/   Güncellenmiş tam site (Modül 1+2+3 — GitHub Pages'a yüklenecek)
```

## 🚀 Backend Kurulum (Yerel Test)

```bash
cd backend
python -m venv venv && source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env        # değerleri doldurun (en az ADMIN_KEY ve ALLOWED_ORIGINS)
uvicorn app.main:app --reload --port 8000
# Test: http://localhost:8000/api/health
```

## 🧪 Otomatik Testler (22/22 geçti)

```bash
cd backend
python -m tests.test_api
```

Kapsam: config servisi, geçerli sipariş + bağlayıcı fiyat, **fiyat manipülasyonu
→ manual_review**, KVKK'sız red, geçersiz e-posta/uzantı/bozuk dosya/boyut aşımı
redleri, admin yetkilendirme, config'in anlık güncellenmesi, durum değişikliği.

## 🔌 Frontend'i API'ye Bağlama

`frontend/js/config.js` dosyasında tek satır:

```js
const API_BASE = "https://api-adresiniz.onrender.com";
```

Bu yapıldığında otomatik olarak: site ayarları `/api/config`'ten gelir,
"Talebi Gönder" butonu dosya + form + onayları gerçek siparişe dönüştürür.
Boş bırakılırsa site Modül 2 davranışıyla (yalnızca WhatsApp) çalışmaya devam eder.

## 🌐 Sunucuya Yayınlama (Render örneği — ücretsiz)

1. `backend/` klasörünü ayrı bir GitHub reposuna yükleyin
2. render.com → New Web Service → repoyu seçin
3. Build: `pip install -r requirements.txt`
   Start: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
4. Environment sekmesinden `.env.example`'daki değişkenleri girin
5. ⚠️ Ücretsiz plan 15 dk işlemsizlikte uyur; ilk istek 30-60 sn gecikebilir.
   Çözüm: UptimeRobot ile 10 dk'da bir `/api/health`'e ping atın.

## 🔐 Entegrasyon Kurulumları

**Telegram (10 dakika, ücretsiz):**
1. Telegram'da @BotFather → `/newbot` → token'ı `TELEGRAM_BOT_TOKEN`'a yazın
2. Botunuza bir mesaj atın, sonra tarayıcıda
   `https://api.telegram.org/bot<TOKEN>/getUpdates` açın → `chat.id` değerini
   `TELEGRAM_CHAT_ID`'ye yazın

**Google Drive:**
1. console.cloud.google.com → proje açın → Drive API'yi etkinleştirin
2. Service Account oluşturup JSON anahtarını indirin → `secrets/` klasörüne koyun
3. Drive'da bir ana klasör açın, servis hesabının e-postasıyla paylaşın,
   klasör ID'sini `GDRIVE_PARENT_FOLDER_ID`'ye yazın

**Cloudflare Turnstile (bot koruması):**
dash.cloudflare.com → Turnstile → site ekleyin → secret'ı `TURNSTILE_SECRET`'a yazın.
(Tanımlanmazsa doğrulama atlanır — geliştirme modu.)

> Entegrasyonların hiçbiri zorunlu değildir: yapılandırılmayanlar atlanır,
> sipariş her durumda veritabanına kaydedilir.

## 📡 API Özeti

| Endpoint | Açıklama |
|---|---|
| `GET /api/health` | Sağlık kontrolü |
| `GET /api/config` | Modül + fiyat ayarları (frontend çeker) |
| `POST /api/order` | Sipariş (10/saat IP limiti) |
| `PUT /api/admin/config` | Ayar güncelle (X-Admin-Key) |
| `GET /api/admin/orders` | Sipariş listesi (X-Admin-Key) |
| `PUT /api/admin/orders/{id}/status` | Durum güncelle (X-Admin-Key) |

## 🛡 Güvenlik Özellikleri

- Bağlayıcı fiyat sunucuda hesaplanır; tarayıcı tahmini %5+ saparsa sipariş
  `manual_review` durumuna düşer (manipülasyon koruması)
- KVKK + fikri mülkiyet onayları sunucuda da zorunlu, tarih damgasıyla kayıt altında
- Yalnızca .stl/.obj + içerik doğrulaması + 100 MB sınır (parçalı okuma)
- IP başına 10 sipariş/saat, CORS yalnızca sizin alan adınız
- Gizli bilgiler yalnızca .env'de; `secrets/` git'e girmez

## ⏭ Sonraki Modül (4): Streamlit Admin Paneli

Sipariş listesi/durum yönetimi, fiyat parametreleri ve modül aç/kapat —
hepsi bu API'nin admin endpoint'leri üzerinden.
