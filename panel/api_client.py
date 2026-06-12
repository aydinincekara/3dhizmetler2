"""
api_client.py — Backend admin API istemcisi

Panel, veritabanına DOĞRUDAN dokunmaz; her şeyi Modül 3'ün admin
endpoint'leri üzerinden yapar (X-Admin-Key başlığı ile). Böylece
panel ile site her zaman aynı doğruluk kaynağını kullanır ve panel
ayrı bir makinede de çalışabilir.
"""
from __future__ import annotations

import httpx


class ApiError(RuntimeError):
    """Kullanıcıya gösterilebilir API hatası."""


class AdminAPI:
    def __init__(self, base_url: str, admin_key: str, timeout: float = 15.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.headers = {"X-Admin-Key": admin_key}
        self.timeout = timeout

    # ---------------------------------------------------------- yardımcı

    def _request(self, method: str, path: str, **kwargs):
        try:
            r = httpx.request(
                method, f"{self.base_url}{path}",
                headers=self.headers, timeout=self.timeout, **kwargs,
            )
        except httpx.ConnectError as exc:
            raise ApiError(
                "API'ye bağlanılamadı. Sunucu kapalı veya adres yanlış olabilir. "
                "(Ücretsiz hosting kullanıyorsanız sunucu uykudan uyanıyor olabilir; "
                "15-30 sn sonra tekrar deneyin.)"
            ) from exc
        except httpx.TimeoutException as exc:
            raise ApiError("API zaman aşımına uğradı; tekrar deneyin.") from exc

        if r.status_code == 401:
            raise ApiError("Yetkisiz: ADMIN_KEY hatalı. .env dosyanızı kontrol edin.")
        if r.status_code >= 400:
            detail = ""
            try:
                detail = r.json().get("detail", "")
            except Exception:  # noqa: BLE001
                pass
            raise ApiError(f"API hatası ({r.status_code}): {detail or r.text[:200]}")
        return r.json()

    # ---------------------------------------------------------- uçlar

    def health(self) -> dict:
        return self._request("GET", "/api/health")

    def get_config(self) -> dict:
        return self._request("GET", "/api/config")

    def update_config(self, modules: dict | None = None, pricing: dict | None = None) -> dict:
        payload: dict = {}
        if modules is not None:
            payload["modules"] = modules
        if pricing is not None:
            payload["pricing"] = pricing
        return self._request("PUT", "/api/admin/config", json=payload)

    def list_orders(self, limit: int = 200) -> list[dict]:
        return self._request("GET", f"/api/admin/orders?limit={limit}")

    def update_order_status(self, order_id: int, status: str) -> dict:
        return self._request(
            "PUT", f"/api/admin/orders/{order_id}/status", json={"status": status}
        )
