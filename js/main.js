/* ============================================================
   main.js — Modül 1: sayfa başlatma
   - Config'i uygular
   - gallery.json ve partners.json manifestlerini okur
   - İletişim formunu doğrular (Modül 3'te API'ye bağlanacak)
   ============================================================ */

document.addEventListener("DOMContentLoaded", async () => {
  document.getElementById("year").textContent = new Date().getFullYear();

  const config = await loadConfig();
  applyConfig(config);

  if (config.modules.gallery !== false) loadGallery();
  if (config.modules.partners !== false) loadPartners();

  initContactForm();
});

/* ---------- Galeri (manifest: data/gallery.json) ---------- */
async function loadGallery() {
  const grid = document.getElementById("galleryGrid");
  try {
    const res = await fetch("data/gallery.json", { cache: "no-store" });
    const items = await res.json();
    if (!Array.isArray(items) || items.length === 0) {
      grid.closest("[data-module]").classList.add("is-off");
      return;
    }
    grid.innerHTML = items.map(it => `
      <figure class="gallery-item">
        <img src="gallery/${it.file}" alt="${escapeHtml(it.title || "Galeri görseli")}" loading="lazy">
        <figcaption>${escapeHtml(it.title || "")}</figcaption>
      </figure>`).join("");
  } catch {
    grid.closest("[data-module]").classList.add("is-off");
  }
}

/* ---------- İş ortakları (manifest: data/partners.json) ---------- */
async function loadPartners() {
  const strip = document.getElementById("partnersStrip");
  try {
    const res = await fetch("data/partners.json", { cache: "no-store" });
    const items = await res.json();
    if (!Array.isArray(items) || items.length === 0) {
      strip.closest("[data-module]").classList.add("is-off");
      return;
    }
    strip.innerHTML = items.map(it =>
      `<img src="partners/${it.file}" alt="${escapeHtml(it.name || "İş ortağı")}" loading="lazy" title="${escapeHtml(it.name || "")}">`
    ).join("");
  } catch {
    strip.closest("[data-module]").classList.add("is-off");
  }
}

/* ---------- İletişim formu ---------- */
function initContactForm() {
  const btn = document.getElementById("contactSubmit");
  const note = document.getElementById("formNote");
  const form = document.getElementById("contactForm");

  btn.addEventListener("click", async () => {
    note.className = "form-note";
    const data = Object.fromEntries(new FormData(form).entries());

    // Zorunlu alanlar
    if (!data.name || !data.phone || !data.email) {
      return showNote("Lütfen ad, telefon ve e-posta alanlarını doldurun.", "err");
    }
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(data.email)) {
      return showNote("Geçerli bir e-posta adresi girin.", "err");
    }
    if (!/^[0-9+\s()-]{10,}$/.test(data.phone)) {
      return showNote("Geçerli bir telefon numarası girin.", "err");
    }
    // KVKK ve fikri mülkiyet onayları — işaretlenmeden veri gönderilmez
    if (!form.kvkk.checked || !form.ip.checked) {
      return showNote("Devam etmek için her iki onay kutusunu da işaretlemelisiniz.", "err");
    }

    // --- API tanımlıysa gerçek sipariş gönder (Modül 3) ---
    if (typeof API_BASE !== "undefined" && API_BASE) {
      const model = window.__lastModel;
      if (!model || !model.file) {
        return showNote("Sipariş için önce yukarıdan bir .STL/.OBJ dosyası yükleyin.", "err");
      }
      const sel = window.__pricingSelection || {};

      const fd = new FormData();
      fd.append("name", data.name);
      fd.append("phone", data.phone);
      fd.append("email", data.email);
      fd.append("note", data.note || "");
      fd.append("material", sel.material || "pla");
      fd.append("infill", sel.infill ?? 0.30);
      if (sel.price) fd.append("client_price", sel.price);
      fd.append("kvkk", "true");
      fd.append("ip_consent", "true");
      fd.append("file", model.file, model.fileName);

      btn.disabled = true;
      showNote("Siparişiniz gönderiliyor...", "");
      try {
        const res = await fetch(`${API_BASE}/api/order`, { method: "POST", body: fd });
        const body = await res.json();
        if (!res.ok) throw new Error(body.detail || "Sipariş gönderilemedi.");
        showNote(body.message || `Siparişiniz alındı. Sipariş no: #${body.order_id}`, "ok");
        form.reset();
      } catch (err) {
        showNote(err.message + " Dilerseniz WhatsApp'tan da ulaşabilirsiniz: +90 543 823 57 00", "err");
      } finally {
        btn.disabled = false;
      }
      return;
    }

    // --- API henüz yayında değilse (Modül 1-2 davranışı) ---
    showNote("Talebiniz alındı. Hızlı dönüş için WhatsApp'tan da yazabilirsiniz: +90 543 823 57 00", "ok");
    form.reset();
  });

  function showNote(msg, cls) {
    note.textContent = msg;
    note.classList.add(cls);
  }
}

/* ---------- Yardımcı ---------- */
function escapeHtml(str) {
  return String(str).replace(/[&<>"']/g, c => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  }[c]));
}
