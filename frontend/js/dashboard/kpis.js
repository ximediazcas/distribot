/* ── KPIs: fetch, cache y renderizado ─────────────────────────────────────
   Exporta renderKPIs (usado en init) y fetchKpisData (usado por páginas).
──────────────────────────────────────────────────────────────────────────── */

import { getHeaders } from "../auth.js";
import { fmtMoney, fmtFecha } from "./shared.js";
import { openDrawer } from "./drawer.js";

// ── Cache (singleton por carga de página — módulos ES6 son singletons) ─────
let _kpisCache = null;
let _kpisFetch = null;

export async function fetchKpisData() {
  if (_kpisCache) return _kpisCache;
  if (!_kpisFetch) {
    _kpisFetch = fetch("/api/panels/data/kpis", { headers: getHeaders() })
      .then(r => r.ok ? r.json() : null)
      .then(b => { _kpisCache = b?.data ?? null; return _kpisCache; })
      .catch(() => null);
  }
  return _kpisFetch;
}

/** Invalida el cache y refresca todos los KPI cards visibles en el DOM. */
export async function refreshKpisRow() {
  _kpisCache = null;
  _kpisFetch = null;
  // Actualizar cada card dinámica visible por su id kpi-{key}
  const updates = Object.entries(KPI_DEFS).map(([key, def]) => {
    if (!def?.fn) return Promise.resolve();
    const el    = document.getElementById(`kpi-${key}`);
    const subEl = document.getElementById(`kpi-sub-${key}`);
    if (!el) return Promise.resolve();
    return def.fn().then(({ value, sub }) => {
      el.textContent = value;
      if (subEl && sub) subEl.textContent = sub;
    }).catch(() => {});
  });
  await Promise.all(updates);
  // También refrescar KPIs estáticos (roles sin dashboard_widgets)
  await initStaticKpis();
}

// ── Fetchers individuales (privados) ───────────────────────────────────────
async function fetchKpiVentas() {
  try {
    const d = await fetchKpisData();
    if (!d) return { value: "—" };
    return { value: fmtMoney(d.ventas_total), sub: `${d.n_pedidos} pedidos este mes` };
  } catch { return { value: "—" }; }
}

async function fetchKpiStockCritico() {
  try {
    const d = await fetchKpisData();
    if (d?.stock_critico !== undefined) return { value: d.stock_critico.toString(), sub: "bajo mínimo" };
    const res = await fetch("/api/v1/stock/resumen", { headers: getHeaders() });
    if (!res.ok) return { value: "—" };
    const data = await res.json();
    const alertas = data?.data?.alertas ?? data?.alertas ?? "—";
    return { value: alertas.toString(), sub: "bajo mínimo" };
  } catch { return { value: "—" }; }
}

async function fetchKpiFacturasPend() {
  try {
    const d = await fetchKpisData();
    if (!d) return { value: "—" };
    return { value: d.facturas_pendientes.toString(), sub: fmtMoney(d.monto_pendiente) };
  } catch { return { value: "—" }; }
}

async function fetchKpiTopProductos() {
  try {
    const d = await fetchKpisData();
    if (!d?.top_5_productos?.length) return { value: "—" };
    return { value: d.top_5_productos[0].nombre, sub: "producto líder del mes" };
  } catch { return { value: "—" }; }
}

async function fetchKpiTendencia() {
  try {
    const d = await fetchKpisData();
    if (!d?.tendencia?.length) return { value: "—" };
    const prev = d.tendencia.at(-2);
    const curr = d.tendencia.at(-1);
    if (!prev || prev.ventas === 0) return { value: fmtMoney(curr.ventas), sub: curr.periodo };
    const diff = curr.ventas - prev.ventas;
    const pct  = Math.abs(diff / prev.ventas * 100).toFixed(1);
    const sign = diff >= 0 ? "▲" : "▼";
    return { value: `${sign} ${pct}%`, sub: `vs ${prev.periodo}` };
  } catch { return { value: "—" }; }
}

async function fetchKpiPedidosHoy() {
  try {
    const d = await fetchKpisData();
    if (!d) return { value: "—" };
    return { value: (d.pedidos_hoy ?? 0).toString(), sub: "pedidos del día" };
  } catch { return { value: "—" }; }
}

async function fetchKpiPagosHoy() {
  try {
    const d = await fetchKpisData();
    if (!d) return { value: "—" };
    return { value: fmtMoney(d.pagos_hoy), sub: "cobrado hoy" };
  } catch { return { value: "—" }; }
}

