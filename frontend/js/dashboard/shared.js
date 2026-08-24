/* ── Estado global compartido + helpers DOM ────────────────────────────────
   Importado por todos los módulos dashboard/page-*.js y dashboard/kpis.js.
   No importa de otros módulos dashboard/ (hub sin dependencias circulares).
──────────────────────────────────────────────────────────────────────────── */

import { getHeaders } from "../auth.js";
import { escHtml, FONT } from "../utils.js";
export { escHtml, FONT };

// ── Panel config (escrito una vez en init(), leído por todos los módulos) ──
let _panelConfig = null;
export function setPanelConfig(cfg) { _panelConfig = cfg; }
export function getPanelConfig()    { return _panelConfig; }

// ── Registro de gráficos (evita instancias Chart.js duplicadas) ────────────
const _dashCharts = {};
export function destroyDashChart(id) {
  if (_dashCharts[id]) { _dashCharts[id].destroy(); delete _dashCharts[id]; }
}
export function newDashChart(canvasEl, config) {
  if (!canvasEl || typeof Chart === "undefined") return;
  const id = canvasEl.id;
  destroyDashChart(id);
  _dashCharts[id] = new Chart(canvasEl, config);
}

// ── Cabecera de página estándar ──────────────────────────────────────────────
export function pageHeader({ title, subtitle = "", actions = "" }) {
  return `
    <header class="page-head">
      <div class="page-head-titles">
        <h1 class="page-head-title">${title}</h1>
        ${subtitle ? `<p class="page-head-sub">${subtitle}</p>` : ""}
      </div>
      ${actions ? `<div class="page-head-actions">${actions}</div>` : ""}
    </header>`;
}

// ── Skeleton de tabla ─────────────────────────────────────────────────────────
export function skeletonTable(rows = 6, cols = 4) {
  const cell = `<td><span class="skel"></span></td>`;
  const row  = `<tr>${cell.repeat(cols)}</tr>`;
  return `<div class="dash-table-wrap"><table class="dash-table skeleton">
    <tbody>${row.repeat(rows)}</tbody></table></div>`;
}

// ── Estado vacío ──────────────────────────────────────────────────────────────
export function emptyState({ glyph = "▤", title, hint = "", action = "" }) {
  return `
    <div class="empty-state">
      <div class="empty-glyph">${glyph}</div>
      <p class="empty-title">${escHtml(title)}</p>
      ${hint ? `<p class="empty-hint">${escHtml(hint)}</p>` : ""}
      ${action ? `<div class="empty-action">${action}</div>` : ""}
    </div>`;
}

// ── Helpers UI ─────────────────────────────────────────────────────────────
export function showLoading(area, _label) {
  area.innerHTML = skeletonTable(6, 4);
}

export function showError(area, msg) {
  area.innerHTML = `<div class="page-placeholder"><p style="color:var(--red)">Error: ${escHtml(msg)}</p></div>`;
}

let _toastTimer = null;
export function showToast(msg, type = "info") {
  let el = document.getElementById("toast");
  if (!el) {
    el = document.createElement("div");
    el.id = "toast";
    document.body.appendChild(el);
  }
  const borderColor = type === "success" ? "var(--green)" : type === "error" ? "var(--red)" : "var(--blue)";
  el.style.borderColor = borderColor;
  el.textContent = msg;
  el.classList.add("show");
  clearTimeout(_toastTimer);
  _toastTimer = setTimeout(() => el.classList.remove("show"), 3500);
}

export function table(cols, rows, emptyMsg = "Sin registros") {
  if (!rows.length) return emptyState({ title: emptyMsg });
  const ths = cols.map(c => `<th${c.cls ? ` class="${c.cls}"` : ""}>${escHtml(c.label)}</th>`).join("");
  const trs = rows.map(r =>
    `<tr>${cols.map(c => {
      const val = r[c.key] ?? "—";
      const content = c.raw ? val : escHtml(val);
      return `<td${c.cls ? ` class="${c.cls}"` : ""}>${content}</td>`;
    }).join("")}</tr>`
  ).join("");
  return `<div class="dash-table-wrap"><table class="dash-table"><thead><tr>${ths}</tr></thead><tbody>${trs}</tbody></table></div>`;
}

