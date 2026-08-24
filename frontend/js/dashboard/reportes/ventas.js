/* -- Reportes Ventas -------------------------------------------------------- */

import { escHtml } from '../../utils.js';
import { getHeaders } from '../../auth.js';
import {
  getPanelConfig,
  newDashChart,
  showLoading, showError, pageHeader,
  table, fmtMoney, summaryCard,
  fetchPanelData,
  C, chartOpts, chartScales, FONT,
} from '../shared.js';
import { fetchKpisData, drawerPedidosHoy, drawerTopProductos, drawerVentasMes, drawerFacturasPend } from '../kpis.js';
import { openDrawer } from '../drawer.js';

export async function renderReportesVentas(area) {
  showLoading(area, "Mis Reportes");
  try {
    const [kpis, pedidos, clientes] = await Promise.all([
      fetchKpisData(),
      fetchPanelData("pedidos"),
      fetchPanelData("clientes"),
    ]);
    if (!kpis) throw new Error("No se pudieron cargar los KPIs");

    // ── Agrupar estado de pedidos
    const estadosMap = {};
    pedidos.forEach(p => { estadosMap[p.estado] = (estadosMap[p.estado] || 0) + 1; });
    const estadosLabels = Object.keys(estadosMap);
    const estadosData   = Object.values(estadosMap);

    // ── Top clientes (máx. 8)
    const topClientes = clientes.slice(0, 8);

    area.innerHTML = `
      ${pageHeader({ title: `Mis Reportes — ${escHtml(kpis.periodo)}`, subtitle: "Ventas, clientes y estado de pedidos" })}
      <div style="padding:20px;display:flex;flex-direction:column;gap:20px">

        <!-- KPIs rápidos -->
        <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:12px">
          ${summaryCard("Ventas del Mes",  fmtMoney(kpis.ventas_total),            `${kpis.n_pedidos} pedidos`,   "var(--green)",  null, "ventas_mes")}
          ${summaryCard("Pedidos Hoy",     (kpis.pedidos_hoy ?? 0).toString(),      "del día",                    "var(--blue)",   null, "pedidos_hoy")}
          ${summaryCard("Top Producto",    escHtml(kpis.top_5_productos?.[0]?.nombre || "—"),"líder del mes",              "var(--green)",  null, "top_productos")}
          ${summaryCard("Pend. Cobro",     kpis.facturas_pendientes.toString(),     fmtMoney(kpis.monto_pendiente),"var(--yellow)", null, "pend_cobro")}
        </div>

        <!-- Fila 1: Tendencia + Estado pedidos -->
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:16px">
          <div style="background:var(--surface2);border:1px solid var(--border);border-radius:10px;padding:16px">
            <div style="font-size:10px;font-weight:700;text-transform:uppercase;letter-spacing:1px;color:var(--text-muted);margin-bottom:12px">Tendencia de Ventas (3 meses)</div>
            <div style="max-height:220px"><canvas id="rv-trend"></canvas></div>
          </div>
          <div style="background:var(--surface2);border:1px solid var(--border);border-radius:10px;padding:16px;display:flex;flex-direction:column;align-items:center">
            <div style="font-size:10px;font-weight:700;text-transform:uppercase;letter-spacing:1px;color:var(--text-muted);margin-bottom:12px">Estado de Pedidos</div>
            <div style="max-height:220px;width:100%;display:flex;align-items:center;justify-content:center"><canvas id="rv-estados"></canvas></div>
          </div>
        </div>

        <!-- Fila 2: Top clientes -->
        ${topClientes.length ? `
        <div style="background:var(--surface2);border:1px solid var(--border);border-radius:10px;padding:16px">
          <div style="font-size:10px;font-weight:700;text-transform:uppercase;letter-spacing:1px;color:var(--text-muted);margin-bottom:12px">Top Clientes por Compras</div>
          <div style="max-height:260px"><canvas id="rv-clientes"></canvas></div>
        </div>` : ""}

        <!-- Fila 3: Top productos tabla -->
        ${kpis.top_5_productos?.length ? `
        <div>
          <h4 style="font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:.8px;color:var(--text-muted);margin:0 0 10px">Top Productos del Mes</h4>
          ${table(
            [{ key:"pos", label:"#" },{ key:"nombre", label:"Producto" },{ key:"ventas", label:"Ventas" }],
            kpis.top_5_productos.map((p,i) => ({ pos: i+1, nombre: p.nombre, ventas: fmtMoney(p.ventas) })),
            "Sin datos"
          )}
        </div>` : ""}
      </div>`;

    // Drawers de KPI cards
    const _RV_DRAWERS = {
      ventas_mes:   { title: "Ventas del Mes",        subtitle: "Resumen de ventas y tendencia",      icon: "📈", accentColor: "var(--green)",  loadFn: drawerVentasMes },
      pedidos_hoy:  { title: "Pedidos de Hoy",        subtitle: "Detalle de pedidos registrados hoy", icon: "🛒", accentColor: "var(--blue)",   loadFn: drawerPedidosHoy },
      top_productos: { title: "Top Productos",         subtitle: "Más vendidos en el mes",             icon: "🏆", accentColor: "var(--yellow)", loadFn: drawerTopProductos },
      pend_cobro:   { title: "Facturas Pendientes",   subtitle: "Por cobrar",                         icon: "🧾", accentColor: "var(--yellow)", loadFn: drawerFacturasPend },
    };
    area.querySelectorAll("[data-drawer]").forEach(card => {
      const cfg = _RV_DRAWERS[card.dataset.drawer];
      if (cfg) card.addEventListener("click", () => openDrawer(cfg));
    });

    // Chart 1 — Tendencia de ventas (barras)
    if (kpis.tendencia?.length) {
      newDashChart(area.querySelector("#rv-trend"), {
        type: "bar",
        data: {
          labels: kpis.tendencia.map(t => t.periodo),
          datasets: [{
            label: "Ventas S/",
            data: kpis.tendencia.map(t => t.ventas),
            backgroundColor: C.amberBar, borderColor: C.amber, borderWidth: 1, borderRadius: 4,
          }],
        },
        options: { ...chartOpts(), scales: chartScales(v => `S/ ${Number(v).toLocaleString()}`) },
      });
    }

    // Chart 2 — Estado de pedidos (donut)
    if (estadosLabels.length) {
      newDashChart(area.querySelector("#rv-estados"), {
        type: "doughnut",
        data: {
          labels: estadosLabels,
          datasets: [{ data: estadosData, backgroundColor: C.palette, borderWidth: 0 }],
        },
        options: { ...chartOpts({ plugins: { legend: { position: "bottom", labels: { color: C.text, font: { family: FONT.body, size: 10 }, padding: 8, boxWidth: 12 } } } }) },
      });
    }

    // Chart 3 — Top clientes (barras horizontales)
    if (topClientes.length) {
      newDashChart(area.querySelector("#rv-clientes"), {
        type: "bar",
        data: {
          labels: topClientes.map(c => (c.cliente || "—").slice(0, 22)),
          datasets: [{
            label: "Total compras S/",
            data: topClientes.map(c => parseFloat(c.total_compras || 0)),
            backgroundColor: topClientes.map((_, i) => C.palette[i % C.palette.length] + "99"),
            borderColor:     topClientes.map((_, i) => C.palette[i % C.palette.length]),
            borderWidth: 1, borderRadius: 4,
          }],
        },
        options: {
          indexAxis: "y",
          ...chartOpts({ plugins: { legend: { display: false } } }),
          scales: chartScales(v => `S/ ${Number(v).toLocaleString()}`),
        },
      });
    }
  } catch(e) { showError(area, e.message); }
}

// ── Reportes Finanzas ─────────────────────────────────────────────────────
