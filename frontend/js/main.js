/* ══════════════════════════════════════════════════════════════════════════
   DistriBot — main.js
   Punto de entrada principal. Orquesta la inicialización de todos los
   módulos y coordina el flujo de datos entre ellos.
══════════════════════════════════════════════════════════════════════════ */

import { guardAuth, getToken, applyRoleUI, scheduleTokenRefresh, logout } from "./auth.js";
import { DATA, getSedeId, setSedeId }                            from "./state.js";
import { formatFecha, escHtml }                                   from "./utils.js";

// Componentes
import { renderUserInfo, initProfile }         from "./components/profile.js";
import { initSidebar, initNav }                from "./components/sidebar.js";
import { showLoadingKPIs, renderKPIs }         from "./components/kpi.js";
import { renderAgentStatus }                   from "./components/agentStatus.js";
import { initOnboarding }                      from "./components/onboarding.js";
import { initCmdPalette }                      from "./components/cmdPalette.js";

// Páginas
import { initChat, initSuggestions, appendMsg } from "./pages/chat.js";
import { renderStockTable, poblarCategorias, initStockFilters } from "./pages/stock.js";
import { renderEntradasTable, renderSalidasTable, initMovimientosFilters, showModalEntrada, showModalSalida } from "./pages/movimientos.js";
import { renderTransferenciasTable, initTransferenciasFilters } from "./pages/transferencias.js";
import { renderLotesTable, renderVencimientosAlert, initLotesPage } from "./pages/lotes.js";
import { initReportesControls }                from "./pages/reportes.js";
import { initHistorial }                       from "./pages/historial.js";

// API
import * as apiStock         from "./api/stock.js";
import * as apiMov           from "./api/movimientos.js";
import * as apiSync          from "./api/sync.js";
import * as apiTransferencias from "./api/transferencias.js";
import * as apiLotes          from "./api/lotes.js";

// ── Guard de sesión (se ejecuta al evaluar el módulo, antes del DOM) ──────
guardAuth();

// ── Carga de sedes ────────────────────────────────────────────────────────
async function _loadSedes() {
  try {
    const sedes = await apiStock.fetchSedes();
    DATA.sedes = sedes;
    if (sedes.length <= 1) return;

    const wrap = document.getElementById("sedeSelectorWrap");
    const sel  = document.getElementById("sedeSelect");
    sel.innerHTML =
      `<option value="">Todas las sedes</option>` +
      sedes.map(s =>
        `<option value="${s.id}">${escHtml(s.nombre)}${s.direccion ? ` — ${escHtml(s.direccion)}` : ""}</option>`
      ).join("");
    wrap.style.display = "";

    sel.addEventListener("change", async () => {
      setSedeId(sel.value ? parseInt(sel.value) : null);
      showLoadingKPIs();
      await _refreshAll();
    });
  } catch { /* silencioso — las sedes son opcionales */ }
}

// ── Refresco completo de datos ────────────────────────────────────────────
async function _refreshAll() {
  const sid = getSedeId();
  await Promise.all([
    apiStock.fetchResumen(sid).then(d => {
      DATA.resumen = d;
      renderKPIs();
      _checkStockAlertas();
    }),
    apiStock.fetchStock(sid).then(d => {
      DATA.stock = d;
      renderStockTable();
      poblarCategorias();
    }),
    apiMov.fetchEntradas(sid).then(d => {
      DATA.entradas = d;
      renderEntradasTable();
    }),
    apiMov.fetchSalidas(sid).then(d => {
      DATA.salidas = d;
      renderSalidasTable();
    }),
    apiTransferencias.fetchTransferencias(sid).then(d => {
      DATA.transferencias = d;
      renderTransferenciasTable();
    }),
    apiLotes.fetchLotes(sid).then(d => {
      DATA.lotes = d;
      renderLotesTable();
      renderVencimientosAlert();
    }),
  ]);
}

function _checkStockAlertas() {
  const n = DATA.resumen?.alertas_stock;
  if (!n || n <= 0) return;
  if (sessionStorage.getItem("alertas_shown")) return;
  sessionStorage.setItem("alertas_shown", "1");
  appendMsg(
    "bot",
    `⚠ <strong>${n} producto${n > 1 ? "s" : ""} bajo el stock mínimo.</strong> ` +
    `Puedes preguntar "<em>¿Qué productos están bajo el mínimo?</em>" para ver el detalle.`,
    true
  );
}

