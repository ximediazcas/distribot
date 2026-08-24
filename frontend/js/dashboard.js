/* ══════════════════════════════════════════════════════════════════════════
   DistriBot — dashboard.js  (entry point)
   Orquesta la carga del panel por rol: sidebar dinámico, KPIs y routing.
   Todo el código de página vive en dashboard/page-*.js y dashboard/kpis.js.
══════════════════════════════════════════════════════════════════════════ */

import { guardAuth, getToken, getHeaders, logout, decodeJwtPayload } from "./auth.js";
import { initChatWidget } from "./components/chat-widget.js";

import { icon }                                      from "./dashboard/icons.js";
import { setPanelConfig, getPanelConfig, showLoading, escHtml } from "./dashboard/shared.js";
import { renderKPIs, initStaticKpis }                from "./dashboard/kpis.js";
import { renderDashboardPrincipal }                  from "./dashboard/page-dashboard.js";
import { renderFullPageChat }                        from "./dashboard/page-chat.js";
import {
  renderPaginaPedidos,
  renderPaginaClientes,
  renderPaginaProductosDisponibles,
  renderPaginaFacturas,
  renderPaginaPagos,
  renderPaginaOrdenesCompra,
  renderPaginaProveedores,
} from "./dashboard/page-business.js";
import {
  renderInventarioStock,
  renderMovimientos,
  renderInventarioEntradas,
  renderInventarioSalidas,
  renderInventarioTransferencias,
  renderInventarioLotes,
  renderInventarioReportes,
  renderInventarioHistorial,
} from "./dashboard/page-inventory.js";
import {
  renderReportesVentasPeriodo,
  renderReportesCostosMargenes,
  renderReportesComparativa,
  renderReportesAgente,
} from "./dashboard/page-reportes.js";
import { renderPaginaConfig } from "./dashboard/page-config.js";

// ── Guard ──────────────────────────────────────────────────────────────────
guardAuth();

// ── Estado local (solo navegación) ────────────────────────────────────────
let _activePage = null;
let _renderGen  = 0;

// ── Grupos del menú lateral ────────────────────────────────────────────────
const NAV_GROUPS = [
  { id: "operacion", label: "Operación", keys: [
    "dashboard","chat_ia","chat","movimientos",
    "inv_stock","stock","inv_entradas","entradas","inv_salidas","salidas",
    "inv_transferencias","transferencias","inv_lotes","lotes",
  ]},
  { id: "comercial", label: "Comercial", keys: [
    "pedidos","ventas","clientes","productos",
    "facturas","pagos","finanzas","ordenes_compra","proveedores",
  ]},
  { id: "analisis", label: "Análisis", keys: [
    "ventas_kpi","costos","comparativa","reportes",
    "inv_reportes","inv_historial","historial","config",
  ]},
];

const NAV_COLLAPSE_KEY = "distribot_nav_collapsed";

// ── Mapa de páginas ────────────────────────────────────────────────────────
const PAGE_MAP = {
  // Chat full-page
  chat_ia:             renderFullPageChat,
  chat:                renderFullPageChat,
  // Movimientos centralizados (logística)
  movimientos:         renderMovimientos,
  // Inventario
  inv_stock:           renderInventarioStock,
  inv_entradas:        renderInventarioEntradas,
  inv_salidas:         renderInventarioSalidas,
  inv_transferencias:  renderInventarioTransferencias,
  inv_lotes:           renderInventarioLotes,
  inv_reportes:        renderInventarioReportes,
  inv_historial:       renderInventarioHistorial,
  // Módulos de negocio
  pedidos:             renderPaginaPedidos,
  ventas:              renderPaginaPedidos,
  clientes:            renderPaginaClientes,
  productos:           renderPaginaProductosDisponibles,
  facturas:            renderPaginaFacturas,
  pagos:               renderPaginaPagos,
  ordenes_compra:      renderPaginaOrdenesCompra,
  proveedores:         renderPaginaProveedores,
  // Reportes
  ventas_kpi:          renderReportesVentasPeriodo,
  costos:              renderReportesCostosMargenes,
  comparativa:         renderReportesComparativa,
  reportes:            renderReportesAgente,
  // Config
  config:              renderPaginaConfig,
};

