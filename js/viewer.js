/* ============================================================
   viewer.js — Three.js 3D Görüntüleyici
   - .stl / .obj sürükle-bırak veya dosya seçimiyle yükleme
   - Döndürme (sürükle), yakınlaştırma (tekerlek / pinch)
   - Hacim + boyut analizi → "model:analyzed" olayı yayınlar
     (pricing.js bu olayı dinler)
   ============================================================ */

(() => {
  const MAX_FILE_MB = 100;

  let scene, camera, renderer, mesh, animId;
  let canvasHost, dropZone, statsEl, errEl;

  // --- Özel orbit durumu (OrbitControls bağımlılığı olmadan) ---
  const orbit = { theta: Math.PI / 4, phi: Math.PI / 3, dist: 120, target: [0, 0, 0] };
  let dragging = false, lastX = 0, lastY = 0, pinchDist = 0;

  document.addEventListener("DOMContentLoaded", () => {
    dropZone  = document.getElementById("dropZone");
    canvasHost = document.getElementById("viewerCanvasHost");
    statsEl   = document.getElementById("modelStats");
    errEl     = document.getElementById("viewerError");
    if (!dropZone) return; // viewer modülü kapalıysa sessizce çık

    const input = document.getElementById("fileInput");
    input.addEventListener("change", () => input.files[0] && handleFile(input.files[0]));

    ["dragover", "dragenter"].forEach(ev =>
      dropZone.addEventListener(ev, e => { e.preventDefault(); dropZone.classList.add("is-drag"); }));
    ["dragleave", "drop"].forEach(ev =>
      dropZone.addEventListener(ev, e => { e.preventDefault(); dropZone.classList.remove("is-drag"); }));
    dropZone.addEventListener("drop", e => {
      const f = e.dataTransfer.files[0];
      if (f) handleFile(f);
    });
  });

  /* ---------- Dosya işleme ---------- */
  async function handleFile(file) {
    showError("");
    const ext = file.name.toLowerCase().split(".").pop();
    if (!["stl", "obj"].includes(ext)) {
      return showError("Yalnızca .stl ve .obj dosyaları desteklenir.");
    }
    if (file.size > MAX_FILE_MB * 1024 * 1024) {
      return showError(`Dosya boyutu ${MAX_FILE_MB} MB sınırını aşıyor.`);
    }

    let positions;
    try {
      if (ext === "stl") {
        positions = Geometry.parseSTL(await file.arrayBuffer());
      } else {
        positions = Geometry.parseOBJ(await file.text());
      }
    } catch (err) {
      return showError(err.message || "Dosya okunamadı.");
    }

    const volumeMm3 = Geometry.computeVolume(positions);
    const bbox = Geometry.computeBBox(positions);
    const tris = Geometry.triangleCount(positions);

    renderModel(positions, bbox);
    showStats(volumeMm3, bbox, tris, file.name);

    // Fiyatlandırma ve sipariş modülleri için sakla
    window.__lastModel = {
      file,
      fileName: file.name,
      volumeCm3: volumeMm3 / 1000,
      bboxMm: bbox.size,
      triangles: tris
    };

    // Fiyatlandırma modülüne bildir
    document.dispatchEvent(new CustomEvent("model:analyzed", {
      detail: window.__lastModel
    }));
  }

  /* ---------- Sahne ---------- */
  function renderModel(positions, bbox) {
    if (!scene) initScene();
    if (mesh) { scene.remove(mesh); mesh.geometry.dispose(); }

    const geo = new THREE.BufferGeometry();
    geo.setAttribute("position", new THREE.BufferAttribute(positions, 3));
    geo.computeVertexNormals();

    // Modeli merkeze taşı
    const cx = (bbox.min[0] + bbox.max[0]) / 2;
    const cy = (bbox.min[1] + bbox.max[1]) / 2;
    const cz = (bbox.min[2] + bbox.max[2]) / 2;
    geo.translate(-cx, -cy, -cz);

    const mat = new THREE.MeshStandardMaterial({
      color: 0xff5a1f, metalness: 0.1, roughness: 0.55, flatShading: true
    });
    mesh = new THREE.Mesh(geo, mat);
    // STL'lerde Z genelde "yukarı"dır; sahnede Y yukarı olacak şekilde çevir
    mesh.rotation.x = -Math.PI / 2;
    scene.add(mesh);

    // Kamerayı modele göre konumlandır
    const maxDim = Math.max(...bbox.size);
    orbit.dist = maxDim * 2.2 || 120;
    orbit.target = [0, 0, 0];
    updateCamera();

    dropZone.classList.add("is-loaded");
    canvasHost.classList.add("is-active");
  }

  function initScene() {
    scene = new THREE.Scene();
    scene.background = new THREE.Color(0xf5f7fa);

    camera = new THREE.PerspectiveCamera(45, 1, 0.1, 100000);

    renderer = new THREE.WebGLRenderer({ antialias: true });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    canvasHost.appendChild(renderer.domElement);

    scene.add(new THREE.HemisphereLight(0xffffff, 0x9aa7b8, 0.9));
    const dir = new THREE.DirectionalLight(0xffffff, 0.7);
    dir.position.set(1, 2, 1.5);
    scene.add(dir);

    const grid = new THREE.GridHelper(400, 40, 0x16243a, 0xdce4ee);
    scene.add(grid);

    bindControls(renderer.domElement);
    window.addEventListener("resize", resize);
    resize();
    animate();
  }

  function resize() {
    if (!renderer) return;
    const w = canvasHost.clientWidth;
    const h = Math.max(canvasHost.clientHeight, 320);
    renderer.setSize(w, h);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
  }

  function updateCamera() {
    const { theta, phi, dist, target } = orbit;
    camera.position.set(
      target[0] + dist * Math.sin(phi) * Math.cos(theta),
      target[1] + dist * Math.cos(phi),
      target[2] + dist * Math.sin(phi) * Math.sin(theta)
    );
    camera.lookAt(...target);
  }

  function animate() {
    animId = requestAnimationFrame(animate);
    renderer.render(scene, camera);
  }

  /* ---------- Kontroller: sürükle = döndür, tekerlek/pinch = zoom ---------- */
  function bindControls(el) {
    el.style.touchAction = "none";

    el.addEventListener("pointerdown", e => {
      dragging = true; lastX = e.clientX; lastY = e.clientY;
      el.setPointerCapture(e.pointerId);
    });
    el.addEventListener("pointermove", e => {
      if (!dragging) return;
      orbit.theta += (e.clientX - lastX) * 0.008;
      orbit.phi = Math.min(Math.PI - 0.05, Math.max(0.05, orbit.phi - (e.clientY - lastY) * 0.008));
      lastX = e.clientX; lastY = e.clientY;
      updateCamera();
    });
    el.addEventListener("pointerup", () => { dragging = false; });

    el.addEventListener("wheel", e => {
      e.preventDefault();
      orbit.dist = Math.max(5, orbit.dist * (e.deltaY > 0 ? 1.1 : 0.9));
      updateCamera();
    }, { passive: false });

    // Pinch zoom (iki parmak)
    el.addEventListener("touchstart", e => {
      if (e.touches.length === 2) pinchDist = touchDist(e);
    }, { passive: true });
    el.addEventListener("touchmove", e => {
      if (e.touches.length === 2) {
        const d = touchDist(e);
        orbit.dist = Math.max(5, orbit.dist * (pinchDist / d));
        pinchDist = d;
        updateCamera();
      }
    }, { passive: true });
  }

  function touchDist(e) {
    const dx = e.touches[0].clientX - e.touches[1].clientX;
    const dy = e.touches[0].clientY - e.touches[1].clientY;
    return Math.hypot(dx, dy) || 1;
  }

  /* ---------- Bilgi panelleri ---------- */
  function showStats(volMm3, bbox, tris, name) {
    const [x, y, z] = bbox.size.map(v => v.toFixed(1));
    statsEl.innerHTML = `
      <div class="spec"><span class="spec-k">DOSYA</span><span class="spec-v">${escapeHtml(name)}</span></div>
      <div class="spec"><span class="spec-k">BOYUT (mm)</span><span class="spec-v">${x} × ${y} × ${z}</span></div>
      <div class="spec"><span class="spec-k">HACİM</span><span class="spec-v">${(volMm3 / 1000).toFixed(2)} cm³</span></div>
      <div class="spec"><span class="spec-k">ÜÇGEN</span><span class="spec-v">${tris.toLocaleString("tr-TR")}</span></div>`;
    statsEl.classList.add("is-visible");
  }

  function showError(msg) {
    errEl.textContent = msg;
    errEl.style.display = msg ? "block" : "none";
  }

  function escapeHtml(str) {
    return String(str).replace(/[&<>"']/g, c => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
    }[c]));
  }
})();
