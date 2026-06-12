/* ============================================================
   geometry.js — STL/OBJ ayrıştırıcı ve geometri hesapları
   Three.js'e bağımlı DEĞİLDİR; saf fonksiyonlardan oluşur.
   Böylece hem tarayıcıda hem Node.js testlerinde çalışır.
   Birim varsayımı: model dosyaları milimetre (mm) cinsindendir.
   ============================================================ */

const Geometry = (() => {

  /** ArrayBuffer'ın ASCII STL olup olmadığını sezgisel kontrol eder */
  function isAsciiSTL(buffer) {
    const head = new TextDecoder().decode(buffer.slice(0, 512)).toLowerCase();
    return head.trimStart().startsWith("solid") && head.includes("facet");
  }

  /** Binary STL → Float32Array [x,y,z, x,y,z, ...] (üçgen başına 9 değer) */
  function parseBinarySTL(buffer) {
    const view = new DataView(buffer);
    if (buffer.byteLength < 84) throw new Error("Geçersiz STL: dosya çok kısa.");
    const triCount = view.getUint32(80, true);
    const expected = 84 + triCount * 50;
    if (buffer.byteLength < expected) throw new Error("Geçersiz STL: üçgen sayısı dosya boyutuyla uyuşmuyor.");
    const positions = new Float32Array(triCount * 9);
    let p = 0;
    for (let i = 0; i < triCount; i++) {
      const base = 84 + i * 50 + 12; // 12 bayt normal atlanır
      for (let v = 0; v < 9; v++) {
        positions[p++] = view.getFloat32(base + v * 4, true);
      }
    }
    return positions;
  }

  /** ASCII STL → Float32Array */
  function parseAsciiSTL(buffer) {
    const text = new TextDecoder().decode(buffer);
    const verts = [];
    const re = /vertex\s+([-+0-9.eE]+)\s+([-+0-9.eE]+)\s+([-+0-9.eE]+)/g;
    let m;
    while ((m = re.exec(text)) !== null) {
      verts.push(parseFloat(m[1]), parseFloat(m[2]), parseFloat(m[3]));
    }
    if (verts.length === 0 || verts.length % 9 !== 0) {
      throw new Error("Geçersiz ASCII STL: vertex verisi okunamadı.");
    }
    return new Float32Array(verts);
  }

  /** STL (binary veya ASCII) → Float32Array */
  function parseSTL(buffer) {
    return isAsciiSTL(buffer) ? parseAsciiSTL(buffer) : parseBinarySTL(buffer);
  }

  /** OBJ metni → Float32Array (yüzler üçgene çevrilir, fan triangulation) */
  function parseOBJ(text) {
    const v = [];           // ham vertex listesi
    const out = [];         // üçgenlenmiş çıkış
    const lines = text.split(/\r?\n/);

    for (const line of lines) {
      const t = line.trim();
      if (t.startsWith("v ")) {
        const parts = t.split(/\s+/);
        v.push([parseFloat(parts[1]), parseFloat(parts[2]), parseFloat(parts[3])]);
      } else if (t.startsWith("f ")) {
        const refs = t.split(/\s+/).slice(1).map(tok => {
          let idx = parseInt(tok.split("/")[0], 10);
          if (idx < 0) idx = v.length + idx + 1; // negatif indeks desteği
          return idx - 1;
        });
        for (let i = 1; i < refs.length - 1; i++) {
          for (const idx of [refs[0], refs[i], refs[i + 1]]) {
            const p = v[idx];
            if (!p) throw new Error("Geçersiz OBJ: yüz, olmayan bir vertex'e başvuruyor.");
            out.push(p[0], p[1], p[2]);
          }
        }
      }
    }
    if (out.length === 0) throw new Error("Geçersiz OBJ: üçgen verisi bulunamadı.");
    return new Float32Array(out);
  }

  /**
   * Kapalı mesh hacmi (mm³) — imzalı tetrahedron toplamı yöntemi.
   * V = |Σ (a · (b × c)) / 6|
   */
  function computeVolume(positions) {
    let vol = 0;
    for (let i = 0; i < positions.length; i += 9) {
      const ax = positions[i],     ay = positions[i + 1], az = positions[i + 2];
      const bx = positions[i + 3], by = positions[i + 4], bz = positions[i + 5];
      const cx = positions[i + 6], cy = positions[i + 7], cz = positions[i + 8];
      vol += ax * (by * cz - bz * cy)
           + ay * (bz * cx - bx * cz)
           + az * (bx * cy - by * cx);
    }
    return Math.abs(vol) / 6;
  }

  /** Sınır kutusu: { min:[x,y,z], max:[x,y,z], size:[x,y,z] } (mm) */
  function computeBBox(positions) {
    const min = [Infinity, Infinity, Infinity];
    const max = [-Infinity, -Infinity, -Infinity];
    for (let i = 0; i < positions.length; i += 3) {
      for (let k = 0; k < 3; k++) {
        const val = positions[i + k];
        if (val < min[k]) min[k] = val;
        if (val > max[k]) max[k] = val;
      }
    }
    return { min, max, size: [max[0] - min[0], max[1] - min[1], max[2] - min[2]] };
  }

  /** Üçgen sayısı */
  function triangleCount(positions) {
    return positions.length / 9;
  }

  return { parseSTL, parseOBJ, computeVolume, computeBBox, triangleCount, isAsciiSTL };
})();

// Node.js test ortamı için dışa aktarım (tarayıcıda etkisizdir)
if (typeof module !== "undefined" && module.exports) module.exports = Geometry;