// ── Cargar config del panel ────────────────────────────────────────────────
async function loadPanelConfig() {
  const res = await fetch("/api/panels/config", { headers: getHeaders() });
  if (!res.ok) throw new Error("No se pudo cargar la configuración del panel");
  const body = await res.json();
  return body.data;
}

// ── Renderizar sidebar ─────────────────────────────────────────────────────
function renderSidebar(config) {
  const nav = document.getElementById("sidebarNav");
  nav.innerHTML = "";

  let collapsed = {};
  try { collapsed = JSON.parse(localStorage.getItem(NAV_COLLAPSE_KEY)) || {}; } catch (e) {}

  const buckets = NAV_GROUPS.map(g => ({ ...g, items: [] }));
  const fallback = buckets[0];
  config.sidebar_items.forEach(item => {
    const g = buckets.find(b => b.keys.includes(item.key)) || fallback;
    g.items.push(item);
  });

  let isFirst = true;
  buckets.forEach(group => {
    if (!group.items.length) return;
    const isCollapsed = !!collapsed[group.id];

    const groupEl = document.createElement("div");
    groupEl.className = "nav-group" + (isCollapsed ? " collapsed" : "");
    groupEl.dataset.group = group.id;

    const header = document.createElement("button");
    header.type = "button";
    header.className = "nav-group-header";
    header.setAttribute("aria-expanded", String(!isCollapsed));
    header.innerHTML =
      `<span class="nav-group-label">${escHtml(group.label)}</span>` +
      `<span class="nav-group-chevron">⌄</span>`;
    header.addEventListener("click", () => {
      const nowCollapsed = groupEl.classList.toggle("collapsed");
      header.setAttribute("aria-expanded", String(!nowCollapsed));
      collapsed[group.id] = nowCollapsed;
      localStorage.setItem(NAV_COLLAPSE_KEY, JSON.stringify(collapsed));
    });

    const itemsWrap = document.createElement("div");
    itemsWrap.className = "nav-group-items";
    const inner = document.createElement("div");
    inner.className = "nav-group-inner";

    group.items.forEach(item => {
      const a = document.createElement("a");
      a.href = "#";
      a.className = "sidebar-item" + (isFirst ? " active" : "");
      isFirst = false;
      a.dataset.page = item.key;
      a.innerHTML =
        `<span class="ic">${icon(item.icon)}</span><span>${escHtml(item.label)}</span>`;
      a.addEventListener("click", e => {
        e.preventDefault();
        navigateTo(item.key, item.label, item.path);
      });
      inner.appendChild(a);
    });

    itemsWrap.appendChild(inner);
    groupEl.appendChild(header);
    groupEl.appendChild(itemsWrap);
    nav.appendChild(groupEl);
  });

  const _AGENT_DESC = {
    commercial:   "Gestiona pedidos de venta, stock disponible y cross-selling.",
    financial:    "Facturas con IGV 18 %, pagos y cuentas por cobrar.",
    logistics:    "Stock bajo mínimo, órdenes de compra y proveedores.",
    analytics:    "KPIs, reportes ejecutivos y análisis de tendencias.",
    orchestrator: "Conecta los 4 agentes para responder consultas complejas.",
  };
  const wrap  = document.getElementById("agentBadgeWrap");
  const dot   = document.getElementById("agentBadgeDot");
  const label = document.getElementById("agentBadgeLabel");
  const desc  = document.getElementById("agentBadgeDesc");
  dot.style.background = config.agent_color;
  label.textContent    = config.agent_label;
  if (desc) desc.textContent = _AGENT_DESC[config.agent] || "";
  wrap.style.display   = "";

  const token = getToken();
  const payload = token ? decodeJwtPayload(token) : {};
  document.getElementById("sidebarUsername").textContent = config.username || payload.username || "—";
  document.getElementById("sidebarTenantId").textContent = config.tenant_id || payload.tenant_id || "—";
  document.title = `DistriBot — ${config.panel_type.charAt(0).toUpperCase() + config.panel_type.slice(1)}`;
}