// ── Exportación CSV ───────────────────────────────────────────────────────
function _exportCSV(tipo) {
  const esc   = v => `"${String(v ?? "").replace(/"/g, '""')}"`;
  const today = new Date().toISOString().slice(0, 10);
  let headers, rows, filename;

  if (tipo === "stock") {
    headers  = ["Producto", "Categoría", "Stock", "Mínimo", "Unidad", "Estado"];
    rows     = DATA.stock.map(r => [
      r.nombre, r.categoria, r.cantidad, r.stock_min,
      r.unidad || "",
      r.bajo_minimo == 1 || r.bajo_minimo === true ? "Bajo mínimo" : "OK",
    ]);
    filename = `stock_${today}.csv`;

  } else if (tipo === "entradas") {
    headers  = ["Fecha", "Producto", "Categoría", "Cantidad", "Proveedor", "Precio Unit."];
    const items = DATA.entradas?.items ?? DATA.entradas ?? [];
    rows     = items.map(r => [
      formatFecha(r.fecha), r.producto, r.categoria,
      r.cantidad, r.proveedor || "", r.precio_unit || "",
    ]);
    filename = `entradas_${today}.csv`;

  } else {
    headers  = ["Fecha", "Producto", "Categoría", "Cantidad", "Cliente", "Precio Unit."];
    const items = DATA.salidas?.items ?? DATA.salidas ?? [];
    rows     = items.map(r => [
      formatFecha(r.fecha), r.producto, r.categoria,
      r.cantidad, r.cliente || "", r.precio_unit || "",
    ]);
    filename = `salidas_${today}.csv`;
  }

  const csv  = [headers, ...rows].map(r => r.map(esc).join(",")).join("\r\n");
  const blob = new Blob(["\uFEFF" + csv], { type: "text/csv;charset=utf-8;" });
  const a    = Object.assign(document.createElement("a"), {
    href:     URL.createObjectURL(blob),
    download: filename,
  });
  a.click();
  URL.revokeObjectURL(a.href);
}

// ── Fecha en el topbar ────────────────────────────────────────────────────
function _setDate() {
  const now = new Date();
  document.getElementById("dateChip").textContent =
    `${String(now.getDate()).padStart(2, "0")}/` +
    `${String(now.getMonth() + 1).padStart(2, "0")}/` +
    `${now.getFullYear()}`;
}

// ── Arranque principal ────────────────────────────────────────────────────
document.addEventListener("DOMContentLoaded", async () => {
  _setDate();
  renderUserInfo();
  initNav();
  initSidebar();
  initChat();
  initSuggestions();
  initStockFilters();
  initMovimientosFilters(
    async p => { DATA.entradas = await apiMov.fetchEntradas(getSedeId(), p); renderEntradasTable(); },
    async p => { DATA.salidas  = await apiMov.fetchSalidas(getSedeId(), p);  renderSalidasTable();  }
  );

  document.getElementById("btnNuevaEntrada")?.addEventListener("click", () =>
    showModalEntrada(async () => {
      DATA.entradas = await apiMov.fetchEntradas(getSedeId());
      renderEntradasTable();
    })
  );
  document.getElementById("btnNuevaSalida")?.addEventListener("click", () =>
    showModalSalida(async () => {
      DATA.salidas = await apiMov.fetchSalidas(getSedeId());
      renderSalidasTable();
    })
  );
  initTransferenciasFilters(
    async p => { DATA.transferencias = await apiTransferencias.fetchTransferencias(getSedeId(), p); renderTransferenciasTable(); }
  );
  initLotesPage(
    async p => {
      DATA.lotes = await apiLotes.fetchLotes(getSedeId(), p);
      renderLotesTable();
      renderVencimientosAlert();
    }
  );
  initReportesControls();
  initHistorial();
  initProfile();
  document.getElementById("btnLogout")?.addEventListener("click", logout);
  initOnboarding();
  initCmdPalette();

  const token = getToken();
  if (token) applyRoleUI(token);

  // Exportación CSV mediante event delegation (botones con data-export)
  document.addEventListener("click", e => {
    const btn = e.target.closest("[data-export]");
    if (btn) _exportCSV(btn.dataset.export);
  });

  // Arrancar refresco de token y carga inicial
  scheduleTokenRefresh();
  showLoadingKPIs();

  try {
    await _loadSedes();
    await _refreshAll();
    const status = await apiSync.fetchAgentStatus().catch(() => null);
    if (status) renderAgentStatus(status);
  } catch (err) {
    console.error("Error cargando data inicial:", err);
  }

  // Polling del estado del agente cada 2 minutos
  setInterval(async () => {
    try { renderAgentStatus(await apiSync.fetchAgentStatus()); } catch { /* agente offline */ }
  }, 2 * 60 * 1000);
});