async function fetchKpiOrdenes() {
  try {
    const d = await fetchKpisData();
    if (!d) return { value: "—" };
    return { value: (d.ordenes_pendientes ?? 0).toString(), sub: "pendientes / aprobadas" };
  } catch { return { value: "—" }; }
}

async function fetchKpiProveedores() {
  try {
    const d = await fetchKpisData();
    if (!d) return { value: "—" };
    return { value: (d.proveedores_activos ?? 0).toString(), sub: "activos" };
  } catch { return { value: "—" }; }
}

// ── Drawer loaders ─────────────────────────────────────────────────────────

export async function drawerStockBajo() {
  const res  = await fetch("/api/stock/alertas", { headers: getHeaders() });
  const body = res.ok ? await res.json() : [];
  const rows = Array.isArray(body) ? body : [];

  if (!rows.length)
    return `<p style="color:var(--text-muted);text-align:center;padding:32px 0;font-size:13px">✓ Todos los productos tienen stock saludable</p>`;

  const sinStock  = rows.filter(r => r.estado === "SIN STOCK");
  const stockBajo = rows.filter(r => r.estado === "STOCK BAJO");

  const renderGroup = (items, title, color) => {
    if (!items.length) return "";
    const rowsHtml = items.map(r => `
      <tr>
        <td>${r.almacen || "—"}</td>
        <td style="font-weight:500">${r.nombre}</td>
        <td class="mono" style="text-align:center;color:${color}">${r.cantidad ?? 0}</td>
        <td class="mono" style="text-align:center;color:var(--text-muted)">${r.stock_min ?? 0}</td>
      </tr>`).join("");
    return `
      <div class="drawer-section-title" style="color:${color}">${title} (${items.length})</div>
      <div class="data-table-wrap">
        <table class="data-table">
          <thead><tr><th>Almacén</th><th>Producto</th><th style="text-align:center">Stock</th><th style="text-align:center">Mínimo</th></tr></thead>
          <tbody>${rowsHtml}</tbody>
        </table>
      </div>`;
  };

  return renderGroup(sinStock, "SIN STOCK", "var(--red)") +
         renderGroup(stockBajo, "STOCK BAJO", "var(--yellow)");
}

export async function drawerOrdenes() {
  const res  = await fetch("/api/panels/data/ordenes-compra", { headers: getHeaders() });
  const body = res.ok ? await res.json() : {};
  const rows = (body.data || []).filter(r => r.estado === "pendiente" || r.estado === "aprobada");

  if (!rows.length)
    return `<p style="color:var(--text-muted);text-align:center;padding:32px 0;font-size:13px">Sin órdenes en tránsito</p>`;

  const estadoColor = { pendiente: "var(--yellow)", aprobada: "var(--blue)" };
  const rowsHtml = rows.map(r => {
    const dot = `<span style="display:inline-block;width:7px;height:7px;border-radius:50%;background:${estadoColor[r.estado]||'var(--border)'};margin-right:5px"></span>`;
    const eta = r.fecha_entrega ? fmtFecha(r.fecha_entrega) : "—";
    return `<tr>
      <td class="mono">#${r.id}</td>
      <td style="font-weight:500">${r.proveedor}</td>
      <td>${dot}${r.estado}</td>
      <td class="mono" style="text-align:right">${fmtMoney(r.total)}</td>
      <td style="color:var(--text-muted)">${eta}</td>
    </tr>`;
  }).join("");

  return `
    <div class="drawer-section-title">Órdenes pendientes y aprobadas (${rows.length})</div>
    <div class="data-table-wrap">
      <table class="data-table">
        <thead><tr><th>ID</th><th>Proveedor</th><th>Estado</th><th style="text-align:right">Total</th><th>ETA</th></tr></thead>
        <tbody>${rowsHtml}</tbody>
      </table>
    </div>`;
}

