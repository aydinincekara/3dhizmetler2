"""
tests/test_panel.py — Panel bileşen testleri
Auth birim testleri + canlı Modül 3 backend'ine karşı API istemci testleri.
Çalıştırma (modul4 klasöründen, backend 8902'de çalışırken):
    python -m tests.test_panel
"""
from __future__ import annotations

import sys
import time

from api_client import AdminAPI, ApiError
from auth import AttemptGuard, hash_password, verify_password

passed = failed = 0


def check(name: str, cond: bool, info: str = ""):
    global passed, failed
    passed += cond
    failed += not cond
    print(f"{'✓' if cond else '✗'} {name} {info}")


# ---------------- Auth birim testleri ----------------
h = hash_password("GizliParola123")
check("hash formatı doğru", h.startswith("pbkdf2$260000$"))
check("doğru parola kabul", verify_password("GizliParola123", h))
check("yanlış parola red", not verify_password("yanlis", h))
check("bozuk hash çökmez", not verify_password("x", "bozukveri"))
check("aynı parola farklı hash (salt)", hash_password("a") != hash_password("a"))

g = AttemptGuard()
for _ in range(5):
    g.register_failure()
check("5 hata sonrası kilit", g.is_locked() > 290)
g.reset()
check("reset kilidi açar", g.is_locked() == 0)

# ---------------- API istemci testleri (canlı backend) ----------------
api = AdminAPI("http://localhost:8902", "panel-test-key")

check("health", api.health()["status"] == "ok")

cfg = api.get_config()
check("config çekildi", "modules" in cfg and "pricing" in cfg)

# Modül kapat → anında yansımalı
mods = cfg["modules"]
mods["gallery"] = False
api.update_config(modules=mods)
check("modül değişikliği anında yansıdı", api.get_config()["modules"]["gallery"] is False)
mods["gallery"] = True
api.update_config(modules=mods)

# Fiyat güncelle → yansımalı
pr = cfg["pricing"]
pr["materials"]["pla"]["pricePerGram"] = 7.77
api.update_config(pricing=pr)
check("fiyat değişikliği anında yansıdı",
      api.get_config()["pricing"]["materials"]["pla"]["pricePerGram"] == 7.77)

# Siparişler (backend testlerinden kalan kayıtlar olmayabilir — boş liste de geçerli)
orders = api.list_orders()
check("sipariş listesi alındı", isinstance(orders, list))

# Yanlış anahtar → anlaşılır hata
bad = AdminAPI("http://localhost:8902", "yanlis-anahtar")
try:
    bad.list_orders()
    check("yanlış anahtar reddedildi", False)
except ApiError as exc:
    check("yanlış anahtar reddedildi", "ADMIN_KEY" in str(exc))

# Kapalı sunucu → kullanıcı dostu mesaj
dead = AdminAPI("http://localhost:9999", "x", timeout=2)
try:
    dead.health()
    check("kapalı sunucu hatası", False)
except ApiError as exc:
    check("kapalı sunucu hatası kullanıcı dostu", "bağlanılamadı" in str(exc))

print(f"\nSonuç: {passed} geçti, {failed} kaldı")
sys.exit(1 if failed else 0)
