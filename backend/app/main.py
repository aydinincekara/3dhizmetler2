"""
main.py — 3dhizmetler Backend API (Modül 3)

Endpoint'ler:
  GET  /api/health        Sağlık kontrolü (uptime izleme için)
  GET  /api/config        Modül + fiyat ayarları (frontend açılışta çeker)
  POST /api/order         Sipariş: dosya + form + onaylar (rate limitli)
  PUT  /api/admin/config  Ayar güncelleme (X-Admin-Key ile — Modül 4 kullanır)
  GET  /api/admin/orders  Sipariş listesi (X-Admin-Key ile)

Güvenlik:
  - CORS: yalnızca ALLOWED_ORIGINS'taki alan adları
  - Rate limit: /api/order için IP başına 10/saat
  - Dosya: yalnızca .stl/.obj, MAX_UPLOAD_MB sınırı, içerik doğrulaması
  - Onay kutuları sunucuda da zorunlu (KVKK + fikri mülkiyet)
  - Bağlayıcı fiyat sunucuda hesaplanır; tarayıcı tahmini %5'ten fazla
    saparsa sipariş 'manual_review' durumuna düşer.
"""
from __future__ import annotations

import logging
import os
import re
import secrets
import time

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from . import geometry, pricing
from .database import Order, SessionLocal, get_setting, init_db, set_setting, utcnow
from .services.integrations import notify_new_order, upload_to_drive

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("api")

MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "100"))
UPLOAD_DIR = os.getenv("UPLOAD_DIR", "data/uploads")
ADMIN_KEY = os.getenv("ADMIN_KEY", "")
ALLOWED_ORIGINS = [o.strip() for o in os.getenv("ALLOWED_ORIGINS", "*").split(",")]

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_RE = re.compile(r"^[0-9+\s()\-]{10,}$")

limiter = Limiter(key_func=get_remote_address)
app = FastAPI(title="3dhizmetler API", version="1.0.0", docs_url=None, redoc_url=None)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_methods=["GET", "POST", "PUT"],
    allow_headers=["*"],
)


@app.on_event("startup")
def _startup() -> None:
    init_db()
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    if not ADMIN_KEY:
        log.warning("ADMIN_KEY tanımlı değil — admin endpoint'leri devre dışı.")


# ---------------------------------------------------------------- Genel

@app.get("/api/health")
def health():
    return {"status": "ok", "time": utcnow().isoformat()}


@app.get("/api/config")
def get_config():
    """Frontend açılışta bu ayarları çeker; panel değişiklikleri anında yansır."""
    return {
        "modules": get_setting("modules", {}),
        "pricing": get_setting("pricing", pricing.DEFAULT_PRICING),
    }


# ---------------------------------------------------------------- Sipariş

@app.post("/api/order")
@limiter.limit("10/hour")
async def create_order(
    request: Request,
    name: str = Form(...),
    phone: str = Form(...),
    email: str = Form(...),
    note: str = Form(""),
    material: str = Form(...),
    infill: float = Form(0.30),
    client_price: float | None = Form(None),
    kvkk: str = Form(...),
    ip_consent: str = Form(...),
    turnstile_token: str = Form(""),
    file: UploadFile = File(...),
):
    # --- Onaylar (sunucu tarafı zorunlu kontrol) ---
    if kvkk != "true" or ip_consent != "true":
        raise HTTPException(400, "KVKK ve fikri mülkiyet onayları zorunludur.")

    # --- Girdi doğrulama ---
    name = name.strip()
    if not (2 <= len(name) <= 120):
        raise HTTPException(400, "Geçerli bir ad soyad girin.")
    if not EMAIL_RE.match(email.strip()):
        raise HTTPException(400, "Geçerli bir e-posta adresi girin.")
    if not PHONE_RE.match(phone.strip()):
        raise HTTPException(400, "Geçerli bir telefon numarası girin.")

    # --- Bot koruması (Cloudflare Turnstile — anahtar tanımlıysa) ---
    await verify_turnstile(turnstile_token, get_remote_address(request))

    # --- Dosya doğrulama ---
    ext = (file.filename or "").lower().rsplit(".", 1)[-1]
    if ext not in ("stl", "obj"):
        raise HTTPException(400, "Yalnızca .stl ve .obj dosyaları kabul edilir.")

    data = await read_limited(file, MAX_UPLOAD_MB * 1024 * 1024)

    # --- Sunucu tarafı geometri + BAĞLAYICI fiyat ---
    try:
        analysis = geometry.analyze(data, ext)
    except geometry.GeometryError as exc:
        raise HTTPException(400, str(exc)) from None

    active_pricing = get_setting("pricing", pricing.DEFAULT_PRICING)
    try:
        result = pricing.calc_price(analysis.volume_cm3, material, infill, active_pricing)
    except pricing.PricingError as exc:
        raise HTTPException(400, str(exc)) from None

    status = "new" if pricing.within_tolerance(result.price, client_price) else "manual_review"

    # --- Dosyayı kaydet ---
    safe_name = re.sub(r"[^A-Za-z0-9._-]", "_", file.filename or f"model.{ext}")
    stored = f"{int(time.time())}_{secrets.token_hex(4)}_{safe_name}"
    path = os.path.join(UPLOAD_DIR, stored)
    with open(path, "wb") as f:
        f.write(data)

    # --- Veritabanına yaz ---
    now = utcnow()
    with SessionLocal() as db:
        order = Order(
            name=name, phone=phone.strip(), email=email.strip(), note=note.strip()[:2000],
            file_name=file.filename, file_path=path,
            volume_cm3=round(analysis.volume_cm3, 3),
            bbox_mm="×".join(f"{v:.1f}" for v in analysis.bbox_mm),
            material=material, infill=infill if active_pricing["materials"][material]["type"] == "fdm" else 0,
            client_price=client_price, server_price=round(result.price, 2),
            price_detail=result.detail, status=status,
            kvkk_accepted_at=now, ip_accepted_at=now,
            client_ip=get_remote_address(request),
        )
        db.add(order)
        db.commit()
        db.refresh(order)

        # --- Entegrasyonlar (hata olsa bile sipariş kayıtlıdır) ---
        drive_link = upload_to_drive(path, customer=name, project=file.filename.rsplit(".", 1)[0])
        if drive_link:
            order.drive_link = drive_link
            db.commit()
        notify_new_order(order, drive_link)

        return {
            "order_id": order.id,
            "price": order.server_price,
            "price_detail": order.price_detail,
            "status": order.status,
            "message": (
                f"Siparişiniz alındı. Sipariş numaranız: #{order.id}. "
                "En kısa sürede sizinle iletişime geçeceğiz."
                + (" Fiyat teyidi sonrası bilgilendirileceksiniz." if status == "manual_review" else "")
            ),
        }


