/* ============================================================
   pricing.js — Dinamik Fiyat Hesaplayıcı
   - viewer.js'in yayınladığı "model:analyzed" olayını dinler
   - FDM (PLA/ABS/PETG): hacim × yoğunluk × etkin doluluk × ₺/g
   - Reçine (SLA): ml × (1 + destek payı) × ₺/ml — doluluk uygulanmaz
   - Tüm parametreler config'ten gelir (Modül 3'te panelden yönetilecek)
   - GÜVENLİK NOTU: Burada hesaplanan fiyat yalnızca TAHMİNDİR.
     Bağlayıcı fiyat, Modül 3'te backend tarafından aynı dosya
     üzerinden yeniden hesaplanacaktır.
   ============================================================ */

(() => {
  // Varsayılan fiyat parametreleri — API config'i bunların üzerine yazar
  const DEFAULT_PRICING = {
    currency: "₺",
    minPriceTL: 150,            // minimum sipariş tutarı
    shellFactor: 0.25,          // FDM'de kabuk/duvar payı (doluluktan bağımsız taban)
    materials: {
      pla:   { label: "PLA",    type: "fdm",   density: 1.24, pricePerGram: 4.0 },
      abs:   { label: "ABS",    type: "fdm",   density: 1.04, pricePerGram: 4.5 },
      petg:  { label: "PETG",   type: "fdm",   density: 1.27, pricePerGram: 5.0 },
      resin: { label: "Reçine", type: "resin", pricePerMl: 9.0, supportPct: 0.20 }
    },
    infillOptions: [0.15, 0.30, 0.50, 1.00]
  };

  let pricing = DEFAULT_PRICING;
  let model = null; // { volumeCm3, fileName, ... }
  let selMaterial = "pla";
  let selInfill = 0.30;

  const IS_BROWSER = typeof document !== "undefined";

  if (IS_BROWSER) document.addEventListener("DOMContentLoaded", async () => {
    const panel = document.getElementById("pricingPanel");
    if (!panel) return;

    // Config'ten fiyat parametrelerini al (varsa)
    if (typeof loadConfig === "function") {
      const cfg = await loadConfig();
      if (cfg.pricing) {
        pricing = {
          ...DEFAULT_PRICING,
          ...cfg.pricing,
          materials: { ...DEFAULT_PRICING.materials, ...(cfg.pricing.materials || {}) }
        };
      }
    }
    buildUI();
    document.addEventListener("model:analyzed", e => {
      model = e.detail;
      panel.classList.add("is-ready");
      recalc();
    });
  });

  /* ---------- UI kurulumu ---------- */
  function buildUI() {
    const matWrap = document.getElementById("materialChoices");
    const infWrap = document.getElementById("infillChoices");

    matWrap.innerHTML = Object.entries(pricing.materials).map(([key, m]) =>
      `<button type="button" class="chip ${key === selMaterial ? "is-sel" : ""}" data-mat="${key}">${m.label}</button>`
    ).join("");

    infWrap.innerHTML = pricing.infillOptions.map(v =>
      `<button type="button" class="chip ${v === selInfill ? "is-sel" : ""}" data-infill="${v}">%${Math.round(v * 100)}</button>`
    ).join("");

    matWrap.addEventListener("click", e => {
      const btn = e.target.closest("[data-mat]");
      if (!btn) return;
      selMaterial = btn.dataset.mat;
      matWrap.querySelectorAll(".chip").forEach(c => c.classList.toggle("is-sel", c === btn));
      toggleInfillRow();
      recalc();
    });

    infWrap.addEventListener("click", e => {
      const btn = e.target.closest("[data-infill]");
      if (!btn) return;
      selInfill = parseFloat(btn.dataset.infill);
      infWrap.querySelectorAll(".chip").forEach(c => c.classList.toggle("is-sel", c === btn));
      recalc();
    });

    toggleInfillRow();
  }

  function toggleInfillRow() {
    const isResin = pricing.materials[selMaterial].type === "resin";
    document.getElementById("infillRow").style.display = isResin ? "none" : "";
    document.getElementById("resinNote").style.display = isResin ? "" : "none";
  }

  /* ---------- Hesaplama ---------- */
  function calcPrice(volumeCm3, matKey, infill) {
    const m = pricing.materials[matKey];
    let detail, price;

    if (m.type === "resin") {
      const ml = volumeCm3 * (1 + (m.supportPct ?? 0)); // 1 cm³ = 1 ml
      price = ml * m.pricePerMl;
      detail = `${ml.toFixed(1)} ml (destek dahil) × ${fmt(m.pricePerMl)}/ml`;
    } else {
      // Etkin doluluk: kabuk payı + iç doluluk
      const eff = Math.min(1, pricing.shellFactor + (1 - pricing.shellFactor) * infill);
      const grams = volumeCm3 * m.density * eff;
      price = grams * m.pricePerGram;
      detail = `≈ ${grams.toFixed(0)} g (${m.label}, %${Math.round(infill * 100)} doluluk) × ${fmt(m.pricePerGram)}/g`;
    }

    const finalPrice = Math.max(price, pricing.minPriceTL);
    return { price: finalPrice, detail, belowMin: price < pricing.minPriceTL };
  }

  function recalc() {
    if (!model) return;
    const { price, detail, belowMin } = calcPrice(model.volumeCm3, selMaterial, selInfill);

    // Sipariş gönderimi (main.js) için güncel seçimi yayınla
    window.__pricingSelection = { material: selMaterial, infill: selInfill, price };

    document.getElementById("priceValue").textContent = fmt(price);
    document.getElementById("priceDetail").textContent =
      detail + (belowMin ? ` — minimum sipariş tutarı uygulandı` : "");

    // WhatsApp sipariş linkini fiyat bilgisiyle güncelle
    const msg = encodeURIComponent(
      `Merhaba, sitenizden fiyat aldım:\n` +
      `Dosya: ${model.fileName}\n` +
      `Hacim: ${model.volumeCm3.toFixed(2)} cm³\n` +
      `Malzeme: ${pricing.materials[selMaterial].label}` +
      (pricing.materials[selMaterial].type === "fdm" ? ` / %${Math.round(selInfill * 100)} doluluk` : "") +
      `\nTahmini fiyat: ${fmt(price)}\nSiparişi görüşmek istiyorum.`
    );
    document.getElementById("orderWaBtn").href = `https://wa.me/905438235700?text=${msg}`;
  }

  function fmt(n) {
    return pricing.currency + n.toLocaleString("tr-TR", { minimumFractionDigits: 0, maximumFractionDigits: 0 });
  }

  // Node.js testleri için dışa aktarım
  if (typeof module !== "undefined" && module.exports) {
    module.exports = { calcPrice: (v, m, i, p) => { pricing = p || DEFAULT_PRICING; return calcPrice(v, m, i); }, DEFAULT_PRICING };
  }
})();