export async function drawerPedidosHoy() {
  const res  = await fetch("/api/panels/data/pedidos", { headers: getHeaders() });
  const body = res.ok ? await res.json() : {};
  const hoy  = new Date().toISOString().slice(0, 10);
  const rows = (body.data || []).filter(r => (r.fecha || "").slice(0, 10) === hoy);

  if (!rows.length)
    return `<p style="color:var(--text-muted);text-align:center;padding:32px 0;font-size:13px">Sin pedidos registrados hoy</p>`;

  const estadoColor = { pendiente: "var(--yellow)", confirmado: "var(--blue)", entregado: "var(--green)", cancelado: "var(--red)" };
  const rowsHtml = rows.map(r => {
    const color = estadoColor[r.estado] || "var(--text-muted)";
    const dot   = `<span style="display:inline-block;width:7px;height:7px;border-radius:50%;background:${color};margin-right:5px"></span>`;
    return `<tr>
      <td class="mono">#${r.id}</td>
      <td style="font-weight:500">${r.cliente}</td>
      <td>${dot}${r.estado}</td>
      <td class="mono" style="text-align:right">${fmtMoney(r.total)}</td>
    </tr>`;
  }).join("");

  const total = rows.reduce((s, r) => s + (parseFloat(r.total) || 0), 0);
  return `
    <div class="drawer-section-title">Pedidos de hoy (${rows.length}) — Total: ${fmtMoney(total)}</div>
    <div class="data-table-wrap">
      <table class="data-table">
        <thead><tr><th>ID</th><th>Cliente</th><th>Estado</th><th style="text-align:right">Monto</th></tr></thead>
        <tbody>${rowsHtml}</tbody>
      </table>
    </div>`;
}

export async function drawerTopProductos() {
  const d = await fetchKpisData();
  const rows = d?.top_5_productos || [];

  if (!rows.length)
    return `<p style="color:var(--text-muted);text-align:center;padding:32px 0;font-size:13px">Sin datos de productos este mes</p>`;

  const max  = rows[0].ventas || 1;
  const html = rows.map((p, i) => {
    const pct = Math.round((p.ventas / max) * 100);
    const medal = i === 0 ? "🥇" : i === 1 ? "🥈" : i === 2 ? "🥉" : `${i + 1}.`;
    return `
      <div style="background:var(--surface2);border:1px solid var(--border);border-radius:8px;padding:12px 14px;margin-bottom:8px">
        <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:6px">
          <span style="font-weight:600;font-size:13px">${medal} ${p.nombre}</span>
          <span class="mono" style="font-size:13px;color:var(--green)">${fmtMoney(p.ventas)}</span>
        </div>
        <div style="background:var(--border);border-radius:4px;height:4px;overflow:hidden">
          <div style="background:var(--blue);width:${pct}%;height:100%;border-radius:4px;transition:width .4s"></div>
        </div>
      </div>`;
  }).join("");

  return `<div class="drawer-section-title">Top productos del mes</div>${html}`;
}

export async function drawerVentasMes() {
  const d = await fetchKpisData();
  if (!d)
    return `<p style="color:var(--text-muted);text-align:center;padding:32px 0;font-size:13px">Sin datos de ventas disponibles</p>`;

  const kpis = [
    { label: "Ventas del mes",    value: fmtMoney(d.ventas_total),          color: "var(--green)" },
    { label: "Pedidos del mes",   value: d.n_pedidos ?? "—",                color: "var(--blue)"  },
    { label: "Ticket promedio",   value: fmtMoney(d.ticket_promedio),       color: "var(--yellow)"},
    { label: "Pedidos de hoy",    value: (d.pedidos_hoy ?? 0).toString(),   color: "var(--text)"  },
  ];

  const cards = kpis.map(k => `
    <div style="background:var(--surface2);border:1px solid var(--border);border-radius:8px;padding:14px 16px;display:flex;align-items:center;justify-content:space-between;margin-bottom:8px">
      <span style="font-size:13px;color:var(--text-dim)">${k.label}</span>
      <span class="mono" style="font-size:15px;font-weight:600;color:${k.color}">${k.value}</span>
    </div>`).join("");

  let tendenciaHtml = "";
  if (d.tendencia?.length) {
    const rowsHtml = [...d.tendencia].reverse().slice(0, 3).map(t =>
      `<tr><td>${t.periodo}</td><td class="mono" style="text-align:right;color:var(--green)">${fmtMoney(t.ventas)}</td></tr>`
    ).join("");
    tendenciaHtml = `
      <div class="drawer-section-title" style="margin-top:16px">Últimos 3 meses</div>
      <div class="data-table-wrap">
        <table class="data-table">
          <thead><tr><th>Período</th><th style="text-align:right">Ventas</th></tr></thead>
          <tbody>${rowsHtml}</tbody>
        </table>
      </div>`;
  }

  return `<div class="drawer-section-title">Resumen del mes</div>${cards}${tendenciaHtml}`;
}

