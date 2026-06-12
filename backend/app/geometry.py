"""
geometry.py — STL/OBJ ayrıştırma ve hacim hesabı (sunucu tarafı)

Frontend'deki js/geometry.js ile AYNI algoritmaları kullanır.
Amaç: müşterinin tarayıcıda gördüğü tahmini fiyatın, sunucuda
bağımsız olarak yeniden hesaplanıp doğrulanması (manipülasyona
karşı bağlayıcı fiyat).

Birim varsayımı: model dosyaları milimetre (mm) cinsindendir.
"""
from __future__ import annotations

import re
import struct
from dataclasses import dataclass


class GeometryError(ValueError):
    """Kullanıcıya gösterilebilir, anlaşılır geometri hatası."""


@dataclass
class ModelAnalysis:
    volume_mm3: float
    bbox_mm: tuple[float, float, float]
    triangles: int

    @property
    def volume_cm3(self) -> float:
        return self.volume_mm3 / 1000.0


# ---------------------------------------------------------------- STL

def _is_ascii_stl(data: bytes) -> bool:
    head = data[:512].decode("utf-8", errors="ignore").lower()
    return head.lstrip().startswith("solid") and "facet" in head


def _parse_binary_stl(data: bytes) -> list[float]:
    if len(data) < 84:
        raise GeometryError("Geçersiz STL: dosya çok kısa.")
    (tri_count,) = struct.unpack_from("<I", data, 80)
    expected = 84 + tri_count * 50
    if len(data) < expected:
        raise GeometryError("Geçersiz STL: üçgen sayısı dosya boyutuyla uyuşmuyor.")
    positions: list[float] = []
    for i in range(tri_count):
        base = 84 + i * 50 + 12  # 12 bayt normal atlanır
        positions.extend(struct.unpack_from("<9f", data, base))
    return positions


_VERTEX_RE = re.compile(
    rb"vertex\s+([-+0-9.eE]+)\s+([-+0-9.eE]+)\s+([-+0-9.eE]+)"
)


def _parse_ascii_stl(data: bytes) -> list[float]:
    positions: list[float] = []
    for m in _VERTEX_RE.finditer(data):
        positions.extend(float(g) for g in m.groups())
    if not positions or len(positions) % 9 != 0:
        raise GeometryError("Geçersiz ASCII STL: vertex verisi okunamadı.")
    return positions


def parse_stl(data: bytes) -> list[float]:
    return _parse_ascii_stl(data) if _is_ascii_stl(data) else _parse_binary_stl(data)


# ---------------------------------------------------------------- OBJ

def parse_obj(data: bytes) -> list[float]:
    text = data.decode("utf-8", errors="ignore")
    verts: list[tuple[float, float, float]] = []
    out: list[float] = []

    for line in text.splitlines():
        t = line.strip()
        if t.startswith("v "):
            parts = t.split()
            verts.append((float(parts[1]), float(parts[2]), float(parts[3])))
        elif t.startswith("f "):
            refs = []
            for tok in t.split()[1:]:
                idx = int(tok.split("/")[0])
                if idx < 0:
                    idx = len(verts) + idx + 1
                refs.append(idx - 1)
            for i in range(1, len(refs) - 1):
                for idx in (refs[0], refs[i], refs[i + 1]):
                    try:
                        p = verts[idx]
                    except IndexError:
                        raise GeometryError(
                            "Geçersiz OBJ: yüz, olmayan bir vertex'e başvuruyor."
                        ) from None
                    out.extend(p)
    if not out:
        raise GeometryError("Geçersiz OBJ: üçgen verisi bulunamadı.")
    return out


# ---------------------------------------------------------------- Analiz

def analyze(data: bytes, ext: str) -> ModelAnalysis:
    """Dosya baytlarını ayrıştırıp hacim/bbox/üçgen analizini döndürür."""
    ext = ext.lower().lstrip(".")
    if ext == "stl":
        positions = parse_stl(data)
    elif ext == "obj":
        positions = parse_obj(data)
    else:
        raise GeometryError("Yalnızca .stl ve .obj dosyaları desteklenir.")

    # İmzalı tetrahedron toplamı ile hacim
    vol = 0.0
    for i in range(0, len(positions), 9):
        ax, ay, az = positions[i], positions[i + 1], positions[i + 2]
        bx, by, bz = positions[i + 3], positions[i + 4], positions[i + 5]
        cx, cy, cz = positions[i + 6], positions[i + 7], positions[i + 8]
        vol += (
            ax * (by * cz - bz * cy)
            + ay * (bz * cx - bx * cz)
            + az * (bx * cy - by * cx)
        )
    volume = abs(vol) / 6.0

    xs = positions[0::3]
    ys = positions[1::3]
    zs = positions[2::3]
    bbox = (max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs))

    return ModelAnalysis(volume_mm3=volume, bbox_mm=bbox, triangles=len(positions) // 9)
