/* ── Renderer: Dashboard Principal ─────────────────────────────────────────
   Saludo + alertas + KPIs + top productos + movimientos recientes + tendencia.
──────────────────────────────────────────────────────────────────────────── */

import { escHtml } from "../utils.js";
import { getHeaders } from "../auth.js";
import {
  getPanelConfig, newDashChart, showLoading, showError,
  fmtFecha, fmtMoney, C, FONT,
} from "./shared.js";
import { fetchKpisData, drawerStockBajo, drawerOrdenes, drawerProveedores, drawerFacturasPend, drawerPedidosHoy } from "./kpis.js";
import { openDrawer } from "./drawer.js";

// ── Drawer de ventas ───────────────────────────────────────────────────────
function drawerVentas(d) {
  const rows = d.tendencia?.map(t => {
    const parts = t.periodo.split("-");
    const label = parts.length >= 2
      ? ["Ene","Feb","Mar","Abr","May","Jun","Jul","Ago","Sep","Oct","Nov","Dic"][parseInt(parts[1],10)-1] + " " + parts[0]
      : t.periodo;
    return `<tr><td class="mono">${label}</td><td class="mono" style="text-align:right;color:var(--ok)">${fmtMoney(t.ventas)}</td></tr>`;
  }).join("") || "";

  const topRows = d.top_5_productos?.map((p, i) =>
    `<tr><td class="mono" style="color:var(--ink-mute)">${i+1}</td><td style="font-weight:500">${p.nombre}</td><td class="mono" style="text-align:right;color:var(--ok)">${fmtMoney(p.ventas)}</td></tr>`
  ).join("") || "";

  return `
    ${rows ? `
      <div class="drawer-section-title">Tendencia de ventas</div>
      <div class="data-table-wrap"><table class="data-table">
        <thead><tr><th>Período</th><th style="text-align:right">Ventas</th></tr></thead>
        <tbody>${rows}</tbody>
      </table></div>` : ""}
    ${topRows ? `
      <div class="drawer-section-title">Top productos del mes</div>
      <div class="data-table-wrap"><table class="data-table">
        <thead><tr><th>#</th><th>Producto</th><th style="text-align:right">Ventas</th></tr></thead>
        <tbody>${topRows}</tbody>
      </table></div>` : ""}
    ${!rows && !topRows ? `<p style="color:var(--ink-mute);text-align:center;padding:32px 0">Sin datos de ventas</p>` : ""}`;
}

// ── Mini sparkline SVG ─────────────────────────────────────────────────────
function miniSparkline(data, color) {
  if (!data?.length || data.length < 2) return "";
  const vals = data.map(t => t.ventas);
  const max  = Math.max(...vals, 1);
  const W = 64, H = 28, n = vals.length;
  const pts = vals.map((v, i) =>
    `${Math.round((i / (n - 1)) * W)},${Math.round(H - (v / max) * H)}`
  ).join(" ");
  return `<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" fill="none" style="display:block;opacity:.75">
    <polyline points="${pts}" stroke="${color}" stroke-width="1.5" stroke-linejoin="round" stroke-linecap="round"/>
  </svg>`;
}

// ── KPI card ───────────────────────────────────────────────────────────────
function kpiCard({ label, value, sub, color, delta, spark, drawerKey }) {
  const dColor = delta?.startsWith("+") ? "var(--ok)" : delta?.startsWith("-") ? "var(--warn)" : "var(--ink-mute)";
  const attrs  = drawerKey ? `data-drawer="${drawerKey}" style="cursor:pointer"` : "";
  return `
    <div class="kpi-card" ${attrs}>
      <div style="display:flex;align-items:flex-start;justify-content:space-between;gap:8px">
        <div style="flex:1;min-width:0">
          <div class="kpi-label">${label}</div>
          <div class="kpi-value" style="margin-top:8px;color:${color}">${value}</div>
          ${sub   ? `<div class="kpi-sub" style="margin-top:6px">${sub}</div>` : ""}
          ${delta ? `<div style="font-size:10.5px;margin-top:5px;color:${dColor}">${delta} vs mes anterior</div>` : ""}
        </div>
        ${spark ? `<div style="margin-top:6px;flex-shrink:0">${spark}</div>` : ""}
      </div>
    </div>`;
}

