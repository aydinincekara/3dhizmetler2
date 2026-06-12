"""
tests/test_api.py — Uçtan uca API testleri
Çalıştırma: backend/ klasöründe `python -m tests.test_api`
"""
from __future__ import annotations

import os
import struct
import sys

# Test izolasyonu: geçici veritabanı
os.environ["DATABASE_URL"] = "sqlite:///./data/test.db"
os.environ["ADMIN_KEY"] = "test-admin-key"
os.environ["MAX_UPLOAD_MB"] = "2"  # boyut sınırı testini kolaylaştırır

for f in ("data/test.db",):
    if os.path.exists(f):
        os.remove(f)

from fastapi.testclient import TestClient  # noqa: E402

from app.database import init_db  # noqa: E402
from app.main import app  # noqa: E402
from app.pricing import calc_price  # noqa: E402

# TestClient'ı context manager olmadan kullandığımız için startup
# event'leri tetiklenmez; başlatmayı elle yapıyoruz.
os.makedirs("data/uploads", exist_ok=True)
init_db()

client = TestClient(app)
passed = failed = 0


def check(name: str, cond: bool, info: str = ""):
    global passed, failed
    passed += cond
    failed += not cond
    print(f"{'✓' if cond else '✗'} {name} {info}")


def cube_stl(size: float = 10.0) -> bytes:
    """size mm kenarlı küpün binary STL'i (12 üçgen, dışa dönük)."""
    v = [(0,0,0),(size,0,0),(size,size,0),(0,size,0),(0,0,size),(size,0,size),(size,size,size),(0,size,size)]
    faces = [(0,2,1),(0,3,2),(4,5,6),(4,6,7),(0,1,5),(0,5,4),(2,3,7),(2,7,6),(1,2,6),(1,6,5),(3,0,4),(3,4,7)]
    out = bytearray(80) + struct.pack("<I", len(faces))
    for f in faces:
        out += struct.pack("<3f", 0, 0, 0)  # normal
        for i in f:
            out += struct.pack("<3f", *v[i])
        out += b"\x00\x00"
    return bytes(out)


FORM_OK = {
    "name": "Test Müşteri", "phone": "05551234567", "email": "test@ornek.com",
    "note": "deneme siparişi", "material": "pla", "infill": "0.30",
    "kvkk": "true", "ip_consent": "true",
}

# ---- 1. Sağlık ve config ----
r = client.get("/api/health")
check("health 200", r.status_code == 200)

r = client.get("/api/config")
check("config 200", r.status_code == 200)
cfg = r.json()
check("config modüller içeriyor", cfg["modules"].get("viewer") is True)
check("config fiyat içeriyor", "pla" in cfg["pricing"]["materials"])

# ---- 2. Geçerli sipariş (10mm küp = 1 cm³ → min fiyat 150₺) ----
expected = calc_price(1.0, "pla", 0.30).price
r = client.post("/api/order", data={**FORM_OK, "client_price": str(expected)},
                files={"file": ("kup.stl", cube_stl(10), "application/octet-stream")})
check("sipariş 200", r.status_code == 200, f"({r.status_code})")
body = r.json()
check("sipariş no döndü", body.get("order_id") == 1)
check(f"bağlayıcı fiyat doğru ({expected}₺)", body.get("price") == expected, f"({body.get('price')})")
check("durum: new", body.get("status") == "new")

# ---- 3. Fiyat manipülasyonu → manual_review ----
r = client.post("/api/order", data={**FORM_OK, "client_price": "1"},  # sahte düşük fiyat
                files={"file": ("kup.stl", cube_stl(50), "application/octet-stream")})
check("manipüle fiyat yine kabul ama", r.status_code == 200)
check("durum: manual_review", r.json().get("status") == "manual_review")
check("sunucu fiyatı bağlayıcı", r.json().get("price") == calc_price(125.0, "pla", 0.30).price,
      f"({r.json().get('price')})")

# ---- 4. Onay kutusu eksik → red ----
r = client.post("/api/order", data={**FORM_OK, "kvkk": "false"},
                files={"file": ("kup.stl", cube_stl(), "application/octet-stream")})
check("KVKK'sız sipariş reddedildi (400)", r.status_code == 400)

# ---- 5. Geçersiz girişler ----
r = client.post("/api/order", data={**FORM_OK, "email": "gecersiz"},
                files={"file": ("kup.stl", cube_stl(), "application/octet-stream")})
check("geçersiz e-posta reddedildi", r.status_code == 400)

r = client.post("/api/order", data=FORM_OK,
                files={"file": ("virus.exe", b"MZ...", "application/octet-stream")})
check("yanlış uzantı reddedildi", r.status_code == 400)

r = client.post("/api/order", data=FORM_OK,
                files={"file": ("bozuk.stl", b"bozukveri" * 3, "application/octet-stream")})
check("bozuk STL anlaşılır hatayla reddedildi", r.status_code == 400)

r = client.post("/api/order", data=FORM_OK,
                files={"file": ("buyuk.stl", b"\x00" * (3 * 1024 * 1024), "application/octet-stream")})
check("boyut sınırı aşımı reddedildi (413)", r.status_code == 413)

# ---- 6. Admin endpoint'leri ----
r = client.get("/api/admin/orders")
check("anahtarsız admin reddedildi (401)", r.status_code == 401)

r = client.get("/api/admin/orders", headers={"X-Admin-Key": "test-admin-key"})
check("admin sipariş listesi", r.status_code == 200 and len(r.json()) == 2)
check("KVKK onay damgası kayıtlı", "created_at" in r.json()[0])

r = client.put("/api/admin/config", headers={"X-Admin-Key": "test-admin-key"},
               json={"modules": {"viewer": False}})
check("admin config güncelleme", r.status_code == 200)
check("config değişikliği anında yansıdı", client.get("/api/config").json()["modules"]["viewer"] is False)

r = client.put("/api/admin/orders/1/status", headers={"X-Admin-Key": "test-admin-key"},
               json={"status": "production"})
check("sipariş durumu güncellendi", r.status_code == 200)

print(f"\nSonuç: {passed} geçti, {failed} kaldı")
sys.exit(1 if failed else 0)
