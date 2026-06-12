"""
database.py — SQLite + SQLAlchemy

Tablolar:
  orders   — sipariş kayıtları (onay damgaları dahil, KVKK gereği)
  settings — tek satırlık JSON ayar deposu (modüller + fiyatlandırma)
             Streamlit paneli (Modül 4) bu tabloyu günceller;
             /api/config bu tablodan okur → site anlık güncellenir.

PostgreSQL'e geçiş: DATABASE_URL ortam değişkenini değiştirmek yeterlidir.
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone

from sqlalchemy import JSON, Column, DateTime, Float, Integer, String, Text, create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./data/3dhizmetler.db")

connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=connect_args)
SessionLocal = sessionmaker(bind=engine, autoflush=False)
Base = declarative_base()


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Order(Base):
    __tablename__ = "orders"

    id = Column(Integer, primary_key=True)
    created_at = Column(DateTime, default=utcnow, nullable=False)

    # Müşteri
    name = Column(String(120), nullable=False)
    phone = Column(String(40), nullable=False)
    email = Column(String(120), nullable=False)
    note = Column(Text, default="")

    # Model + fiyat
    file_name = Column(String(255), nullable=False)
    file_path = Column(String(500), default="")
    volume_cm3 = Column(Float, nullable=False)
    bbox_mm = Column(String(80), default="")
    material = Column(String(20), nullable=False)
    infill = Column(Float, default=0.0)
    client_price = Column(Float, nullable=True)   # tarayıcıdaki tahmin
    server_price = Column(Float, nullable=False)  # BAĞLAYICI fiyat
    price_detail = Column(String(255), default="")

    # Durum: new / manual_review / approved / production / done / cancelled
    status = Column(String(20), default="new", nullable=False)

    # Entegrasyon
    drive_link = Column(String(500), default="")

    # KVKK — onay kanıtları
    kvkk_accepted_at = Column(DateTime, nullable=False)
    ip_accepted_at = Column(DateTime, nullable=False)
    client_ip = Column(String(64), default="")


class Settings(Base):
    __tablename__ = "settings"

    key = Column(String(50), primary_key=True)
    value = Column(JSON, nullable=False)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)


DEFAULT_MODULES = {
    "services": True, "servicePrint": True, "serviceScan": True,
    "serviceDraw": True, "viewer": True, "pricing": True,
    "gallery": True, "partners": True,
}


def init_db() -> None:
    os.makedirs("data", exist_ok=True)
    Base.metadata.create_all(engine)
    # İlk kurulumda varsayılan ayarları yaz
    from .pricing import DEFAULT_PRICING

    with SessionLocal() as db:
        if db.get(Settings, "modules") is None:
            db.add(Settings(key="modules", value=DEFAULT_MODULES))
        if db.get(Settings, "pricing") is None:
            db.add(Settings(key="pricing", value=DEFAULT_PRICING))
        db.commit()


def get_setting(key: str, default=None):
    with SessionLocal() as db:
        row = db.get(Settings, key)
        return row.value if row else default


def set_setting(key: str, value) -> None:
    with SessionLocal() as db:
        row = db.get(Settings, key)
        if row:
            row.value = value
        else:
            db.add(Settings(key=key, value=value))
        db.commit()