// ── Movimientos recientes (carga asíncrona sin bloquear) ───────────────────
async function _loadMovRecientes() {
  const container = document.getElementById("movRecientesBody");
  if (!container) return;
  try {
    const [entRes, salRes] = await Promise.allSettled([
      fetch("/api/movimientos/entradas?limit=8", { headers: getHeaders() }).then(r => r.ok ? r.json() : null),
      fetch("/api/movimientos/salidas?limit=8",  { headers: getHeaders() }).then(r => r.ok ? r.json() : null),
    ]);
    const entradas = (entRes.value?.data ?? entRes.value?.items ?? []);
    const salidas  = (salRes.value?.data ?? salRes.value?.items ?? []);

    const items = [
      ...entradas.map(e => ({ ...e, _tipo: "entrada", _d: new Date(e.fecha || e.created_at) })),
      ...salidas.map(s  => ({ ...s,  _tipo: "salida",  _d: new Date(s.fecha || s.created_at) })),
    ]
    .filter(i => !isNaN(i._d))
    .sort((a, b) => b._d - a._d)
    .slice(0, 7);

    if (!items.length) {
      container.innerHTML = `<p style="padding:20px;text-align:center;color:var(--ink-mute);font-size:12px">Sin movimientos recientes</p>`;
      return;
    }

    function timeAgo(d) {
      const s = (Date.now() - d) / 1000;
      if (s < 60)    return "ahora";
      if (s < 3600)  return `${Math.floor(s/60)}m`;
      if (s < 86400) return `${Math.floor(s/3600)}h`;
      return `${Math.floor(s/86400)}d`;
    }

    container.innerHTML = items.map(item => {
      const isEnt = item._tipo === "entrada";
      const color = isEnt ? "var(--ok)" : "var(--warn)";
      const wash  = isEnt ? "var(--ok-wash)" : "var(--warn-wash)";
      const arrow = isEnt ? "↓" : "↑";
      const tipo  = isEnt ? "Entrada" : "Venta";
      const desc  = isEnt
        ? `${item.cantidad ?? ""} ${escHtml(item.producto_nombre || item.nombre || "—")}${item.proveedor ? " · " + escHtml(item.proveedor) : ""}`
        : `${escHtml(item.producto_nombre || item.nombre || "—")}${item.cliente ? " · " + escHtml(item.cliente) : ""}`;
      return `
        <div style="display:flex;align-items:flex-start;gap:10px;padding:9px 16px;border-bottom:1px solid var(--line)">
          <span style="flex-shrink:0;width:22px;height:22px;border-radius:50%;background:${wash};color:${color};display:flex;align-items:center;justify-content:center;font-size:11px;font-weight:700;margin-top:1px">${arrow}</span>
          <div style="flex:1;min-width:0">
            <div style="font-size:12.5px;color:var(--ink-2);line-height:1.4;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${desc}</div>
            <div style="font-size:10.5px;color:var(--ink-mute);margin-top:2px">${tipo} · ${timeAgo(item._d)}</div>
          </div>
        </div>`;
    }).join("") +
    `<div style="padding:8px 16px;text-align:right">
       <button type="button" id="movVerTodo" class="btn btn-sm btn-ghost"
         style="font-size:11px;color:var(--amber-deep);font-weight:600">Ver todo →</button>
     </div>`;

    // la clave de la sección varía por rol: logística usa "movimientos", admin "inv_historial"
    const verTodo = document.getElementById("movVerTodo");
    const navMov  = document.querySelector(
      '.sidebar-item[data-page="movimientos"], .sidebar-item[data-page="inv_historial"], .sidebar-item[data-page="inv_salidas"]'
    );
    if (navMov) verTodo?.addEventListener("click", () => navMov.click());
    else verTodo?.remove();
  } catch {
    const c = document.getElementById("movRecientesBody");
    if (c) c.innerHTML = `<p style="padding:20px;text-align:center;color:var(--ink-mute);font-size:12px">No disponible</p>`;
  }
}

