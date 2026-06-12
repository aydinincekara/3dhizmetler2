/* ============================================================
   config.js — Modül aç/kapat sistemi
   Akış: Önce DEFAULT_CONFIG uygulanır. Backend (Modül 3) hazır
   olduğunda API_BASE doldurulur; site açılışta /api/config'den
   güncel ayarları çeker. API erişilemezse varsayılanla devam
   eder (graceful fallback).
   ============================================================ */

// Modül 3 hazır olduğunda backend adresi buraya yazılacak.
// Örn: "https://api.3dhizmetler.com"  — Boş bırakılırsa yalnızca
// DEFAULT_CONFIG kullanılır.
const API_BASE = "";

const DEFAULT_CONFIG = {
  modules: {
    services: true,       // Hizmetler bölümünün tamamı
    servicePrint: true,   // 3D Baskı kartı
    serviceScan: true,    // 3D Tarama kartı
    serviceDraw: true,    // Teknik Çizim kartı
    viewer: true,         // 3D Görüntüleyici bölümü
    pricing: true,        // Fiyatlandırma bölümü
    gallery: true,        // Galeri
    partners: true        // İş ortakları
  }
};

/**
 * Aktif config'i döndürür. API tanımlıysa ve erişilebiliyorsa
 * oradan gelen ayarlar varsayılanın üzerine yazılır.
 */
async function loadConfig() {
  if (!API_BASE) return DEFAULT_CONFIG;
  try {
    const res = await fetch(`${API_BASE}/api/config`, { cache: "no-store" });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const remote = await res.json();
    return {
      ...DEFAULT_CONFIG,
      ...remote,
      modules: { ...DEFAULT_CONFIG.modules, ...(remote.modules || {}) }
    };
  } catch (err) {
    console.warn("[config] API'ye ulaşılamadı, varsayılan ayarlar kullanılıyor:", err.message);
    return DEFAULT_CONFIG;
  }
}

/**
 * data-module özniteliği taşıyan tüm öğeleri config'e göre
 * gizler/gösterir. data-navlink taşıyan menü linkleri de
 * ilgili modül kapalıysa gizlenir.
 */
function applyConfig(config) {
  const mods = config.modules || {};

  document.querySelectorAll("[data-module]").forEach(el => {
    const key = el.dataset.module;
    el.classList.toggle("is-off", mods[key] === false);
  });

  document.querySelectorAll("[data-navlink]").forEach(el => {
    const key = el.dataset.navlink;
    el.style.display = mods[key] === false ? "none" : "";
  });
}
