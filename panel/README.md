# Modül 4 — Streamlit Yönetici Paneli (3dhizmetler)

Kod bilmeden siparişleri, fiyatları ve site modüllerini yönetin.
Panel veritabanına doğrudan dokunmaz; her şeyi Modül 3 API'sinin
admin uçları üzerinden yapar — bu sayede ayrı bir bilgisayardan
(hatta evdeki PC'den) bile çalıştırılabilir.

## 🚀 Kurulum

```bash
pip install -r requirements.txt
cp .env.example .env
python generate_password.py     # çıkan satırı .env'e yapıştırın
# .env içinde API_BASE_URL ve ADMIN_KEY'i doldurun
# (ADMIN_KEY backend'dekiyle AYNI olmalı)
streamlit run panel.py
# Tarayıcıda: http://localhost:8501
```

## 📑 Sayfalar

**📦 Siparişler** — Özet kartları (yeni / manuel inceleme / üretimde),
durum filtresi, tam tablo. Sipariş seçince: müşteri bilgileri, tek tıkla
WhatsApp açma, dosya/hacim/bağlayıcı fiyat (müşteri tahminiyle yan yana),
Drive klasör linki ve durum güncelleme.

**💰 Fiyatlandırma** — Malzeme bazında ₺/gram (FDM) veya ₺/ml + destek payı
(reçine), yoğunluklar, minimum sipariş tutarı, kabuk payı.
**Kaydet = sitede anında geçerli** (deploy beklemez).

**🧩 Modüller** — 8 bölümün aç/kapat anahtarları. Kapatılan bölüm sitede
menüsüyle birlikte anında gizlenir.

## 🔐 Güvenlik

- Parola **asla düz metin saklanmaz**: PBKDF2-HMAC-SHA256, 260.000 tur,
  rastgele salt, sabit zamanlı karşılaştırma
- 5 hatalı deneme → 5 dakika kilit (kaba kuvvet koruması)
- API ile iletişim X-Admin-Key başlığıyla; anahtar yanlışsa panel
  anlaşılır bir mesaj gösterir

> **Not — talimattan sapma ve gerekçesi:** Proje talimatı
> `streamlit-authenticator` öneriyordu. Bu kütüphane sürümler arasında
> API kıran değişiklikler yaptığı ve YAML + bcrypt + ek 4 bağımlılık
> getirdiği için, aynı güvenlik seviyesini (hash + kilit) sağlayan
> 90 satırlık yerleşik `auth.py` tercih edildi. İstenirse
> streamlit-authenticator'a geçiş 1 saatlik iştir.

## 🧪 Testler (14/14 geçti)

```bash
# Backend'i bir terminalde 8902 portunda çalıştırıp:
python -m tests.test_panel
```
Kapsam: hash üretimi/doğrulama, salt benzersizliği, deneme kilidi,
canlı backend'e karşı config çekme, modül ve fiyat değişikliklerinin
anında yansıması, yanlış anahtar reddi, kapalı sunucu mesajı.
Ayrıca Streamlit headless modda açılıp HTTP 200 verdi.

## 🌐 Paneli Nerede Çalıştırmalı?

1. **Kendi bilgisayarınızda (önerilen başlangıç):** İnternete açmaya gerek
   yok; API'ye uzaktan bağlanır. En güvenlisi.
2. **Streamlit Community Cloud (ücretsiz):** Repo + Secrets ile.
   Parola ekranı olsa da URL'i paylaşmayın.
3. **Backend ile aynı sunucuda:** `streamlit run panel.py --server.port 8501`
   + reverse proxy.

## ⏭ Proje Durumu

Bu, planlanan 4 modülün sonuncusudur. Sistem uçtan uca tamamlandı:
Site (GitHub Pages) → API (FastAPI+SQLite) → Drive/Telegram → Panel (Streamlit).
