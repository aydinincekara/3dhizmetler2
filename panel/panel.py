"""
panel.py — 3dhizmetler Yönetici Paneli (Modül 4)

Çalıştırma:
    streamlit run panel.py

Gerekli .env değerleri: API_BASE_URL, ADMIN_KEY, PANEL_PASSWORD_HASH
(.env.example'a bakın; parola hash'i için: python generate_password.py)
"""
from __future__ import annotations

import os

import pandas as pd
import streamlit as st

# .env yükle (python-dotenv varsa; yoksa ortam değişkenleri kullanılır)
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from api_client import AdminAPI, ApiError
from auth import AttemptGuard, get_stored_hash, verify_password

st.set_page_config(page_title="3dhizmetler Panel", page_icon="🛠", layout="wide")

STATUS_LABELS = {
    "new": "🆕 Yeni",
    "manual_review": "⚠️ Manuel İnceleme",
    "approved": "✅ Onaylandı",
    "production": "🖨 Üretimde",
    "done": "📦 Tamamlandı",
    "cancelled": "❌ İptal",
}


# ================================================================ Giriş

def login_gate() -> bool:
    if st.session_state.get("authed"):
        return True

    if "guard" not in st.session_state:
        st.session_state.guard = AttemptGuard()
    guard: AttemptGuard = st.session_state.guard

    st.title("🛠 3dhizmetler Yönetici Paneli")

    stored = get_stored_hash()
    if not stored:
        st.error(
            "PANEL_PASSWORD_HASH tanımlı değil. Önce `python generate_password.py` "
            "çalıştırıp çıkan satırı .env dosyanıza ekleyin."
        )
        return False

    locked = guard.is_locked()
    if locked > 0:
        st.warning(f"Çok fazla hatalı deneme. {int(locked)} saniye sonra tekrar deneyin.")
        return False

    with st.form("login"):
        pw = st.text_input("Parola", type="password")
        if st.form_submit_button("Giriş", use_container_width=True):
            if verify_password(pw, stored):
                guard.reset()
                st.session_state.authed = True
                st.rerun()
            else:
                guard.register_failure()
                st.error("Hatalı parola.")
    return False


# ================================================================ API

@st.cache_resource
def get_api() -> AdminAPI:
    return AdminAPI(
        base_url=os.getenv("API_BASE_URL", "http://localhost:8000"),
        admin_key=os.getenv("ADMIN_KEY", ""),
    )


# ================================================================ Sayfalar

def page_orders(api: AdminAPI) -> None:
    st.header("📦 Siparişler")

    try:
        orders = api.list_orders()
    except ApiError as exc:
        st.error(str(exc))
        return

    if not orders:
        st.info("Henüz sipariş yok.")
        return

    df = pd.DataFrame(orders)
    df["durum"] = df["status"].map(STATUS_LABELS)

    # Özet kartları
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Toplam", len(df))
    c2.metric("Yeni", int((df.status == "new").sum()))
    c3.metric("Manuel İnceleme", int((df.status == "manual_review").sum()))
    c4.metric("Üretimde", int((df.status == "production").sum()))

    # Filtre + tablo
    sel_status = st.multiselect(
        "Durum filtresi", options=list(STATUS_LABELS), default=[],
        format_func=lambda s: STATUS_LABELS[s],
    )
    view = df if not sel_status else df[df.status.isin(sel_status)]

    st.dataframe(
        view[["id", "created_at", "name", "phone", "file_name",
              "volume_cm3", "material", "server_price", "durum"]],
        use_container_width=True, hide_index=True,
        column_config={
            "id": "No", "created_at": "Tarih", "name": "Müşteri",
            "phone": "Telefon", "file_name": "Dosya",
            "volume_cm3": st.column_config.NumberColumn("Hacim (cm³)", format="%.1f"),
            "material": "Malzeme",
            "server_price": st.column_config.NumberColumn("Fiyat (₺)", format="%.0f"),
        },
    )

    # Sipariş detayı + durum güncelleme
    st.subheader("Sipariş Detayı")
    order_id = st.selectbox(
        "Sipariş seçin",
        options=view["id"].tolist(),
        format_func=lambda i: f"#{i} — {df.loc[df.id == i, 'name'].iloc[0]}",
    )
    if order_id is None:
        return
    o = df.loc[df.id == order_id].iloc[0]

    left, right = st.columns(2)
    with left:
        st.markdown(
            f"**Müşteri:** {o['name']}  \n"
            f"**Telefon:** {o['phone']} &nbsp; [WhatsApp aç](https://wa.me/{str(o['phone']).lstrip('0+').replace(' ', '')})  \n"
            f"**E-posta:** {o['email']}  \n"
            f"**Not:** {o['note'] or '—'}"
        )
    with right:
        client_p = f"{o['client_price']:.0f} ₺" if pd.notna(o["client_price"]) else "—"
        st.markdown(
            f"**Dosya:** {o['file_name']} ({o['volume_cm3']:.1f} cm³, {o['bbox_mm']} mm)  \n"
            f"**Malzeme:** {o['material']}" + (f" / %{o['infill']*100:.0f}" if o["infill"] else "") + "  \n"
            f"**Bağlayıcı fiyat:** {o['server_price']:.0f} ₺ (müşteri tahmini: {client_p})  \n"
            f"**Drive:** " + (f"[Klasörü aç]({o['drive_link']})" if o["drive_link"] else "yüklenmedi (sunucuda)")
        )

    new_status = st.selectbox(
        "Durumu değiştir", options=list(STATUS_LABELS),
        index=list(STATUS_LABELS).index(o["status"]),
        format_func=lambda s: STATUS_LABELS[s],
    )
    if st.button("Durumu Kaydet", type="primary"):
        try:
            api.update_order_status(int(order_id), new_status)
            st.success(f"Sipariş #{order_id} → {STATUS_LABELS[new_status]}")
            st.rerun()
        except ApiError as exc:
            st.error(str(exc))


