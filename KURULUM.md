# 🖨 3dhizmetler — Nihai Paket ve Yayına Alma Rehberi

Üç bileşen, tek sistem:

```
frontend/   →  GitHub Pages          (müşterilerin gördüğü site)
backend/    →  Render / VPS          (sipariş motoru — FastAPI + SQLite)
panel/      →  Kendi bilgisayarınız  (yönetim — Streamlit)
```

Veri akışı:
```
Müşteri → [Site] → dosya+form → [API] → SQLite + Google Drive
                                  ↓
                     Telegram/E-posta bildirimi → SİZE
[Panel] ⇄ [API]  (siparişler, fiyatlar, modül aç/kapat — anında yayına yansır)
```

---

## ADIM 1 — Siteyi Yayınla (15 dk)

1. github.com → New repository → ad: `3dhizmetler`
2. `frontend/` klasörünün **içindekileri** repo köküne yükleyin
   (`index.html` kökte olmalı; `.nojekyll` gizlidir — eksikse boş dosya olarak elle oluşturun)
3. Settings → Pages → Branch `main` / `(root)` → Save
4. ✅ Site şu an WhatsApp-modunda canlı: 3D önizleme ve fiyat çalışır,
   sipariş butonu WhatsApp'a yönlendirir. API olmadan da iş görür!

## ADIM 2 — Backend'i Kur (30 dk)

1. `backend/` klasörünü **ayrı, private** bir GitHub reposuna yükleyin
2. render.com → New → Web Service → repoyu bağlayın
   - Build: `pip install -r requirements.txt`
   - Start: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
3. Environment sekmesi → en az şunları girin:
   - `ADMIN_KEY` = uzun rastgele bir dize (örn. `openssl rand -hex 24` çıktısı)
   - `ALLOWED_ORIGINS` = `https://KULLANICIADINIZ.github.io`
4. Deploy bitince test: `https://....onrender.com/api/health` → `{"status":"ok"}`

> ⚠️ Ücretsiz planda sunucu 15 dk işlemsizlikte uyur (ilk istek 30-60 sn).
> Çözüm: uptimerobot.com'da 10 dk'lık `/api/health` monitörü (ücretsiz).

## ADIM 3 — Siteyi API'ye Bağla (2 dk)

`frontend/js/config.js` → tek satır değiştir, GitHub'a push'la:
```js
const API_BASE = "https://SIZIN-API.onrender.com";
```
Artık "Talebi Gönder" gerçek sipariş oluşturur ve site ayarlarını API'den çeker.

## ADIM 4 — Bildirimleri Aç (10 dk, şiddetle önerilir)

**Telegram:** @BotFather → `/newbot` → token'ı Render'da `TELEGRAM_BOT_TOKEN`'a.
Botunuza bir mesaj atın → `https://api.telegram.org/bot<TOKEN>/getUpdates`
adresindeki `chat.id` → `TELEGRAM_CHAT_ID`'ye.

**Google Drive (opsiyonel):** backend/README.md'de adım adım.
**Turnstile bot koruması (opsiyonel):** backend/README.md'de.

## ADIM 5 — Paneli Çalıştır (10 dk)

```bash
cd panel
pip install -r requirements.txt
cp .env.example .env
python generate_password.py        # çıktıyı .env'e yapıştır
# .env: API_BASE_URL = Render adresiniz, ADMIN_KEY = Adım 2'dekiyle aynı
streamlit run panel.py
```

---

## ✅ Yayın Öncesi Kontrol Listesi

- [ ] KVKK metnindeki [köşeli parantezli] alanlar dolduruldu (kvkk.html) ve
      mümkünse bir hukukçuya gösterildi
- [ ] `gallery/` ve `partners/` içindeki örnek SVG'ler gerçek görsellerle değişti
      (JSON manifestlerini güncellemeyi unutmayın)
- [ ] Gerçek bir STL ile uçtan uca deneme: yükle → fiyat → sipariş →
      Telegram bildirimi geldi mi → panelde göründü mü
- [ ] Hacim değeri slicer'ınızla (Cura vb.) karşılaştırıldı
- [ ] Panelden bir fiyat değiştirilip sitede anında yansıdığı görüldü
- [ ] `ADMIN_KEY` ve panel parolası güçlü ve kimseyle paylaşılmadı

## 🧪 Proje Test Karnesi

| Aşama | Test | Sonuç |
|---|---|---|
| Geometri (JS) | küp hacmi, ASCII/binary STL, OBJ üçgenleme, hata yönetimi | 11/11 ✓ |
| Fiyat (JS) | FDM/reçine/minimum senaryoları | 6/6 ✓ |
| Backend API | sipariş, manipülasyon→manual_review, KVKK, limitler, admin | 22/22 ✓ |
| Panel | auth/kilit + canlı API entegrasyonu | 14/14 ✓ |
| **Parite** | **JS ↔ Python fiyat motoru, 96 kombinasyon** | **96/96 ✓** |
| Uçtan uca | site↔API↔panel canlı HTTP, CORS, rate limit (429), zarif düşüş | ✓ |

## 🔧 Sorun Giderme

- **Sitede fiyat görünüyor ama sipariş gitmiyor** → Tarayıcı konsolunda CORS
  hatası var mı? `ALLOWED_ORIGINS` tam olarak site adresinizle eşleşmeli
  (sonda `/` olmadan).
- **Panel "API'ye bağlanılamadı" diyor** → Render uykuda olabilir; 30 sn
  bekleyip yenileyin. `API_BASE_URL`'de `https://` var mı?
- **Telegram bildirimi gelmiyor** → Render loglarında "Telegram yapılandırılmamış"
  veya hata mesajını kontrol edin; token/chat_id'yi doğrulayın.
- **İlk siparişte fiyat farkı uyarısı (manual_review)** → Panelden fiyat
  değiştirdiyseniz müşterinin sayfası eski fiyatla açık kalmış olabilir;
  bu tasarım gereğidir, paneldеn onaylayın.
