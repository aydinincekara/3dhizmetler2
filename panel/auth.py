"""
auth.py — Panel parola güvenliği

Parolalar asla düz metin saklanmaz. PBKDF2-HMAC-SHA256 (260.000 tur)
ile hash'lenir; karşılaştırma sabit zamanlıdır (timing attack koruması).

Hash üretmek için: python generate_password.py
Çıkan değer .env dosyasında PANEL_PASSWORD_HASH olarak saklanır.

Not: Proje talimatında streamlit-authenticator önerilmişti; bu modül
aynı işi tek dosyada, sürüm kırılmalarına kapalı ve ek bağımlılıksız
yapar (gerekçe README'de). Deneme kısıtlama (5 hata → 5 dk bekleme)
dahildir.
"""
from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import time

ITERATIONS = 260_000
MAX_ATTEMPTS = 5
LOCKOUT_SECONDS = 300


def hash_password(password: str) -> str:
    """Yeni parola için saklanabilir hash üretir."""
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode(), bytes.fromhex(salt), ITERATIONS
    ).hex()
    return f"pbkdf2${ITERATIONS}${salt}${digest}"


def verify_password(password: str, stored: str) -> bool:
    """Girilen parolayı saklanan hash ile sabit zamanlı karşılaştırır."""
    try:
        scheme, iterations, salt, digest = stored.split("$")
        if scheme != "pbkdf2":
            return False
        candidate = hashlib.pbkdf2_hmac(
            "sha256", password.encode(), bytes.fromhex(salt), int(iterations)
        ).hex()
        return hmac.compare_digest(candidate, digest)
    except (ValueError, AttributeError):
        return False


class AttemptGuard:
    """Oturum bazlı kaba kuvvet koruması (5 hatalı deneme → 5 dk kilit)."""

    def __init__(self) -> None:
        self.failures = 0
        self.locked_until = 0.0

    def is_locked(self) -> float:
        """Kilitliyse kalan saniyeyi, değilse 0 döndürür."""
        remaining = self.locked_until - time.time()
        return max(0.0, remaining)

    def register_failure(self) -> None:
        self.failures += 1
        if self.failures >= MAX_ATTEMPTS:
            self.locked_until = time.time() + LOCKOUT_SECONDS
            self.failures = 0

    def reset(self) -> None:
        self.failures = 0
        self.locked_until = 0.0


def get_stored_hash() -> str:
    return os.getenv("PANEL_PASSWORD_HASH", "")