export async function drawerFacturasPend() {
  const res  = await fetch("/api/panels/data/facturas", { headers: getHeaders() });
  const body = res.ok ? await res.json() : {};
  const rows = (body.data || []).filter(r => r.estado === "pendiente" || r.estado === "por_cobrar");

  if (!rows.length)
    return `<p style="color:var(--text-muted);text-align:center;padding:32px 0;font-size:13px">Sin facturas pendientes</p>`;

  const rowsHtml = rows.map(r => `<tr>
    <td class="mono">${r.numero || `#${r.id}`}</td>
    <td style="font-weight:500">${r.cliente || "—"}</td>
    <td class="mono" style="text-align:right;color:var(--yellow)">${fmtMoney(r.total)}</td>
    <td style="color:var(--text-muted)">${fmtFecha(r.fecha)}</td>
  </tr>`).join("");

  return `
    <div class="drawer-section-title">Facturas pendientes (${rows.length})</div>
    <div class="data-table-wrap"><table class="data-table">
      <thead><tr><th>Número</th><th>Cliente</th><th style="text-align:right">Total</th><th>Fecha</th></tr></thead>
      <tbody>${rowsHtml}</tbody>
    </table></div>`;
}

export async function drawerClientesMes() {
  const res  = await fetch("/api/panels/data/clientes", { headers: getHeaders() });
  const body = res.ok ? await res.json() : {};
  const rows = (body.data || []).slice(0, 10);

  if (!rows.length)
    return `<p style="color:var(--text-muted);text-align:center;padding:32px 0;font-size:13px">Sin clientes registrados este mes</p>`;

  const max = rows[0]?.total_compras ? parseFloat(rows[0].total_compras) : 1;
  const html = rows.map((c, i) => {
    const total = parseFloat(c.total_compras) || 0;
    const pct   = Math.round((total / max) * 100);
    return `
      <div style="background:var(--surface2);border:1px solid var(--border);border-radius:8px;padding:12px 14px;margin-bottom:8px">
        <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:6px">
          <span style="font-weight:600;font-size:13px">${i + 1}. ${c.cliente}</span>
          <span style="font-size:11px;color:var(--text-muted)">${c.n_pedidos} pedidos</span>
        </div>
        <div style="display:flex;align-items:center;gap:10px">
          <div style="flex:1;background:var(--border);border-radius:4px;height:4px;overflow:hidden">
            <div style="background:var(--green);width:${pct}%;height:100%;border-radius:4px"></div>
          </div>
          <span class="mono" style="font-size:12px;color:var(--green);white-space:nowrap">${fmtMoney(total)}</span>
        </div>
      </div>`;
  }).join("");

  return `<div class="drawer-section-title">Clientes activos este mes (${rows.length})</div>${html}`;
}

export async function drawerProveedores() {
  const res  = await fetch("/api/panels/data/proveedores", { headers: getHeaders() });
  const body = res.ok ? await res.json() : {};
  const rows = body.data || [];

  if (!rows.length)
    return `<p style="color:var(--text-muted);text-align:center;padding:32px 0;font-size:13px">Sin proveedores registrados</p>`;

  const stars = n => {
    const v = Math.round(parseFloat(n) || 0);
    return "★".repeat(v) + "☆".repeat(5 - v);
  };

  const cards = rows.map(p => `
    <div style="background:var(--surface2);border:1px solid var(--border);border-radius:8px;padding:12px 14px;margin-bottom:8px">
      <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:4px">
        <span style="font-weight:600;font-size:13px">${p.nombre}</span>
        <span style="color:var(--yellow);font-size:12px;letter-spacing:1px">${stars(p.rating)}</span>
      </div>
      <div style="font-size:11px;color:var(--text-muted);margin-bottom:6px">RUC <span class="mono">${p.ruc || "—"}</span></div>
      <div style="display:flex;gap:16px;font-size:11px;color:var(--text-dim)">
        ${p.telefono ? `<span>📞 ${p.telefono}</span>` : ""}
        ${p.tiempo_entrega_dias ? `<span>🚚 ${p.tiempo_entrega_dias} días</span>` : ""}
        ${p.email ? `<span style="color:var(--text-muted)">${p.email}</span>` : ""}
      </div>
    </div>`).join("");

  return `<div class="drawer-section-title">Proveedores activos (${rows.length})</div>${cards}`;
}

export async function drawerPagosHoy() {
  const res  = await fetch("/api/panels/data/pagos", { headers: getHeaders() });
  const body = res.ok ? await res.json() : {};
  const hoy  = new Date().toISOString().slice(0, 10);
  const rows = (body.data || []).filter(r => (r.fecha || "").slice(0, 10) === hoy);

  if (!rows.length)
    return `<p style="color:var(--text-muted);text-align:center;padding:32px 0;font-size:13px">Sin pagos registrados hoy</p>`;

  const metodoBadge = m => {
    const color = { efectivo: "var(--green)", transferencia: "var(--blue)", cheque: "var(--yellow)" }[m] || "var(--text-muted)";
    return `<span style="font-size:10px;padding:2px 7px;border-radius:4px;background:${color}22;color:${color};font-weight:600">${m || "—"}</span>`;
  };
  const rowsHtml = rows.map(r => `<tr>
    <td class="mono">${r.factura || "—"}</td>
    <td>${metodoBadge(r.metodo)}</td>
    <td class="mono" style="color:var(--text-muted);font-size:11px">${r.referencia || "—"}</td>
    <td class="mono" style="text-align:right;color:var(--green);font-weight:600">${fmtMoney(r.monto)}</td>
  </tr>`).join("");

  const total = rows.reduce((s, r) => s + (parseFloat(r.monto) || 0), 0);
  return `
    <div class="drawer-section-title">Pagos de hoy (${rows.length}) — Total: ${fmtMoney(total)}</div>
    <div class="data-table-wrap"><table class="data-table">
      <thead><tr><th>Factura</th><th>Método</th><th>Referencia</th><th style="text-align:right">Monto</th></tr></thead>
      <tbody>${rowsHtml}</tbody>
    </table></div>`;
}

export async function drawerBalanceMes() {
  const [resF, resP] = await Promise.all([
    fetch("/api/panels/data/facturas", { headers: getHeaders() }).then(r => r.json()).catch(() => ({})),
    fetch("/api/panels/data/pagos",    { headers: getHeaders() }).then(r => r.json()).catch(() => ({})),
  ]);

  const mes      = new Date().toISOString().slice(0, 7);
  const facturas = (resF.data || []).filter(r => (r.fecha || "").slice(0, 7) === mes);
  const pagos    = (resP.data || []).filter(r => (r.fecha || "").slice(0, 7) === mes);

  const totalFacturado = facturas.reduce((s, r) => s + (parseFloat(r.total) || 0), 0);
  const totalCobrado   = pagos.reduce((s, r) => s + (parseFloat(r.monto) || 0), 0);
  const pendiente      = totalFacturado - totalCobrado;
  const pct            = totalFacturado > 0 ? Math.round((totalCobrado / totalFacturado) * 100) : 0;

  const kpiCards = [
    { label: "Facturado este mes",   value: fmtMoney(totalFacturado), color: "var(--blue)"   },
    { label: "Cobrado este mes",     value: fmtMoney(totalCobrado),   color: "var(--green)"  },
    { label: "Pendiente de cobro",   value: fmtMoney(pendiente),      color: "var(--yellow)" },
    { label: "Facturas emitidas",    value: `${facturas.length}`,     color: "var(--text)"   },
  ].map(k => `
    <div style="background:var(--surface2);border:1px solid var(--border);border-radius:8px;padding:14px 16px;display:flex;align-items:center;justify-content:space-between;margin-bottom:8px">
      <span style="font-size:13px;color:var(--text-dim)">${k.label}</span>
      <span class="mono" style="font-size:15px;font-weight:600;color:${k.color}">${k.value}</span>
    </div>`).join("");

  const barHtml = `
    <div style="margin:16px 0 8px">
      <div style="display:flex;justify-content:space-between;font-size:11px;color:var(--text-muted);margin-bottom:4px">
        <span>Cobrado</span><span>${pct}%</span>
      </div>
      <div style="background:var(--border);border-radius:6px;height:8px;overflow:hidden">
        <div style="background:var(--green);width:${pct}%;height:100%;border-radius:6px;transition:width .4s"></div>
      </div>
    </div>`;

  return `<div class="drawer-section-title">Balance del mes</div>${kpiCards}${barHtml}`;
}

// ── Mapa de definiciones de KPI ────────────────────────────────────────────
const KPI_DEFS = {
  ventas_totales:             { label: "Ventas Totales",      color: "kpi-green",  fn: fetchKpiVentas },
  stock_critico:              { label: "Stock Crítico",       color: "kpi-red",    fn: fetchKpiStockCritico,
                                drawer: { title: "Stock Crítico",       subtitle: "Productos bajo mínimo por almacén", icon: "⚠️",  accentColor: "var(--red)",    loadFn: drawerStockBajo } },
  facturas_pendientes:        { label: "Facturas Pendientes", color: "kpi-yellow", fn: fetchKpiFacturasPend },
  ordenes_activas:            { label: "Órdenes Activas",     color: "kpi-blue",   fn: fetchKpiOrdenes,
                                drawer: { title: "Órdenes en Tránsito", subtitle: "Pendientes y aprobadas",           icon: "📦",  accentColor: "var(--blue)",   loadFn: drawerOrdenes } },
  mapa_agentes:               null,
  pedidos_hoy:                { label: "Pedidos Hoy",         color: "",           fn: fetchKpiPedidosHoy,
                                drawer: { title: "Pedidos de Hoy",      subtitle: "Detalle de pedidos registrados hoy",    icon: "🛒", accentColor: "var(--blue)",   loadFn: drawerPedidosHoy } },
  productos_mas_vendidos:     { label: "Top Producto",        color: "",           fn: fetchKpiTopProductos,
                                drawer: { title: "Top Productos",        subtitle: "Más vendidos en el mes",               icon: "🏆", accentColor: "var(--yellow)", loadFn: drawerTopProductos } },
  meta_del_mes:               { label: "Ventas del Mes",      color: "kpi-yellow", fn: fetchKpiVentas,
                                drawer: { title: "Ventas del Mes",       subtitle: "Resumen de ventas y tendencia",        icon: "📈", accentColor: "var(--green)",  loadFn: drawerVentasMes } },
  facturas_pendientes_cobro:  { label: "Pend. de Cobro",      color: "kpi-yellow", fn: fetchKpiFacturasPend,
                                drawer: { title: "Facturas Pendientes", subtitle: "Por cobrar este mes",      icon: "🧾", accentColor: "var(--yellow)", loadFn: drawerFacturasPend } },
  pagos_del_dia:              { label: "Pagos del Día",       color: "kpi-green",  fn: fetchKpiPagosHoy,
                                drawer: { title: "Pagos de Hoy",        subtitle: "Cobros registrados hoy",   icon: "💳", accentColor: "var(--green)",  loadFn: drawerPagosHoy } },
  balance_del_mes:            { label: "Balance del Mes",     color: "",           fn: fetchKpiVentas,
                                drawer: { title: "Balance del Mes",     subtitle: "Facturado vs cobrado",     icon: "📊", accentColor: "var(--blue)",   loadFn: drawerBalanceMes } },
  alertas_stock_bajo:         { label: "Alertas Stock Bajo",  color: "kpi-red",    fn: fetchKpiStockCritico,
                                drawer: { title: "Alertas de Stock",    subtitle: "Sin stock y bajo mínimo por almacén", icon: "⚠️", accentColor: "var(--red)",   loadFn: drawerStockBajo } },
  ordenes_en_transito:        { label: "Órdenes en Tránsito", color: "kpi-blue",   fn: fetchKpiOrdenes,
                                drawer: { title: "Órdenes en Tránsito", subtitle: "Pendientes y aprobadas",           icon: "📦",  accentColor: "var(--blue)",   loadFn: drawerOrdenes } },
  proveedores_activos:        { label: "Proveedores Activos", color: "",           fn: fetchKpiProveedores,
                                drawer: { title: "Proveedores Activos", subtitle: "Directorio de proveedores",        icon: "🏭",  accentColor: "var(--green)",  loadFn: drawerProveedores } },
  ingresos_vs_costos:         { label: "Ingresos del Mes",    color: "kpi-green",  fn: fetchKpiVentas },
  margen_bruto:               { label: "Tendencia Ventas",    color: "kpi-yellow", fn: fetchKpiTendencia },
  top_productos:              { label: "Top Producto",        color: "",           fn: fetchKpiTopProductos },
  tendencia_ventas:           { label: "Tendencia Ventas",    color: "",           fn: fetchKpiTendencia },
};

// ── Renderizado de KPIs dinámicos (roles con dashboard_widgets) ────────────
export async function renderKPIs(widgets) {
  const row = document.getElementById("kpiRow");
  row.innerHTML = "";
  row.style.display = "";

  for (const key of widgets) {
    const def = KPI_DEFS[key];
    if (!def) continue;

    const card = document.createElement("div");
    card.className = `kpi-card kpi-loading ${def.color}`;
    if (def.drawer) card.dataset.drawer = key;
    card.innerHTML = `
      <div class="kpi-label">${def.label}</div>
      <div class="kpi-value" id="kpi-${key}">—</div>
      <div class="kpi-sub" id="kpi-sub-${key}"></div>
    `;
    row.appendChild(card);

    if (def.drawer) {
      card.addEventListener("click", () => openDrawer(def.drawer));
    }

    if (def.fn) {
      def.fn().then(({ value, sub }) => {
        const el    = document.getElementById(`kpi-${key}`);
        const subEl = document.getElementById(`kpi-sub-${key}`);
        if (el) { el.textContent = value; card.classList.remove("kpi-loading"); }
        if (subEl && sub) subEl.textContent = sub;
      }).catch(() => {
        const el = document.getElementById(`kpi-${key}`);
        if (el) el.textContent = "—";
      });
    }
  }
}

// ── KPIs estáticos (roles sin dashboard_widgets: inventario básico) ────────
export async function initStaticKpis() {
  const elStock = document.getElementById("kpiStock");
  if (!elStock) return;  // Ya fue reemplazado por renderKPIs dinámico

  const _trend = (id, text, color) => {
    const el = document.getElementById(id);
    if (!el) return;
    el.textContent = text;
    el.style.color = color;
  };

  try {
    const today = new Date().toISOString().slice(0, 10);

    const [resumen, entRes, salRes] = await Promise.all([
      fetch("/api/v1/stock/resumen", { headers: getHeaders() }).then(r => r.ok ? r.json() : null),
      fetch("/api/movimientos/entradas", { headers: getHeaders() }).then(r => r.ok ? r.json() : null),
      fetch("/api/movimientos/salidas",  { headers: getHeaders() }).then(r => r.ok ? r.json() : null),
    ]);

    if (resumen) {
      const totalStock = resumen.data?.total_stock ?? resumen.total_stock ?? null;
      const alertas    = resumen.data?.alertas     ?? resumen.alertas     ?? 0;

      if (totalStock !== null) {
        elStock.textContent = Number(totalStock).toLocaleString();
        _trend("kpiTrendStock",
          totalStock > 0 ? "✓ inventario activo" : "⚠ sin stock",
          totalStock > 0 ? "var(--green)" : "var(--red)"
        );
      }

      const elAlertas = document.getElementById("kpiAlertas");
      if (elAlertas) {
        elAlertas.textContent = alertas;
        _trend("kpiTrendAlertas",
          alertas > 0 ? `▲ ${alertas} requieren atención` : "✓ stock saludable",
          alertas > 0 ? "var(--red)" : "var(--green)"
        );
      }
    }

    if (entRes) {
      const all   = entRes.items || entRes.data || entRes.movimientos || [];
      const hoy   = all.filter(r => (r.fecha || r.created_at || "").slice(0, 10) === today);
      const total = hoy.reduce((s, r) => s + (r.cantidad || 0), 0);
      const elEnt = document.getElementById("kpiEntradas");
      if (elEnt) elEnt.textContent = total.toLocaleString();
      _trend("kpiTrendEntradas",
        total > 0 ? `▲ ${hoy.length} movimiento${hoy.length !== 1 ? "s" : ""} hoy` : "— sin entradas hoy",
        total > 0 ? "var(--green)" : "var(--text-muted)"
      );
    }

    if (salRes) {
      const all   = salRes.items || salRes.data || salRes.movimientos || [];
      const hoy   = all.filter(r => (r.fecha || r.created_at || "").slice(0, 10) === today);
      const total = hoy.reduce((s, r) => s + (r.cantidad || 0), 0);
      const elSal = document.getElementById("kpiSalidas");
      if (elSal) elSal.textContent = total.toLocaleString();
      _trend("kpiTrendSalidas",
        total > 0 ? `▼ ${hoy.length} movimiento${hoy.length !== 1 ? "s" : ""} hoy` : "— sin salidas hoy",
        total > 0 ? "var(--red)" : "var(--text-muted)"
      );
    }
  } catch(e) {
    console.warn("[KPIs estáticos]", e.message);
  }
}
