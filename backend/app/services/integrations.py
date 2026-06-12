"""
services/integrations.py — Google Drive, Telegram ve e-posta

Tasarım ilkesi: Bu entegrasyonların HİÇBİRİ sipariş akışını bloke etmez.
Kimlik bilgisi tanımlı değilse veya servis erişilemezse, sipariş yine
veritabanına kaydedilir; eksik adım log'lanır ve admin paneline yansır.

Ortam değişkenleri (.env):
  GDRIVE_CREDENTIALS_FILE  Servis hesabı JSON dosya yolu
  GDRIVE_PARENT_FOLDER_ID  Klasörlerin açılacağı ana klasör ID'si
  TELEGRAM_BOT_TOKEN       BotFather'dan alınan token
  TELEGRAM_CHAT_ID         Bildirim gönderilecek sohbet ID'si
  SMTP_HOST / SMTP_PORT / SMTP_USER / SMTP_PASS / NOTIFY_EMAIL
"""
from __future__ import annotations

import logging
import os
import smtplib
from datetime import datetime
from email.mime.text import MIMEText

import httpx

log = logging.getLogger("integrations")


# ---------------------------------------------------------------- Google Drive

def upload_to_drive(file_path: str, customer: str, project: str) -> str:
    """
    MusteriAdi_ProjeAdi_Tarih klasörü açıp dosyayı yükler.
    Başarılıysa klasör linkini, yapılandırılmamışsa "" döndürür.
    """
    creds_file = os.getenv("GDRIVE_CREDENTIALS_FILE", "")
    if not creds_file or not os.path.exists(creds_file):
        log.info("Google Drive yapılandırılmamış; dosya yerelde tutuluyor.")
        return ""

    try:
        from google.oauth2 import service_account
        from googleapiclient.discovery import build
        from googleapiclient.http import MediaFileUpload
    except ImportError:
        log.warning("google-api-python-client kurulu değil; Drive adımı atlandı.")
        return ""

    try:
        creds = service_account.Credentials.from_service_account_file(
            creds_file, scopes=["https://www.googleapis.com/auth/drive.file"]
        )
        drive = build("drive", "v3", credentials=creds)

        safe = lambda s: "".join(c for c in s if c.isalnum() or c in " -_")[:40].strip().replace(" ", "_")
        folder_name = f"{safe(customer)}_{safe(project)}_{datetime.now():%Y-%m-%d}"

        meta = {"name": folder_name, "mimeType": "application/vnd.google-apps.folder"}
        parent = os.getenv("GDRIVE_PARENT_FOLDER_ID", "")
        if parent:
            meta["parents"] = [parent]
        folder = drive.files().create(body=meta, fields="id, webViewLink").execute()

        media = MediaFileUpload(file_path, resumable=True)
        drive.files().create(
            body={"name": os.path.basename(file_path), "parents": [folder["id"]]},
            media_body=media,
            fields="id",
        ).execute()

        return folder.get("webViewLink", "")
    except Exception as exc:  # noqa: BLE001 — entegrasyon hatası akışı durdurmaz
        log.error("Drive yüklemesi başarısız: %s", exc)
        return ""


# ---------------------------------------------------------------- Telegram

def notify_telegram(text: str) -> bool:
    token = os.getenv("TELEGRAM_BOT_TOKEN", "")
    chat_id = os.getenv("TELEGRAM_CHAT_ID", "")
    if not token or not chat_id:
        log.info("Telegram yapılandırılmamış; bildirim atlandı.")
        return False
    try:
        r = httpx.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json={"chat_id": chat_id, "text": text, "parse_mode": "HTML"},
            timeout=10,
        )
        return r.status_code == 200
    except Exception as exc:  # noqa: BLE001
        log.error("Telegram bildirimi başarısız: %s", exc)
        return False


# ---------------------------------------------------------------- E-posta

def notify_email(subject: str, body: str) -> bool:
    host = os.getenv("SMTP_HOST", "")
    to = os.getenv("NOTIFY_EMAIL", "")
    if not host or not to:
        log.info("SMTP yapılandırılmamış; e-posta atlandı.")
        return False
    try:
        msg = MIMEText(body, "plain", "utf-8")
        msg["Subject"] = subject
        msg["From"] = os.getenv("SMTP_USER", "noreply@3dhizmetler")
        msg["To"] = to
        with smtplib.SMTP(host, int(os.getenv("SMTP_PORT", "587")), timeout=15) as s:
            s.starttls()
            user, pw = os.getenv("SMTP_USER", ""), os.getenv("SMTP_PASS", "")
            if user:
                s.login(user, pw)
            s.send_message(msg)
        return True
    except Exception as exc:  # noqa: BLE001
        log.error("E-posta bildirimi başarısız: %s", exc)
        return False


# ---------------------------------------------------------------- Birleşik bildirim

def notify_new_order(order, drive_link: str) -> None:
    text = (
        f"🧾 <b>Yeni Sipariş #{order.id}</b>\n"
        f"👤 {order.name} — {order.phone}\n"
        f"📧 {order.email}\n"
        f"📦 {order.file_name} ({order.volume_cm3:.1f} cm³)\n"
        f"🧱 {order.material}" + (f" / %{order.infill*100:.0f}" if order.infill else "") + "\n"
        f"💰 <b>{order.server_price:.0f} ₺</b> ({order.status})\n"
        + (f"📁 {drive_link}" if drive_link else "📁 Dosya sunucuda (Drive kapalı)")
    )
    notify_telegram(text)
    notify_email(
        subject=f"[3dhizmetler] Yeni Sipariş #{order.id} — {order.name}",
        body=text.replace("<b>", "").replace("</b>", ""),
    )