async def read_limited(file: UploadFile, limit: int) -> bytes:
    """Dosyayı parça parça okur; sınır aşılırsa belleği şişirmeden reddeder."""
    chunks, total = [], 0
    while chunk := await file.read(1024 * 1024):
        total += len(chunk)
        if total > limit:
            raise HTTPException(413, f"Dosya boyutu {limit // (1024*1024)} MB sınırını aşıyor.")
        chunks.append(chunk)
    if total == 0:
        raise HTTPException(400, "Boş dosya gönderilemez.")
    return b"".join(chunks)


async def verify_turnstile(token: str, ip: str) -> None:
    """Cloudflare Turnstile doğrulaması — TURNSTILE_SECRET tanımlıysa zorunlu."""
    secret = os.getenv("TURNSTILE_SECRET", "")
    if not secret:
        return  # geliştirme/kapalı mod
    import httpx

    try:
        r = httpx.post(
            "https://challenges.cloudflare.com/turnstile/v0/siteverify",
            data={"secret": secret, "response": token, "remoteip": ip},
            timeout=10,
        )
        if not r.json().get("success"):
            raise HTTPException(400, "Bot doğrulaması başarısız. Lütfen sayfayı yenileyip tekrar deneyin.")
    except HTTPException:
        raise
    except Exception:  # noqa: BLE001 — Turnstile erişilemezse siparişi engelleme
        log.warning("Turnstile servisine ulaşılamadı; istek doğrulamasız kabul edildi.")


# ---------------------------------------------------------------- Admin (Modül 4 kullanır)

def require_admin(x_admin_key: str = Header("")):
    if not ADMIN_KEY or not secrets.compare_digest(x_admin_key, ADMIN_KEY):
        raise HTTPException(401, "Yetkisiz erişim.")


@app.put("/api/admin/config", dependencies=[Depends(require_admin)])
def update_config(payload: dict):
    if "modules" in payload:
        set_setting("modules", payload["modules"])
    if "pricing" in payload:
        set_setting("pricing", payload["pricing"])
    return {"ok": True}


@app.get("/api/admin/orders", dependencies=[Depends(require_admin)])
def list_orders(limit: int = 100):
    with SessionLocal() as db:
        rows = db.query(Order).order_by(Order.id.desc()).limit(min(limit, 500)).all()
        return [
            {
                "id": o.id, "created_at": o.created_at.isoformat(),
                "name": o.name, "phone": o.phone, "email": o.email,
                "file_name": o.file_name, "volume_cm3": o.volume_cm3,
                "bbox_mm": o.bbox_mm, "material": o.material, "infill": o.infill,
                "client_price": o.client_price, "server_price": o.server_price,
                "status": o.status, "drive_link": o.drive_link, "note": o.note,
            }
            for o in rows
        ]


@app.put("/api/admin/orders/{order_id}/status", dependencies=[Depends(require_admin)])
def update_order_status(order_id: int, payload: dict):
    new_status = payload.get("status", "")
    if new_status not in ("new", "manual_review", "approved", "production", "done", "cancelled"):
        raise HTTPException(400, "Geçersiz durum.")
    with SessionLocal() as db:
        order = db.get(Order, order_id)
        if not order:
            raise HTTPException(404, "Sipariş bulunamadı.")
        order.status = new_status
        db.commit()
    return {"ok": True}