// ── Navegación entre secciones ─────────────────────────────────────────────
function navigateTo(pageKey, label) {
  document.querySelectorAll(".sidebar-item").forEach(el => el.classList.remove("active"));
  const target = document.querySelector(`.sidebar-item[data-page="${pageKey}"]`);
  if (target) target.classList.add("active");

  document.getElementById("topbarTitle").textContent = label;
  _activePage = pageKey;
  _renderGen++;

  const area = document.getElementById("pageArea");

  // Restaurar FAB y clases de altura al salir del chat full-page
  if (pageKey !== "chat_ia" && pageKey !== "chat") {
    document.getElementById("chatFabBtn")?.style.removeProperty("display");
    area.classList.remove("fullchat-active");
    document.getElementById("dashboardContent")?.classList.remove("fullchat-active");
  }

  const kpiRow = document.getElementById("kpiRow");
  if (pageKey === "dashboard") {
    if (kpiRow) kpiRow.style.display = "none";
    renderDashboardPrincipal(area);
    return;
  }
  if (kpiRow && kpiRow.children.length) kpiRow.style.display = "";

  showLoading(area, label);

  const renderer = PAGE_MAP[pageKey];
  if (renderer) {
    renderer(area);
  } else {
    area.innerHTML = `<div class="page-placeholder"><p style="color:var(--text-muted)">Sección en construcción — usa el Chat IA para consultas.</p></div>`;
  }
}

// ── Tema ──────────────────────────────────────────────────────────────────
function initThemeToggle() {
  localStorage.removeItem("distribot_theme");
  document.documentElement.setAttribute("data-theme", "light");
}

// ── Sidebar toggle ────────────────────────────────────────────────────────
function initSidebarToggle() {
  const sidebar = document.getElementById("sidebar");
  const main    = document.getElementById("main");

  document.getElementById("menuBtn")?.addEventListener("click", () => {
    sidebar.classList.toggle("hidden");
    main.style.marginLeft = sidebar.classList.contains("hidden") ? "0" : "";
  });
  document.getElementById("sidebarToggle")?.addEventListener("click", () => {
    sidebar.classList.add("hidden");
    main.style.marginLeft = "0";
  });
}

// ── Inicialización ─────────────────────────────────────────────────────────
async function init() {
  initThemeToggle();
  initSidebarToggle();

  document.getElementById("btnLogout")?.addEventListener("click", logout);
  document.getElementById("sidebarSearch")?.addEventListener("click", () => {
    document.dispatchEvent(new KeyboardEvent("keydown", { key: "k", ctrlKey: true, bubbles: true }));
  });

  // 1. Cargar config
  let panelConfig;
  try {
    panelConfig = await loadPanelConfig();
    setPanelConfig(panelConfig);
  } catch (err) {
    console.error("[Dashboard] Error cargando config:", err);
    const elT = document.getElementById("welcomeTitle");
    const elS = document.getElementById("welcomeSub");
    if (elT) elT.textContent = "Error al cargar el panel";
    if (elS) elS.textContent = err.message;
    return;
  }

  // 2. Renderizar sidebar
  renderSidebar(panelConfig);

  // 3. Inicializar chat widget
  initChatWidget({
    agentName:  panelConfig.agent_label,
    agentColor: panelConfig.agent_color,
  });

  // 4. Navegar al primer ítem
  const first = panelConfig.sidebar_items[0];
  if (first) {
    navigateTo(first.key, first.label, first.path);
  }

  // 5. KPIs en background
  if (panelConfig.dashboard_widgets?.length) {
    await renderKPIs(panelConfig.dashboard_widgets);
    // Si el primer ítem es dashboard, ocultar kpiRow (ya se muestran ahí los KPIs propios)
    if (_activePage === "dashboard") {
      const kpiRow = document.getElementById("kpiRow");
      if (kpiRow) kpiRow.style.display = "none";
    }
  } else {
    initStaticKpis();
  }

  // 6. Bienvenida — usar ?. porque navigateTo puede haber reemplazado pageArea
  const elTitle = document.getElementById("welcomeTitle");
  const elSub   = document.getElementById("welcomeSub");
  if (elTitle) elTitle.textContent = `Bienvenido, ${panelConfig.username || ""}`;
  if (elSub)   elSub.textContent   = `Panel ${panelConfig.panel_type} · Agente: ${panelConfig.agent_label}`;
}

document.addEventListener("DOMContentLoaded", init);