export function badge(estado) {
  const colorMap = {
    pendiente: "badge-yellow", confirmado: "badge-blue", pagada: "badge-green",
    aprobada: "badge-blue", en_proceso: "badge-yellow", recibida: "badge-green",
    entregado: "badge-green", cancelado: "badge-red", cancelada: "badge-red",
    anulada: "badge-red", completada: "badge-green",
  };
  const labelMap = {
    en_proceso: "En Proceso",
  };
  const label = labelMap[estado] ?? estado;
  return `<span class="badge ${colorMap[estado] || ''}">${label}</span>`;
}

export function fmtFecha(iso) {
  if (!iso) return "—";
  const datePart = String(iso).split("T")[0];
  const [y, m, d] = datePart.split("-");
  return d ? `${+d}/${+m}/${y}` : iso;
}

export function fmtMoney(v) {
  if (v == null) return "—";
  return `S/ ${parseFloat(v).toLocaleString("es-PE", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

export function extractError(res) {
  if (!res) return "Error desconocido";
  if (typeof res.detail === "string") return res.detail;
  if (Array.isArray(res.detail)) return res.detail.map(e => e.msg || JSON.stringify(e)).join("; ");
  if (res.detail && typeof res.detail === "object") return res.detail.msg || JSON.stringify(res.detail);
  if (typeof res.message === "string" && res.message) return res.message;
  return "Error del servidor";
}

export function getHttpError(status) {
  const map = {
    400: "Datos inválidos. Revisa el formulario.",
    401: "No autorizado. Inicia sesión nuevamente.",
    403: "No tienes permiso para esta acción.",
    404: "El recurso no fue encontrado.",
    409: "Ya existe un registro con esos datos.",
    422: "Datos incompletos o en formato incorrecto.",
    500: "Error interno del servidor. Intenta más tarde.",
    501: "Esta función aún no está disponible.",
  };
  return map[status] || `Error del servidor (${status}).`;
}

/**
 * Lee la respuesta y lanza un Error legible si falló.
 * Un 500 devuelve HTML, no JSON: `res.json()` reventaría con
 * "Unexpected token '<'" y ese texto acababa en pantalla.
 */
export async function jsonOrThrow(res) {
  const text = await res.text();
  let body = null;
  try { body = text ? JSON.parse(text) : null; } catch { /* no era JSON */ }
  if (!res.ok) throw new Error(body ? extractError(body) : getHttpError(res.status));
  return body;
}

export async function fetchPanelData(endpoint) {
  const res = await fetch(`/api/panels/data/${endpoint}`, { headers: getHeaders() });
  if (!res.ok) {
    let detail = getHttpError(res.status);
    try { const b = await res.json(); detail = extractError(b) || detail; } catch {}
    throw new Error(detail);
  }
  const body = await res.json();
  return body.data;
}

// ── Paleta de colores para Chart.js — Paper Edition (tema claro único) ──
export const C = {
  get text()      { return "#334155"; },
  get textMuted() { return "#64748b"; },
  get grid()      { return "rgba(0,0,0,0.08)"; },
  get green()     { return "#c47729"; },
  get red()       { return "#c4392f"; },
  get yellow()    { return "#8c6b0c"; },
  get blue()      { return "#2558a8"; },
  get purple()    { return "#6d28d9"; },
  get surface()   { return "#ffffff"; },
  get amber()     { return "#c47729"; },
  get amberBg()   { return "rgba(196,119,41,.14)"; },
  get amberBar()  { return "rgba(196,119,41,.55)"; },
  get palette()   { return ["#c47729","#2a6fdb","#1f7a45","#c4392f","#7a89a3","#0b1f3a"]; },
};

export function chartOpts(extra = {}) {
  return {
    responsive: true, maintainAspectRatio: true,
    plugins: { legend: { labels: { color: C.text, font: { family: FONT.body, size: 10 }, padding: 10, boxWidth: 12 } } },
    ...extra,
  };
}

export function chartScales(yCallback) {
  return {
    x: { ticks: { color: C.text, font: { size: 10 } }, grid: { color: C.grid } },
    y: { ticks: { color: C.text, font: { size: 10 }, callback: yCallback }, grid: { color: C.grid } },
  };
}

// El acento de color se declara en CSS (.kpi-blue/.kpi-yellow/…), no inline.
const _KPI_MOD = {
  "var(--blue)":   "kpi-blue",
  "var(--yellow)": "kpi-yellow",
  "var(--red)":    "kpi-red",
  "var(--green)":  "kpi-green",
};

/**
 * Tarjeta KPI de las secciones internas. Emite la misma `.kpi-card` que el
 * dashboard principal para que no haya dos estilos de tarjeta.
 */
export function summaryCard(label, value, sub, color = "var(--green)", delta = null, drawerKey = null) {
  const mod = _KPI_MOD[color] || "";
  let deltaHtml = "";
  if (delta !== null) {
    const dCls = typeof delta === "string" && delta.startsWith("+") ? "is-up"
               : typeof delta === "string" && delta.startsWith("-") ? "is-down" : "";
    deltaHtml = `<div class="kpi-trend ${dCls}">${delta || "--"}</div>`;
  }
  const drawerAttr = drawerKey ? ` data-drawer="${drawerKey}" style="cursor:pointer"` : "";
  const hintHtml   = drawerKey ? `<div class="kpi-hint">Ver detalle →</div>` : "";
  return `
    <div class="kpi-card ${mod}"${drawerAttr}>
      <div class="kpi-label">${label}</div>
      <div class="kpi-value">${value}</div>
      ${sub ? `<div class="kpi-sub">${sub}</div>` : ""}
      ${deltaHtml}
      ${hintHtml}
    </div>`;
}

/**
 * Espejo de backend/core/documentos.py — solo para feedback inmediato.
 * El backend valida igual y es quien rechaza de verdad.
 * @returns {string|null} mensaje de error, o null si es válido
 */
export function validarDocumento(tipoNombre, numero) {
  const num  = (numero || "").trim();
  const tipo = (tipoNombre || "").trim().toUpperCase();
  if (!num || !tipo) return null;

  if (tipo === "RUC") {
    if (!/^\d{11}$/.test(num))              return "El RUC debe tener 11 dígitos numéricos";
    if (!/^(10|15|17|20)/.test(num))        return "RUC inválido: debe empezar con 10, 15, 17 o 20";
  } else if (tipo === "DNI") {
    if (!/^\d{8}$/.test(num))               return "El DNI debe tener 8 dígitos numéricos";
  } else if (tipo === "CE") {
    if (!/^[a-zA-Z0-9]{8,12}$/.test(num))   return "El carné de extranjería debe tener entre 8 y 12 caracteres alfanuméricos";
  }
  return null;
}

export function filterBar(innerHtml) {
  return `<div class="filter-bar">${innerHtml}</div>`;
}

/**
 * Tabla con columna de acciones por fila.
 * @param {Array<{label:string, key:string}>} cols  — columnas de datos
 * @param {Array<object>} rows                      — filas de datos
 * @param {Array<{label:string, cls?:string, onClick:(row:object)=>void}>} actions — botones por fila
 * @param {string} [emptyMsg]
 * @returns {string} HTML de la tabla
 */
export function tableWithActions(cols, rows, actions, emptyMsg = "Sin registros") {
  if (!rows.length) return emptyState({ title: emptyMsg });
  const ths = [...cols.map(c => `<th${c.cls ? ` class="${c.cls}"` : ""}>${escHtml(c.label)}</th>`), `<th></th>`].join("");
  const trs = rows.map((r, i) => {
    const cells = cols.map(c => {
      const val = r[c.key] ?? "—";
      const content = c.raw ? val : escHtml(val);
      return `<td${c.cls ? ` class="${c.cls}"` : ""}>${content}</td>`;
    }).join("");
    const btns = actions.map(a =>
      `<button class="btn btn-sm ${a.cls || "btn-ghost"}" data-row-idx="${i}">${escHtml(a.label)}</button>`
    ).join(" ");
    return `<tr>${cells}<td style="white-space:nowrap">${btns}</td></tr>`;
  }).join("");
  return `<div class="dash-table-wrap" data-actions-table>
    <table class="dash-table"><thead><tr>${ths}</tr></thead><tbody>${trs}</tbody></table>
  </div>`;
}

/**
 * Conecta los eventos de los botones de acción generados por tableWithActions().
 * Llamar DESPUÉS de insertar el HTML en el DOM.
 * @param {HTMLElement} container
 * @param {Array<object>} rows
 * @param {Array<{label:string, onClick:(row:object)=>void}>} actions
 */
export function bindTableActions(container, rows, actions) {
  container.querySelectorAll("[data-actions-table] button[data-row-idx]").forEach(btn => {
    const rowIdx    = parseInt(btn.dataset.rowIdx, 10);
    const actionIdx = actions.findIndex(a => a.label === btn.textContent.trim());
    if (actionIdx >= 0 && rows[rowIdx]) {
      btn.addEventListener("click", () => actions[actionIdx].onClick(rows[rowIdx]));
    }
  });
}
