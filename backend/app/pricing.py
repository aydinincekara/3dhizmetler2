"""
pricing.py — Bağlayıcı fiyat hesabı (sunucu tarafı)

Frontend'deki js/pricing.js ile aynı formülleri kullanır.
Parametreler veritabanındaki ayarlardan gelir; panelden (Modül 4)
güncellenebilir. Buradaki DEFAULT_PRICING yalnızca ilk kurulum
değerleridir.
"""
from __future__ import annotations

from dataclasses import dataclass

DEFAULT_PRICING: dict = {
    "currency": "₺",
    "minPriceTL": 150,
    "shellFactor": 0.25,
    "materials": {
        "pla":   {"label": "PLA",    "type": "fdm",   "density": 1.24, "pricePerGram": 4.0},
        "abs":   {"label": "ABS",    "type": "fdm",   "density": 1.04, "pricePerGram": 4.5},
        "petg":  {"label": "PETG",   "type": "fdm",   "density": 1.27, "pricePerGram": 5.0},
        "resin": {"label": "Reçine", "type": "resin", "pricePerMl": 9.0, "supportPct": 0.20},
    },
    "infillOptions": [0.15, 0.30, 0.50, 1.00],
}

# Müşteri tarayıcısındaki tahmin ile sunucu hesabı arasındaki
# kabul edilebilir fark. Aşılırsa sipariş "manuel inceleme"ye düşer.
PRICE_TOLERANCE = 0.05  # %5


class PricingError(ValueError):
    """Kullanıcıya gösterilebilir fiyatlandırma hatası."""


@dataclass
class PriceResult:
    price: float
    detail: str
    below_min: bool


def calc_price(volume_cm3: float, material: str, infill: float, pricing: dict | None = None) -> PriceResult:
    p = pricing or DEFAULT_PRICING
    materials = p.get("materials", {})
    if material not in materials:
        raise PricingError(f"Bilinmeyen malzeme: {material}")
    m = materials[material]

    if m.get("type") == "resin":
        ml = volume_cm3 * (1 + m.get("supportPct", 0))  # 1 cm³ = 1 ml
        raw = ml * m["pricePerMl"]
        detail = f"{ml:.1f} ml (destek dahil) × {m['pricePerMl']}/ml"
    else:
        if not (0 < infill <= 1):
            raise PricingError("Doluluk oranı 0-1 aralığında olmalıdır.")
        shell = p.get("shellFactor", 0.25)
        eff = min(1.0, shell + (1 - shell) * infill)
        grams = volume_cm3 * m["density"] * eff
        raw = grams * m["pricePerGram"]
        detail = f"≈ {grams:.0f} g ({m['label']}, %{infill*100:.0f} doluluk) × {m['pricePerGram']}/g"

    min_price = p.get("minPriceTL", 0)
    return PriceResult(
        price=max(raw, min_price),
        detail=detail,
        below_min=raw < min_price,
    )


def within_tolerance(server_price: float, client_price: float | None) -> bool:
    """Müşterinin gönderdiği tahmin sunucu hesabıyla uyumlu mu?"""
    if client_price is None or server_price <= 0:
        return True  # tahmin gönderilmediyse sunucu fiyatı geçerlidir
    return abs(server_price - client_price) / server_price <= PRICE_TOLERANCE
