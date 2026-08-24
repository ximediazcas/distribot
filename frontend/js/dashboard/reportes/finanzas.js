/* -- Reportes Finanzas ------------------------------------------------------ */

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

export async function renderReportesFinanzas(area) {
  showLoading(area, "Reportes Financieros");
  try {
    const [kpis, facturas, pagos] = await Promise.all([
      fetchKpisData(),
      fetchPanelData("facturas"),
      fetchPanelData("pagos"),
    ]);
    if (!kpis) throw new Error("No se pudieron cargar los KPIs");

    // ── Agrupar facturas por estado
    const facEstMap = {};
    facturas.forEach(f => { facEstMap[f.estado] = (facEstMap[f.estado] || 0) + 1; });

    // ── Agrupar facturas por estado (monto)
    const facMontoMap = {};
    facturas.forEach(f => { facMontoMap[f.estado] = (facMontoMap[f.estado] || 0) + parseFloat(f.total || 0); });

    // ── Agrupar pagos por método
    const metodoMap = {};
    pagos.forEach(p => {
      const m = p.metodo || "otro";
      metodoMap[m] = (metodoMap[m] || 0) + parseFloat(p.monto || 0);
    });

    // ── Tendencia de cobros: pagos agrupados por mes (MM/YYYY) desde fecha
    const cobrosMes = {};
    pagos.forEach(p => {
      if (!p.fecha) return;
      const key = p.fecha.slice(0, 7); // YYYY-MM
      cobrosMes[key] = (cobrosMes[key] || 0) + parseFloat(p.monto || 0);
    });
    const cobrosEntries = Object.entries(cobrosMes).sort(([a], [b]) => a.localeCompare(b)).slice(-4);

    const totalCobrado = pagos.reduce((s, p) => s + parseFloat(p.monto || 0), 0);

    area.innerHTML = `
      ${pageHeader({ title: `Reportes Financieros — ${escHtml(kpis.periodo)}`, subtitle: "Facturas, pagos y flujo de caja" })}
      <div style="padding:20px;display:flex;flex-direction:column;gap:20px">

        <!-- KPIs rápidos -->
        <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:12px">
          ${summaryCard("Total Cobrado",       fmtMoney(totalCobrado),              "pagos registrados")}
          ${summaryCard("Pend. de Cobro",      kpis.facturas_pendientes.toString(),  fmtMoney(kpis.monto_pendiente), "var(--yellow)")}
          ${summaryCard("Cobrado Hoy",         fmtMoney(kpis.pagos_hoy),            "del día",           "var(--green)")}
          ${summaryCard("Órdenes Activas",     (kpis.ordenes_pendientes||0).toString(),"pendientes/aprobadas","var(--blue)")}
        </div>

        <!-- Fila 1: Estado facturas (count) + Métodos de pago (monto) -->
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:16px">
          <div style="background:var(--surface2);border:1px solid var(--border);border-radius:10px;padding:16px;display:flex;flex-direction:column;align-items:center">
            <div style="font-size:10px;font-weight:700;text-transform:uppercase;letter-spacing:1px;color:var(--text-muted);margin-bottom:12px">Estado de Facturas (cantidad)</div>
            <div style="max-height:220px;width:100%;display:flex;align-items:center;justify-content:center"><canvas id="rf-fac-estado"></canvas></div>
          </div>
          <div style="background:var(--surface2);border:1px solid var(--border);border-radius:10px;padding:16px;display:flex;flex-direction:column;align-items:center">
            <div style="font-size:10px;font-weight:700;text-transform:uppercase;letter-spacing:1px;color:var(--text-muted);margin-bottom:12px">Métodos de Pago (monto S/)</div>
            <div style="max-height:220px;width:100%;display:flex;align-items:center;justify-content:center"><canvas id="rf-metodos"></canvas></div>
          </div>
        </div>

        <!-- Fila 2: Flujo de cobros por mes + Estado por monto -->
        <div style="display:grid;grid-template-columns:${cobrosEntries.length ? "1fr 1fr" : "1fr"};gap:16px">
          ${cobrosEntries.length ? `
          <div style="background:var(--surface2);border:1px solid var(--border);border-radius:10px;padding:16px">
            <div style="font-size:10px;font-weight:700;text-transform:uppercase;letter-spacing:1px;color:var(--text-muted);margin-bottom:12px">Cobros por Mes</div>
            <div style="max-height:220px"><canvas id="rf-cobros-mes"></canvas></div>
          </div>` : ""}
          <div style="background:var(--surface2);border:1px solid var(--border);border-radius:10px;padding:16px">
            <div style="font-size:10px;font-weight:700;text-transform:uppercase;letter-spacing:1px;color:var(--text-muted);margin-bottom:12px">Facturas por Monto (estado)</div>
            <div style="max-height:220px"><canvas id="rf-fac-monto"></canvas></div>
          </div>
        </div>

      </div>`;

    // Chart 1 — Estado facturas (donut por cantidad)
    const facEstLabels = Object.keys(facEstMap);
    if (facEstLabels.length) {
      newDashChart(area.querySelector("#rf-fac-estado"), {
        type: "doughnut",
        data: {
          labels: facEstLabels,
          datasets: [{ data: Object.values(facEstMap), backgroundColor: C.palette, borderWidth: 0 }],
        },
        options: chartOpts({ plugins: { legend: { position: "bottom", labels: { color: C.text, font: { family: FONT.body, size: 10 }, padding: 8, boxWidth: 12 } } } }),
      });
    }

    // Chart 2 — Métodos de pago (donut por monto)
    const metLabels = Object.keys(metodoMap);
    if (metLabels.length) {
      newDashChart(area.querySelector("#rf-metodos"), {
        type: "doughnut",
        data: {
          labels: metLabels,
          datasets: [{ data: Object.values(metodoMap), backgroundColor: C.palette.slice(2), borderWidth: 0 }],
        },
        options: chartOpts({ plugins: { legend: { position: "bottom", labels: { color: C.text, font: { family: FONT.body, size: 10 }, padding: 8, boxWidth: 12 } } } }),
      });
    }

    // Chart 3 — Cobros por mes (barras)
    if (cobrosEntries.length) {
      newDashChart(area.querySelector("#rf-cobros-mes"), {
        type: "bar",
        data: {
          labels: cobrosEntries.map(([k]) => { const [y,m] = k.split("-"); return `${m}/${y}`; }),
          datasets: [{
            label: "Cobrado S/",
            data: cobrosEntries.map(([,v]) => v),
            backgroundColor: C.amberBar, borderColor: C.amber, borderWidth: 1, borderRadius: 4,
          }],
        },
        options: { ...chartOpts(), scales: chartScales(v => `S/ ${Number(v).toLocaleString()}`) },
      });
    }

    // Chart 4 — Estado facturas por monto (barras)
    const facMontoLabels = Object.keys(facMontoMap);
    if (facMontoLabels.length) {
      newDashChart(area.querySelector("#rf-fac-monto"), {
        type: "bar",
        data: {
          labels: facMontoLabels,
          datasets: [{
            label: "Monto S/",
            data: Object.values(facMontoMap),
            backgroundColor: facMontoLabels.map((_, i) => C.palette[i % C.palette.length] + "99"),
            borderColor:     facMontoLabels.map((_, i) => C.palette[i % C.palette.length]),
            borderWidth: 1, borderRadius: 4,
          }],
        },
        options: { ...chartOpts({ plugins: { legend: { display: false } } }), scales: chartScales(v => `S/ ${Number(v).toLocaleString()}`) },
      });
    }
  } catch(e) { showError(area, e.message); }
}

// ── Reportes Gerencia: Ventas KPI (ventas_kpi) ────────────────────────────