// ── Dashboard principal ────────────────────────────────────────────────────
export async function renderDashboardPrincipal(area) {
  showLoading(area, "dashboard");
  try {
    const d = await fetchKpisData();
    if (!d) throw new Error("No se pudo cargar los KPIs");

    const config   = getPanelConfig();
    const username = config?.username || "—";
    const tenant   = config?.tenant_id || "";

    // Alertas calculadas de KPIs
    const alertas = [];
    if (d.stock_critico      > 0) alertas.push({ label:"Stock crítico",      count:d.stock_critico,      drawer:"stock_critico", color:"var(--warn)" });
    if (d.facturas_pendientes > 0) alertas.push({ label:"Facturas pendientes",count:d.facturas_pendientes,drawer:"facturas_pend", color:"var(--amber-deep)" });
    if ((d.ordenes_pendientes??0) > 0) alertas.push({ label:"OC sin aprobar",count:d.ordenes_pendientes,  drawer:"ordenes",       color:"var(--info)" });

    // Delta de ventas
    let ventasDelta = null;
    if (d.tendencia?.length >= 2) {
      const prev = d.tendencia.at(-2)?.ventas;
      const curr = d.tendencia.at(-1)?.ventas;
      if (prev && prev !== 0) {
        const pct = ((curr - prev) / prev * 100).toFixed(1);
        ventasDelta = (pct >= 0 ? "+" : "") + pct + "%";
      }
    }

    const spark    = miniSparkline(d.tendencia, "var(--amber-deep)");
    const hasTrend = d.tendencia?.length > 0;

    // Top productos
    const TOP_COLORS = [
      { bg:"var(--amber)", fg:"var(--ink)" },
      { bg:"var(--ink-faint)", fg:"var(--ink)" },
      { bg:"#a05c2a", fg:"#fff" },
      { bg:"var(--line-strong)", fg:"var(--ink-2)" },
      { bg:"var(--line-strong)", fg:"var(--ink-2)" },
      { bg:"var(--line-strong)", fg:"var(--ink-2)" },
      { bg:"var(--line-strong)", fg:"var(--ink-2)" },
      { bg:"var(--line-strong)", fg:"var(--ink-2)" },
      { bg:"var(--line-strong)", fg:"var(--ink-2)" },
      { bg:"var(--line-strong)", fg:"var(--ink-2)" },
    ];
    const topHtml = d.top_5_productos?.length
      ? (() => {
          const items  = d.top_5_productos;
          const maxVal = Math.max(...items.map(p => p.ventas || 0), 1);
          const rows   = items.map((p, i) => {
            const c   = TOP_COLORS[i] || TOP_COLORS[4];
            const pct = Math.round((p.ventas / maxVal) * 100);
            return `<tr>
              <td style="padding:9px 8px 9px 16px;width:28px">
                <span style="display:inline-flex;align-items:center;justify-content:center;width:20px;height:20px;border-radius:50%;background:${c.bg};color:${c.fg};font-size:10px;font-weight:800">${i+1}</span>
              </td>
              <td style="padding:9px 8px;font-weight:500;color:var(--ink);font-size:13px">${escHtml(p.nombre)}</td>
              <td style="padding:9px 16px 9px 8px">
                <div style="display:flex;align-items:center;gap:8px">
                  <span class="mono" style="font-size:11.5px;color:var(--ink-2);min-width:72px;text-align:right">${fmtMoney(p.ventas)}</span>
                  <div style="flex:1;min-width:40px;height:3px;background:var(--line-strong);border-radius:2px;overflow:hidden">
                    <div class="top-prod-bar-fill" style="height:100%;width:${pct}%;background:var(--amber-deep);border-radius:2px"></div>
                  </div>
                </div>
              </td>
            </tr>`;
          }).join("");
          return `<div class="dash-table-wrap"><table class="dash-table" style="font-size:13px">
            <thead><tr>
              <th style="padding:8px 8px 8px 16px;width:28px"></th>
              <th style="padding:8px">Producto</th>
              <th style="padding:8px 16px 8px 8px">Ventas</th>
            </tr></thead><tbody>${rows}</tbody>
          </table></div>`;
        })()
      : `<p style="padding:24px 16px;color:var(--ink-mute);font-size:13px;text-align:center">Sin ventas registradas este mes</p>`;

    // ── Render ─────────────────────────────────────────────────────
    area.innerHTML = `
      <!-- Greeting -->
      <div class="page-inner-header" style="flex-direction:column;align-items:flex-start;gap:4px;padding:18px 22px 14px">
        <h2 class="display-title" style="font-size:22px;color:var(--ink);margin:0">
          Hola <em class="serif-accent" style="color:var(--amber-deep)">${escHtml(username)},</em>
        </h2>
        <p style="font-size:12px;color:var(--ink-mute);margin-top:3px">
          distribuidora <strong style="color:var(--ink-2)">${escHtml(tenant)}</strong>&nbsp;·&nbsp;Sincronizado
        </p>
      </div>

      <!-- Alert banner -->
      ${alertas.length ? `
      <div style="margin:12px 20px 16px;background:var(--amber-wash);border:1px solid rgba(244,163,64,.3);border-radius:10px;padding:11px 16px;display:flex;align-items:center;gap:10px;flex-wrap:wrap">
        <span style="font-size:15px;flex-shrink:0">▣</span>
        <span class="display-title" style="font-size:13px;color:var(--ink)">
          ${alertas.reduce((s,a)=>s+a.count,0)} cosas necesitan tu atención
        </span>
        <div style="display:flex;gap:6px;flex-wrap:wrap">
          ${alertas.map(a => `<span data-drawer="${a.drawer}" class="alert-chip" style="background:var(--paper-card);border:1px solid var(--line-strong);color:${a.color}">${a.count} ${escHtml(a.label)}</span>`).join("")}
        </div>
      </div>` : ""}

      <!-- KPI row -->
      <div style="padding:0 20px;display:grid;grid-template-columns:repeat(auto-fit,minmax(155px,1fr));gap:12px">
        ${kpiCard({ label:"Ventas del Mes",     value:fmtMoney(d.ventas_total),             sub:`${d.n_pedidos} pedidos`,     color:"var(--ink)",                                            delta:ventasDelta, spark, drawerKey:"ventas" })}
        ${kpiCard({ label:"Stock Crítico",       value:d.stock_critico.toString(),            sub:"productos bajo mínimo",      color:d.stock_critico>0?"var(--warn)":"var(--ok)",             drawerKey:"stock_critico" })}
        ${kpiCard({ label:"Facturas Pendientes", value:d.facturas_pendientes.toString(),      sub:fmtMoney(d.monto_pendiente),  color:d.facturas_pendientes>0?"var(--amber-deep)":"var(--ok)",drawerKey:"facturas_pend" })}
        ${kpiCard({ label:"Órdenes Activas",     value:(d.ordenes_pendientes??0).toString(),  sub:"pendientes / aprobadas",     color:"var(--ink-2)",                                         drawerKey:"ordenes" })}
      </div>

      <!-- Dos columnas: top productos + movimientos recientes -->
      <div style="padding:14px 20px 0;display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:14px">
        <div style="background:var(--paper-card);border:1px solid var(--line);border-radius:10px;overflow:hidden">
          <div class="page-inner-header" style="padding:11px 16px">
            <span class="page-inner-title" style="font-size:11px;text-transform:uppercase;letter-spacing:1px">Top productos del mes</span>
          </div>
          ${topHtml}
        </div>
        <div style="background:var(--paper-card);border:1px solid var(--line);border-radius:10px;overflow:hidden">
          <div class="page-inner-header" style="padding:11px 16px">
            <span class="page-inner-title" style="font-size:11px;text-transform:uppercase;letter-spacing:1px">Movimientos recientes</span>
          </div>
          <div id="movRecientesBody">
            <div style="padding:20px;text-align:center;color:var(--ink-mute);font-size:12px">Cargando...</div>
          </div>
        </div>
      </div>

      <!-- Tendencia de ventas -->
      ${hasTrend ? `
      <div style="padding:14px 20px 20px">
        <div style="background:var(--paper-card);border:1px solid var(--line);border-radius:10px;overflow:hidden">
          <div class="section-title" style="padding:16px 18px 12px">Tendencia de ventas (últimos 3 meses)</div>
          <div style="padding:0 0 8px"><canvas id="dash-trend-chart"></canvas></div>
        </div>
      </div>` : ""}
    `;

    // ── Drawers ─────────────────────────────────────────────────────
    const _DRAWERS = {
      ventas:        { title:"Ventas del Mes",       subtitle:`Período ${d.periodo}`,                  icon:"📈", accentColor:"var(--ok)",        loadFn:() => Promise.resolve(drawerVentas(d)) },
      pedidos_hoy:   { title:"Pedidos de Hoy",       subtitle:"Detalle de pedidos registrados hoy",    icon:"🛒", accentColor:"var(--info)",       loadFn:drawerPedidosHoy },
      facturas_pend: { title:"Facturas Pendientes",  subtitle:"Por cobrar",                            icon:"🧾", accentColor:"var(--amber-deep)", loadFn:drawerFacturasPend },
      stock_critico: { title:"Stock Crítico",         subtitle:"Sin stock y bajo mínimo por almacén",  icon:"⚠️", accentColor:"var(--warn)",       loadFn:drawerStockBajo },
      ordenes:       { title:"Órdenes en Tránsito",  subtitle:"Pendientes y aprobadas",                icon:"📦", accentColor:"var(--info)",       loadFn:drawerOrdenes },
      proveedores:   { title:"Proveedores Activos",  subtitle:"Directorio de proveedores",             icon:"🏭", accentColor:"var(--ok)",          loadFn:drawerProveedores },
    };
    area.querySelectorAll("[data-drawer]").forEach(el => {
      const cfg = _DRAWERS[el.dataset.drawer];
      if (cfg) el.addEventListener("click", () => openDrawer(cfg));
    });

    document.getElementById("resolverAhora")?.addEventListener("click", () => {
      if (!alertas.length) return;
      const cfg = _DRAWERS[alertas[0].drawer];
      if (cfg) openDrawer(cfg);
    });

    // Widget transferencias (solo logística)
    if (config?.agent === "logistics") {
      try {
        const trfBody = await fetch("/api/transferencias", { headers: getHeaders() }).then(r => r.ok ? r.json() : null);
        const trfs    = (trfBody?.items || trfBody?.data || [])
          .sort((a,b) => new Date(b.fecha||b.created_at) - new Date(a.fecha||a.created_at))
          .slice(0,6);
        if (trfs.length) {
          const trfSec = document.createElement("div");
          trfSec.style.cssText = "padding:0 20px 20px";
          trfSec.innerHTML = `
            <div class="section-title" style="margin-bottom:10px">Transferencias Recientes</div>
            <div style="background:var(--paper-card);border:1px solid var(--line);border-radius:10px;overflow:hidden">
            ${trfs.map(t => `
              <div style="display:flex;gap:10px;padding:9px 16px;border-bottom:1px solid var(--line);font-size:12.5px;color:var(--ink-2)">
                <span style="color:var(--amber);flex-shrink:0">⇄</span>
                <span style="flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${escHtml(t.producto_nombre||t.nombre||"—")} — ${t.cantidad??""} uds</span>
                <span class="mono" style="font-size:10.5px;color:var(--ink-mute)">${fmtFecha(t.fecha||t.created_at)}</span>
              </div>`).join("")}
            </div>`;
          area.querySelector("#movRecientesBody")?.closest("div")?.parentElement?.after(trfSec);
        }
      } catch {}
    }

    // ── Chart tendencia ─────────────────────────────────────────────
    if (hasTrend) {
      const _MESES = ["Ene","Feb","Mar","Abr","May","Jun","Jul","Ago","Sep","Oct","Nov","Dic"];
      newDashChart(area.querySelector("#dash-trend-chart"), {
        type: "line",
        data: {
          labels: d.tendencia.map(t => {
            const p = t.periodo.split("-");
            return p.length >= 2 ? (_MESES[parseInt(p[1],10)-1]||t.periodo) + " " + p[0] : t.periodo;
          }),
          datasets: [{
            label: "Ventas S/",
            data: d.tendencia.map(t => t.ventas),
            borderColor:     C._light ? "#c47729" : "#f4a340",
            backgroundColor: C._light ? "rgba(196,119,41,.10)" : "rgba(244,163,64,.08)",
            fill: true, tension: 0.45,
            pointBackgroundColor: C._light ? "#c47729" : "#f4a340",
            pointBorderColor:     C._light ? "#fff" : "#0b1f3a",
            pointBorderWidth: 2, pointRadius: 5, pointHoverRadius: 7, borderWidth: 2,
          }],
        },
        options: {
          responsive: true, maintainAspectRatio: true,
          animation: { duration: 600, easing: "easeInOutQuart" },
          plugins: {
            legend: { display: false },
            tooltip: {
              backgroundColor: "#0b1f3a", titleColor: "#e2e2ec", bodyColor: "#f4a340",
              padding: 10, displayColors: false,
              callbacks: {
                title: ctx => ctx[0].label,
                label: ctx => "S/ " + ctx.parsed.y.toLocaleString("es-PE", { minimumFractionDigits: 2 }),
              },
            },
          },
          scales: {
            x: { ticks: { color: C.textMuted, font: { size:11, family:FONT.body } }, grid: { display:false }, border: { display:false } },
            y: { ticks: { color: C.textMuted, font: { size:10, family:FONT.mono }, callback: v => "S/ " + v.toLocaleString("es-PE"), maxTicksLimit:5 }, grid: { color:C.grid }, border: { display:false } },
          },
        },
      });
    }

    // Movimientos recientes en background (sin bloquear el render)
    _loadMovRecientes();

  } catch(e) { showError(area, e.message); }
}