def page_pricing(api: AdminAPI) -> None:
    st.header("💰 Fiyatlandırma")
    st.caption("Kaydettiğiniz anda sitedeki hesaplayıcıya yansır — deploy beklemez.")

    try:
        pricing = api.get_config()["pricing"]
    except ApiError as exc:
        st.error(str(exc))
        return

    with st.form("pricing"):
        c1, c2 = st.columns(2)
        pricing["minPriceTL"] = c1.number_input(
            "Minimum sipariş tutarı (₺)", min_value=0.0, value=float(pricing.get("minPriceTL", 150)), step=10.0
        )
        pricing["shellFactor"] = c2.number_input(
            "FDM kabuk payı (0-1)", min_value=0.0, max_value=1.0,
            value=float(pricing.get("shellFactor", 0.25)), step=0.05,
            help="Doluluk %0 olsa bile harcanan duvar/kabuk malzemesi oranı",
        )

        st.subheader("Malzemeler")
        for key, m in pricing["materials"].items():
            st.markdown(f"**{m.get('label', key)}**")
            cols = st.columns(3)
            if m.get("type") == "resin":
                m["pricePerMl"] = cols[0].number_input(
                    "₺ / ml", min_value=0.0, value=float(m.get("pricePerMl", 9.0)),
                    step=0.5, key=f"{key}_ml",
                )
                m["supportPct"] = cols[1].number_input(
                    "Destek payı (0-1)", min_value=0.0, max_value=1.0,
                    value=float(m.get("supportPct", 0.2)), step=0.05, key=f"{key}_sup",
                )
            else:
                m["pricePerGram"] = cols[0].number_input(
                    "₺ / gram", min_value=0.0, value=float(m.get("pricePerGram", 4.0)),
                    step=0.25, key=f"{key}_g",
                )
                m["density"] = cols[1].number_input(
                    "Yoğunluk (g/cm³)", min_value=0.1, value=float(m.get("density", 1.24)),
                    step=0.01, key=f"{key}_d",
                )

        if st.form_submit_button("💾 Fiyatları Kaydet", type="primary", use_container_width=True):
            try:
                api.update_config(pricing=pricing)
                st.success("Fiyatlar güncellendi — sitede anında geçerli.")
            except ApiError as exc:
                st.error(str(exc))


def page_modules(api: AdminAPI) -> None:
    st.header("🧩 Site Modülleri")
    st.caption("Kapattığınız bölüm sitede (menüsüyle birlikte) anında gizlenir; tasarım bozulmaz.")

    try:
        modules = api.get_config()["modules"]
    except ApiError as exc:
        st.error(str(exc))
        return

    LABELS = {
        "services": "Hizmetler bölümü (tamamı)",
        "servicePrint": "— 3D Baskı kartı",
        "serviceScan": "— 3D Tarama kartı",
        "serviceDraw": "— Teknik Çizim kartı",
        "viewer": "3D Görüntüleyici",
        "pricing": "Fiyatlandırma",
        "gallery": "Galeri",
        "partners": "İş Ortakları",
    }

    with st.form("modules"):
        for key in LABELS:
            modules[key] = st.toggle(LABELS[key], value=bool(modules.get(key, True)), key=f"mod_{key}")
        if st.form_submit_button("💾 Modülleri Kaydet", type="primary", use_container_width=True):
            try:
                api.update_config(modules=modules)
                st.success("Modül ayarları güncellendi — sitede anında geçerli.")
            except ApiError as exc:
                st.error(str(exc))


# ================================================================ Ana akış

def main() -> None:
    if not login_gate():
        return

    api = get_api()

    with st.sidebar:
        st.title("🛠 3dhizmetler")
        page = st.radio("Sayfa", ["📦 Siparişler", "💰 Fiyatlandırma", "🧩 Modüller"])
        st.divider()
        try:
            api.health()
            st.success("API bağlı", icon="🟢")
        except ApiError:
            st.error("API erişilemiyor", icon="🔴")
        if st.button("Çıkış yap"):
            st.session_state.authed = False
            st.rerun()

    if page.startswith("📦"):
        page_orders(api)
    elif page.startswith("💰"):
        page_pricing(api)
    else:
        page_modules(api)


main()
