# Modül 2 — 3D Görüntüleyici + Dinamik Fiyatlandırma (3dhizmetler)

Bu paket **tam siteyi** içerir (Modül 1 + Modül 2). Önceki yüklemenin üzerine
yazılarak GitHub Pages'a aynen yüklenebilir.

## 🆕 Modül 2 ile Gelenler

- **3D Görüntüleyici (Three.js):** .STL (binary + ASCII) ve .OBJ sürükle-bırak
  yükleme, döndürme (sürükle), yakınlaştırma (tekerlek / iki parmak pinch)
- **Geometri analizi:** Hacim (cm³), boyutlar (mm), üçgen sayısı —
  tamamen tarayıcıda, dosya hiçbir sunucuya gönderilmez
- **Dinamik fiyat:** Malzeme (PLA/ABS/PETG/Reçine) × doluluk seçimi anlık fiyat
  - FDM: hacim × yoğunluk × etkin doluluk (kabuk payı dahil) × ₺/g
  - Reçine: ml × destek payı × ₺/ml (doluluk uygulanmaz — teknik olarak doğru)
  - Minimum sipariş tutarı desteği
- **WhatsApp sipariş köprüsü:** "Bu Fiyatla Sipariş Görüş" butonu dosya adı,
  hacim, malzeme ve fiyatı hazır mesaj olarak WhatsApp'a taşır

## 📁 Yeni Dosyalar

```
js/geometry.js   STL/OBJ ayrıştırıcı + hacim/bbox hesabı (saf, test edilebilir)
js/viewer.js     Three.js sahnesi, kontroller, dosya işleme
js/pricing.js    Fiyat motoru ve arayüzü
```

## ⚙️ Fiyat Parametrelerini Değiştirme

Şimdilik `js/pricing.js` başındaki `DEFAULT_PRICING` nesnesinden:

```js
minPriceTL: 150,          // minimum sipariş tutarı
shellFactor: 0.25,        // FDM kabuk/duvar payı
materials: {
  pla:  { density: 1.24, pricePerGram: 4.0 },   // ₺/gram
  ...
  resin: { pricePerMl: 9.0, supportPct: 0.20 }  // ₺/ml + destek payı
}
```

**Modül 3'te** bu değerler Streamlit panelinden yönetilecek; API yayında
olduğunda buradaki değerler otomatik olarak ezilecek (altyapı hazır).

> ⚠️ **Güvenlik notu:** Tarayıcıdaki fiyat tahminidir ve teknik olarak müşteri
> tarafından manipüle edilebilir. Bağlayıcı fiyat Modül 3'te backend tarafından
> aynı dosya üzerinden yeniden hesaplanacaktır. Arayüzde de "ön bilgilendirme"
> ibaresi bu yüzden vardır.

## 🧪 Yapılan Otomatik Testler (geçti)

- 10 mm küp → hacim tam 1000 mm³ (binary STL, ASCII STL, OBJ üçünde de)
- Dörtgen yüzlü OBJ → doğru üçgenleme (12 üçgen)
- Bozuk/kısa dosyalar → kullanıcıya anlaşılır hata, sayfa çökmez
- PLA %30 / %100, reçine destek payı, minimum fiyat tabanı senaryoları

## ✋ Elle Test Listesi (tarayıcıda)

- [ ] Bir STL dosyası sürükleyin → model turuncu olarak görünmeli
- [ ] Sürükleyerek döndürün, tekerlekle yakınlaştırın (mobilde pinch)
- [ ] Boyut/hacim değerleri slicer programınızla (Cura vb.) karşılaştırın
- [ ] Malzeme değiştirin → fiyat anında değişmeli
- [ ] Reçine seçin → doluluk satırı gizlenmeli, destek notu çıkmalı
- [ ] "Bu Fiyatla Sipariş Görüş" → WhatsApp'ta dolu mesaj açılmalı
- [ ] 100 MB üzeri veya .zip gibi dosya → anlaşılır hata mesajı

## 🌐 Yayınlama

Modül 1 ile aynı: klasör içeriğini repo köküne yükleyin. Three.js,
cdnjs.cloudflare.com üzerinden yüklenir (GitHub Pages ile sorunsuz).

## ⏭ Sonraki Modül (3): Python API

- Form + dosyanın backend'e gönderimi, bağlayıcı fiyat hesabı
- Google Drive klasörleme, Telegram/e-posta bildirimi
- `/api/config` ile modül ve fiyat ayarlarının uzaktan yönetimi
