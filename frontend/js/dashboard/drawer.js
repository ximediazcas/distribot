/* ── KPI Drawer — panel deslizante lateral ──────────────────────────────────
   Uso: openDrawer({ title, subtitle, icon, accentColor, loadFn })
   loadFn es async y debe retornar un string HTML.
──────────────────────────────────────────────────────────────────────────── */

import { escHtml } from "./shared.js";

let _overlay = null;
let _drawer  = null;
let _isOpen  = false;

function _ensureDOM() {
  if (_overlay) return;

  _overlay = document.createElement("div");
  _overlay.className = "kpi-drawer-overlay";
  _overlay.addEventListener("click", closeDrawer);

  _drawer = document.createElement("div");
  _drawer.className = "kpi-drawer";
  _drawer.innerHTML = `
    <div class="kpi-drawer-header">
      <div class="kpi-drawer-icon" id="drawerIcon"></div>
      <div class="kpi-drawer-titles">
        <div class="kpi-drawer-title"  id="drawerTitle"></div>
        <div class="kpi-drawer-subtitle" id="drawerSubtitle"></div>
      </div>
      <button class="kpi-drawer-close" id="drawerClose">✕</button>
    </div>
    <div class="kpi-drawer-body" id="drawerBody"></div>`;

  document.body.appendChild(_overlay);
  document.body.appendChild(_drawer);

  _drawer.querySelector("#drawerClose").addEventListener("click", closeDrawer);

  // Cerrar con Escape
  document.addEventListener("keydown", e => { if (e.key === "Escape" && _isOpen) closeDrawer(); });
}

export function closeDrawer() {
  if (!_drawer) return;
  _drawer.classList.remove("open");
  _overlay.classList.remove("visible");
  _isOpen = false;
  setTimeout(() => {
    if (!_isOpen) {
      _overlay.style.display = "none";
      _drawer.style.display  = "none";
    }
  }, 260);
}

export async function openDrawer({ title, subtitle = "", icon = "📊", accentColor = "var(--green)", loadFn }) {
  _ensureDOM();

  // Header
  _drawer.querySelector("#drawerIcon").textContent    = icon;
  _drawer.querySelector("#drawerIcon").style.background = accentColor + "22";
  _drawer.querySelector("#drawerIcon").style.color      = accentColor;
  _drawer.querySelector("#drawerTitle").textContent    = title;
  _drawer.querySelector("#drawerSubtitle").textContent = subtitle;

  // Reset body con spinner
  const body = _drawer.querySelector("#drawerBody");
  body.innerHTML = `
    <div style="display:flex;align-items:center;justify-content:center;height:120px;gap:10px;color:var(--text-muted);font-size:13px">
      <span style="animation:spin 1s linear infinite;display:inline-block;font-size:18px">⟳</span>
      Cargando…
    </div>`;

  // Mostrar
  _overlay.style.display = "block";
  _drawer.style.display  = "flex";
  _isOpen = true;
  requestAnimationFrame(() => {
    _overlay.classList.add("visible");
    _drawer.classList.add("open");
  });

  // Cargar contenido
  try {
    body.innerHTML = await loadFn();
  } catch (e) {
    body.innerHTML = `<p style="color:var(--red);padding:16px;font-size:12px">Error al cargar: ${escHtml(e.message)}</p>`;
  }
}
