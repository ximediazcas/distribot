/* -- Reportes Gerencia (ventas_kpi, costos, comparativa) -------------------- */

import { escHtml } from '../../utils.js';
import { getHeaders } from '../../auth.js';
import {
  getPanelConfig,
  newDashChart,
  showLoading, showError, showToast, pageHeader,
  table, fmtMoney, summaryCard,
  fetchPanelData,
  C, chartOpts, chartScales, FONT,
} from '../shared.js';
import { fetchKpisData, drawerPedidosHoy, drawerTopProductos, drawerVentasMes, drawerFacturasPend } from '../kpis.js';
import { openDrawer } from '../drawer.js';

export async function renderReportesVentasPeriodo(area) {
  showLoading(area, "Reportes Ejecutivos");
  try {
    const [kpis, facturas, ordenes] = await Promise.all([
      fetchKpisData(),
      fetchPanelData("facturas"),
      fetchPanelData("ordenes-compra"),
    ]);
    if (!kpis) throw new Error("No se pudieron cargar los KPIs");

    // ── Donut estado facturas
    const facEstMap = {};
    facturas.forEach(f => { facEstMap[f.estado] = (facEstMap[f.estado] || 0) + 1; });

    // ── Costos: total de órdenes de compra por mes
    const costosMes = {};
    ordenes.forEach(o => {
      if (!o.fecha_creacion) return;
      const key = o.fecha_creacion.slice(0, 7);
      costosMes[key] = (costosMes[key] || 0) + parseFloat(o.total || 0);
    });

    // ── Alinear costos con la tendencia de ventas
    const mesesLabels = kpis.tendencia?.map(t => {
      const [m, y] = t.periodo.split("/");
      return `${y}-${m}`;
    }) || [];
    const costosAlineados = mesesLabels.map(k => costosMes[k] || 0);

    // ── Margen estimado por mes
    const margenData = kpis.tendencia?.map((t, i) => {
      const costo = costosAlineados[i] || 0;
      return costo > 0 ? parseFloat((((t.ventas - costo) / t.ventas) * 100).toFixed(1)) : null;
    }) || [];

    area.innerHTML = `
      ${pageHeader({ title: `Reportes Ejecutivos — ${escHtml(kpis.periodo)}`, subtitle: "KPIs de ventas, compras y rentabilidad" })}
      <div style="padding:20px;display:flex;flex-direction:column;gap:20px">

        <!-- KPIs ejecutivos -->
        <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:12px">
          ${summaryCard("Ventas del Mes",   fmtMoney(kpis.ventas_total),              `${kpis.n_pedidos} pedidos`)}
          ${summaryCard("Pend. de Cobro",   kpis.facturas_pendientes.toString(),       fmtMoney(kpis.monto_pendiente), "var(--yellow)")}
          ${summaryCard("Stock Crítico",    kpis.stock_critico.toString(),             "requieren reposición", "var(--red)")}
          ${summaryCard("Órdenes Activas",  (kpis.ordenes_pendientes||0).toString(),   "pendientes/aprobadas", "var(--blue)")}
          ${summaryCard("Proveedores",      (kpis.proveedores_activos||0).toString(),  "activos")}
        </div>

        <!-- Fila 1: Ventas vs Costos (barras agrupadas) + Margen % (línea) -->
        ${kpis.tendencia?.length ? `
        <div style="display:grid;grid-template-columns:3fr 2fr;gap:16px">
          <div style="background:var(--surface2);border:1px solid var(--border);border-radius:10px;padding:16px">
            <div style="font-size:10px;font-weight:700;text-transform:uppercase;letter-spacing:1px;color:var(--text-muted);margin-bottom:12px">Ventas vs Costos (últimos 3 meses)</div>
            <div style="max-height:230px"><canvas id="rg-ventas-costos"></canvas></div>
          </div>
          <div style="background:var(--surface2);border:1px solid var(--border);border-radius:10px;padding:16px">
            <div style="font-size:10px;font-weight:700;text-transform:uppercase;letter-spacing:1px;color:var(--text-muted);margin-bottom:12px">Margen Bruto Estimado %</div>
            <div style="max-height:230px"><canvas id="rg-margen"></canvas></div>
          </div>
        </div>` : ""}

        <!-- Fila 2: Top productos + Estado facturas -->
        <div style="display:grid;grid-template-columns:${kpis.top_5_productos?.length ? "1fr 1fr" : "1fr"};gap:16px">
          ${kpis.top_5_productos?.length ? `
          <div style="background:var(--surface2);border:1px solid var(--border);border-radius:10px;padding:16px">
            <div style="font-size:10px;font-weight:700;text-transform:uppercase;letter-spacing:1px;color:var(--text-muted);margin-bottom:12px">Top Productos por Venta</div>
            <div style="max-height:240px"><canvas id="rg-top-prod"></canvas></div>
          </div>` : ""}
          <div style="background:var(--surface2);border:1px solid var(--border);border-radius:10px;padding:16px;display:flex;flex-direction:column;align-items:center">
            <div style="font-size:10px;font-weight:700;text-transform:uppercase;letter-spacing:1px;color:var(--text-muted);margin-bottom:12px">Estado de Facturas</div>
            <div style="max-height:240px;width:100%;display:flex;align-items:center;justify-content:center"><canvas id="rg-fac-estado"></canvas></div>
          </div>
        </div>

        <!-- Exportar Reporte -->
        <div style="background:var(--surface2);border:1px solid var(--border);border-radius:10px;padding:16px">
          <div style="font-size:10px;font-weight:700;text-transform:uppercase;letter-spacing:1px;color:var(--text-muted);margin-bottom:12px">Exportar Reporte</div>
          <div style="display:flex;flex-wrap:wrap;gap:12px;align-items:flex-end">
            <label style="font-size:11px;color:var(--text-muted);display:flex;flex-direction:column;gap:4px">Tipo
              <select id="rg-exp-tipo" style="background:var(--bg);border:1px solid var(--border);color:var(--text);border-radius:6px;padding:6px 10px;font-size:12px">
                <option value="ventas">Ventas / KPIs</option>
                <option value="inventario">Inventario / Cartera</option>
                <option value="finanzas">Finanzas</option>
              </select>
            </label>
            <label style="font-size:11px;color:var(--text-muted);display:flex;flex-direction:column;gap:4px">Formato
              <select id="rg-exp-fmt" style="background:var(--bg);border:1px solid var(--border);color:var(--text);border-radius:6px;padding:6px 10px;font-size:12px">
                <option value="excel">Excel (.xlsx)</option>
                <option value="pdf">PDF</option>
              </select>
            </label>
            <label style="font-size:11px;color:var(--text-muted);display:flex;flex-direction:column;gap:4px">Desde
              <input type="date" id="rg-exp-desde" style="background:var(--bg);border:1px solid var(--border);color:var(--text);border-radius:6px;padding:6px 10px;font-size:12px">
            </label>
            <label style="font-size:11px;color:var(--text-muted);display:flex;flex-direction:column;gap:4px">Hasta
              <input type="date" id="rg-exp-hasta" style="background:var(--bg);border:1px solid var(--border);color:var(--text);border-radius:6px;padding:6px 10px;font-size:12px">
            </label>
            <button id="rg-exp-btn" class="btn-primary" style="padding:7px 18px;font-size:12px">↓ Descargar</button>
          </div>
          <div id="rg-exp-err" style="color:var(--red);font-size:11px;margin-top:8px;display:none"></div>
        </div>

      </div>`;

    // Chart 1 — Ventas vs Costos (barras agrupadas)
    if (kpis.tendencia?.length) {
      newDashChart(area.querySelector("#rg-ventas-costos"), {
        type: "bar",
        data: {
          labels: kpis.tendencia.map(t => t.periodo),
          datasets: [
            {
              label: "Ventas S/",
              data: kpis.tendencia.map(t => t.ventas),
              backgroundColor: C.amberBar, borderColor: C.amber, borderWidth: 1, borderRadius: 4,
            },
            {
              label: "Costos S/",
              data: costosAlineados,
              backgroundColor: "rgba(244,112,103,.5)", borderColor: C.red, borderWidth: 1, borderRadius: 4,
            },
          ],
        },
        options: { ...chartOpts(), scales: chartScales(v => `S/ ${Number(v).toLocaleString()}`) },
      });
    }

    // Chart 2 — Margen bruto % (línea)
    const margenValidos = margenData.filter(v => v !== null);
    if (kpis.tendencia?.length && margenValidos.length) {
      newDashChart(area.querySelector("#rg-margen"), {
        type: "line",
        data: {
          labels: kpis.tendencia.map(t => t.periodo),
          datasets: [{
            label: "Margen %",
            data: margenData,
            borderColor: C.yellow, backgroundColor: "rgba(232,197,122,.15)",
            borderWidth: 2, pointRadius: 5, pointBackgroundColor: C.yellow,
            tension: 0.3, fill: true,
          }],
        },
        options: {
          ...chartOpts(),
          scales: chartScales(v => `${v}%`),
          spanGaps: true,
        },
      });
    } else if (kpis.tendencia?.length) {
      // Sin datos de costos → mostrar solo tendencia de ventas
      newDashChart(area.querySelector("#rg-margen"), {
        type: "line",
        data: {
          labels: kpis.tendencia.map(t => t.periodo),
          datasets: [{
            label: "Ventas S/",
            data: kpis.tendencia.map(t => t.ventas),
            borderColor: C.amber, backgroundColor: C.amberBg,
            borderWidth: 2, pointRadius: 5, pointBackgroundColor: C.amber,
            tension: 0.3, fill: true,
          }],
        },
        options: { ...chartOpts(), scales: chartScales(v => `S/ ${Number(v).toLocaleString()}`) },
      });
    }

    // Chart 3 — Top productos (barras horizontales)
    if (kpis.top_5_productos?.length) {
      newDashChart(area.querySelector("#rg-top-prod"), {
        type: "bar",
        data: {
          labels: kpis.top_5_productos.map(p => p.nombre.length > 18 ? p.nombre.slice(0,16)+"…" : p.nombre),
          datasets: [{
            label: "Ventas S/",
            data: kpis.top_5_productos.map(p => p.ventas),
            backgroundColor: kpis.top_5_productos.map((_, i) => C.palette[i % C.palette.length] + "99"),
            borderColor:     kpis.top_5_productos.map((_, i) => C.palette[i % C.palette.length]),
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

    // Chart 4 — Estado facturas (donut)
    const facEstLabels = Object.keys(facEstMap);
    if (facEstLabels.length) {
      newDashChart(area.querySelector("#rg-fac-estado"), {
        type: "doughnut",
        data: {
          labels: facEstLabels,
          datasets: [{ data: Object.values(facEstMap), backgroundColor: C.palette, borderWidth: 0 }],
        },
        options: chartOpts({ plugins: { legend: { position: "bottom", labels: { color: C.text, font: { family: FONT.body, size: 10 }, padding: 8, boxWidth: 12 } } } }),
      });
    }

    // Botón de exportación
    area.querySelector("#rg-exp-btn")?.addEventListener("click", async () => {
      const tipo   = area.querySelector("#rg-exp-tipo").value;
      const fmt    = area.querySelector("#rg-exp-fmt").value;
      const desde  = area.querySelector("#rg-exp-desde").value;
      const hasta  = area.querySelector("#rg-exp-hasta").value;
      const errEl  = area.querySelector("#rg-exp-err");
      errEl.style.display = "none";

      if (!desde || !hasta) {
        errEl.textContent = "Selecciona el rango de fechas.";
        errEl.style.display = "block";
        return;
      }

      const btn = area.querySelector("#rg-exp-btn");
      btn.disabled = true;
      btn.textContent = "Generando...";

      try {
        const r = await fetch("/api/reportes/generar", {
          method: "POST",
          headers: { ...getHeaders(), "Content-Type": "application/json" },
          body: JSON.stringify({ tipo, formato: fmt, fecha_desde: desde, fecha_hasta: hasta }),
        });
        if (!r.ok) {
          const msg = await r.json().then(b => b.detail || b.message).catch(() => `HTTP ${r.status}`);
          throw new Error(typeof msg === "string" ? msg : JSON.stringify(msg));
        }
        const blob = await r.blob();
        const url  = URL.createObjectURL(blob);
        const a    = document.createElement("a");
        a.href     = url;
        a.download = `reporte_${tipo}_${desde}_${hasta}.${fmt === "excel" ? "xlsx" : "pdf"}`;
        a.click();
        URL.revokeObjectURL(url);
        showToast("Reporte descargado correctamente", "success");
      } catch (err) {
        errEl.textContent = err.message;
        errEl.style.display = "block";
      } finally {
        btn.disabled = false;
        btn.textContent = "↓ Descargar";
      }
    });
  } catch(e) { showError(area, e.message); }
}

// ── Reportes Gerencia: Costos y Márgenes (costos) ─────────────────────────
export async function renderReportesCostosMargenes(area) {
  showLoading(area, "Costos y Márgenes");
  try {
    const [productos, ordenes] = await Promise.all([
      fetchPanelData("productos"),
      fetchPanelData("ordenes-compra"),
    ]);

    const _MESES = ["Ene","Feb","Mar","Abr","May","Jun","Jul","Ago","Sep","Oct","Nov","Dic"];

    // ── KPIs de costos
    const costoTotal = ordenes.reduce((s, o) => s + parseFloat(o.total || 0), 0);

    // Márgenes por producto (precio_venta - precio_compra)
    const prodsConMargen = productos
      .filter(p => p.precio_compra > 0 && p.precio_venta > 0)
      .map(p => ({
        nombre: p.nombre,
        costo: parseFloat(p.precio_compra),
        precio: parseFloat(p.precio_venta),
        margen_s: parseFloat(p.precio_venta) - parseFloat(p.precio_compra),
        margen_pct: (((parseFloat(p.precio_venta) - parseFloat(p.precio_compra)) / parseFloat(p.precio_venta)) * 100),
      }))
      .sort((a, b) => b.margen_pct - a.margen_pct);

    const margenProm = prodsConMargen.length
      ? prodsConMargen.reduce((s, p) => s + p.margen_pct, 0) / prodsConMargen.length
      : 0;
    const prodMayorMargen = prodsConMargen[0];
    const prodMenorMargen = prodsConMargen[prodsConMargen.length - 1];

    // Costos por mes (últimos 6)
    const costosMes = {};
    ordenes.forEach(o => {
      if (!o.fecha_creacion) return;
      const key = o.fecha_creacion.slice(0, 7);
      costosMes[key] = (costosMes[key] || 0) + parseFloat(o.total || 0);
    });
    const costosMesEntries = Object.entries(costosMes).sort(([a],[b]) => a.localeCompare(b)).slice(-6);

    // Top 10 productos por análisis precio
    const top10 = prodsConMargen.slice(0, 10);

    area.innerHTML = `
      ${pageHeader({ title: "Costos y Márgenes", subtitle: "Análisis de precios y rentabilidad por producto" })}
      <div style="padding:20px;display:flex;flex-direction:column;gap:20px">

        <!-- KPIs -->
        <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:12px">
          ${summaryCard("Costo Total Compras", fmtMoney(costoTotal), `${ordenes.length} órdenes`)}
          ${summaryCard("Margen Bruto Prom.", margenProm.toFixed(1) + "%", `${prodsConMargen.length} productos`, "var(--green)")}
          ${prodMayorMargen ? summaryCard("Mayor Margen", prodMayorMargen.margen_pct.toFixed(1) + "%", prodMayorMargen.nombre.slice(0,22), "var(--blue)") : ""}
          ${prodMenorMargen && prodMenorMargen !== prodMayorMargen ? summaryCard("Menor Margen", prodMenorMargen.margen_pct.toFixed(1) + "%", prodMenorMargen.nombre.slice(0,22), "var(--red)") : ""}
        </div>

        <!-- Gráficos -->
        <div style="display:grid;grid-template-columns:3fr 2fr;gap:16px">
          ${top10.length ? `
          <div style="background:var(--surface2);border:1px solid var(--border);border-radius:10px;padding:16px">
            <div style="font-size:10px;font-weight:700;text-transform:uppercase;letter-spacing:1px;color:var(--text-muted);margin-bottom:12px">Costo vs Precio de Venta — Top 10 Productos</div>
            <div style="max-height:260px"><canvas id="cm-costo-precio"></canvas></div>
          </div>` : ""}
          ${costosMesEntries.length ? `
          <div style="background:var(--surface2);border:1px solid var(--border);border-radius:10px;padding:16px">
            <div style="font-size:10px;font-weight:700;text-transform:uppercase;letter-spacing:1px;color:var(--text-muted);margin-bottom:12px">Evolución de Costos por Mes</div>
            <div style="max-height:260px"><canvas id="cm-costos-mes"></canvas></div>
          </div>` : ""}
        </div>

        <!-- Tabla de márgenes -->
        ${top10.length ? `
        <div style="background:var(--surface2);border:1px solid var(--border);border-radius:10px;padding:16px">
          <div style="font-size:10px;font-weight:700;text-transform:uppercase;letter-spacing:1px;color:var(--text-muted);margin-bottom:12px">Análisis de Márgenes por Producto</div>
          <div style="overflow-x:auto">
            <table class="data-table" style="width:100%">
              <thead><tr>
                <th>Producto</th><th>Costo Unit.</th><th>Precio Venta</th><th>Margen S/</th><th>Margen %</th>
              </tr></thead>
              <tbody>
                ${top10.map(p => `<tr>
                  <td>${p.nombre}</td>
                  <td class="mono">${fmtMoney(p.costo)}</td>
                  <td class="mono">${fmtMoney(p.precio)}</td>
                  <td class="mono" style="color:${p.margen_s >= 0 ? "var(--green)" : "var(--red)"}">${fmtMoney(p.margen_s)}</td>
                  <td class="mono" style="color:${p.margen_pct >= 20 ? "var(--green)" : p.margen_pct >= 10 ? "var(--yellow)" : "var(--red)"}">${p.margen_pct.toFixed(1)}%</td>
                </tr>`).join("")}
              </tbody>
            </table>
          </div>
        </div>` : `<p style="color:var(--text-muted);text-align:center;padding:24px">Sin datos de precios registrados</p>`}

      </div>`;

    // Chart 1 — Costo vs Precio (barras agrupadas horizontales)
    if (top10.length) {
      newDashChart(area.querySelector("#cm-costo-precio"), {
        type: "bar",
        data: {
          labels: top10.map(p => p.nombre.length > 20 ? p.nombre.slice(0,18) + "…" : p.nombre),
          datasets: [
            { label: "Costo Unit.", data: top10.map(p => p.costo), backgroundColor: "rgba(244,112,103,.5)", borderColor: C.red, borderWidth: 1, borderRadius: 3 },
            { label: "Precio Venta", data: top10.map(p => p.precio), backgroundColor: C.amberBar, borderColor: C.amber, borderWidth: 1, borderRadius: 3 },
          ],
        },
        options: {
          indexAxis: "y",
          ...chartOpts(),
          scales: chartScales(v => `S/ ${Number(v).toLocaleString()}`),
        },
      });
    }

    // Chart 2 — Evolución costos por mes (área)
    if (costosMesEntries.length) {
      newDashChart(area.querySelector("#cm-costos-mes"), {
        type: "line",
        data: {
          labels: costosMesEntries.map(([k]) => { const p = k.split("-"); return _MESES[parseInt(p[1],10)-1] || k; }),
          datasets: [{
            label: "Costos S/",
            data: costosMesEntries.map(([, v]) => v),
            borderColor: C.red, backgroundColor: "rgba(244,112,103,0.15)",
            fill: true, tension: 0.4, pointRadius: 4, pointBackgroundColor: C.red, borderWidth: 2,
          }],
        },
        options: {
          ...chartOpts({ plugins: { legend: { display: false } } }),
          scales: chartScales(v => `S/ ${Number(v).toLocaleString()}`),
          animation: { duration: 600, easing: "easeInOutQuart" },
        },
      });
    }

  } catch(e) { showError(area, e.message); }
}

// ── Reportes Gerencia: Comparativa por Área (comparativa) ─────────────────
export async function renderReportesComparativa(area) {
  showLoading(area, "Comparativa por Área");
  try {
    const [pedidos, facturas, ordenes] = await Promise.all([
      fetchPanelData("pedidos"),
      fetchPanelData("facturas"),
      fetchPanelData("ordenes-compra"),
    ]);

    // ── Agrupar pedidos por estado
    const pedEstMap = {};
    pedidos.forEach(p => { pedEstMap[p.estado] = (pedEstMap[p.estado] || 0) + 1; });

    // ── Agrupar facturas por estado
    const facEstMap = {};
    facturas.forEach(f => { facEstMap[f.estado] = (facEstMap[f.estado] || 0) + 1; });

    // ── Agrupar órdenes por estado
    const ordEstMap = {};
    ordenes.forEach(o => { ordEstMap[o.estado] = (ordEstMap[o.estado] || 0) + 1; });

    // ── KPIs
    const totalVentas   = pedidos.reduce((s, p) => s + parseFloat(p.total || 0), 0);
    const totalFacturado = facturas.reduce((s, f) => s + parseFloat(f.total || 0), 0);
    const totalCompras  = ordenes.reduce((s, o) => s + parseFloat(o.total || 0), 0);
    const balance       = totalVentas - totalCompras;

    // Área con más actividad
    const estadoMasPedidos = Object.entries(pedEstMap).sort(([,a],[,b]) => b - a)[0];
    const estadoMasOrdenes = Object.entries(ordEstMap).sort(([,a],[,b]) => b - a)[0];

    // ── Agrupar por mes para comparativa
    const ventasMes = {}, comprasMes = {}, facturaMes = {};
    const _toMesKey = (str) => str ? str.slice(0, 7) : null;
    pedidos.forEach(p => { const k = _toMesKey(p.fecha); if (k) ventasMes[k] = (ventasMes[k] || 0) + parseFloat(p.total || 0); });
    ordenes.forEach(o => { const k = _toMesKey(o.fecha_creacion); if (k) comprasMes[k] = (comprasMes[k] || 0) + parseFloat(o.total || 0); });
    facturas.forEach(f => { const k = _toMesKey(f.fecha); if (k) facturaMes[k] = (facturaMes[k] || 0) + parseFloat(f.total || 0); });

    const allMeses = [...new Set([...Object.keys(ventasMes), ...Object.keys(comprasMes), ...Object.keys(facturaMes)])].sort().slice(-6);
    const _MESES = ["Ene","Feb","Mar","Abr","May","Jun","Jul","Ago","Sep","Oct","Nov","Dic"];

    // ── Tabla comparativa: módulo | n_ops | valor_total
    const resumen = [
      { modulo: "Ventas (Pedidos)", n_ops: pedidos.length, valor: totalVentas, estado_top: estadoMasPedidos ? `${estadoMasPedidos[0]}: ${estadoMasPedidos[1]}` : "—" },
      { modulo: "Facturación",      n_ops: facturas.length, valor: totalFacturado, estado_top: Object.entries(facEstMap).sort(([,a],[,b]) => b-a)[0] ? `${Object.entries(facEstMap).sort(([,a],[,b]) => b-a)[0][0]}: ${Object.entries(facEstMap).sort(([,a],[,b]) => b-a)[0][1]}` : "—" },
      { modulo: "Compras (Órdenes)", n_ops: ordenes.length, valor: totalCompras, estado_top: estadoMasOrdenes ? `${estadoMasOrdenes[0]}: ${estadoMasOrdenes[1]}` : "—" },
    ];

    area.innerHTML = `
      ${pageHeader({ title: "Comparativa por Área", subtitle: "Ventas, compras y cobranza en el período" })}
      <div style="padding:20px;display:flex;flex-direction:column;gap:20px">

        <!-- KPIs -->
        <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:12px">
          ${summaryCard("Total Ventas",      fmtMoney(totalVentas),    `${pedidos.length} pedidos`, "var(--green)")}
          ${summaryCard("Total Facturado",   fmtMoney(totalFacturado), `${facturas.length} facturas`, "var(--blue)")}
          ${summaryCard("Total Compras",     fmtMoney(totalCompras),   `${ordenes.length} órdenes`)}
          ${summaryCard("Balance Neto",      fmtMoney(balance),        "ventas − compras", balance >= 0 ? "var(--green)" : "var(--red)")}
        </div>

        <!-- Gráficos -->
        <div style="display:grid;grid-template-columns:3fr 2fr;gap:16px">
          ${allMeses.length ? `
          <div style="background:var(--surface2);border:1px solid var(--border);border-radius:10px;padding:16px">
            <div style="font-size:10px;font-weight:700;text-transform:uppercase;letter-spacing:1px;color:var(--text-muted);margin-bottom:12px">Ventas vs Compras vs Facturación por Mes</div>
            <div style="max-height:260px"><canvas id="comp-evolucion"></canvas></div>
          </div>` : ""}
          <div style="background:var(--surface2);border:1px solid var(--border);border-radius:10px;padding:16px;display:flex;flex-direction:column;align-items:center">
            <div style="font-size:10px;font-weight:700;text-transform:uppercase;letter-spacing:1px;color:var(--text-muted);margin-bottom:12px">Estado de Pedidos</div>
            <div style="max-height:260px;width:100%;display:flex;align-items:center;justify-content:center"><canvas id="comp-ped-estado"></canvas></div>
          </div>
        </div>

        <!-- Tabla resumen -->
        <div style="background:var(--surface2);border:1px solid var(--border);border-radius:10px;padding:16px">
          <div style="font-size:10px;font-weight:700;text-transform:uppercase;letter-spacing:1px;color:var(--text-muted);margin-bottom:12px">Resumen por Módulo</div>
          <div style="overflow-x:auto">
            <table class="data-table" style="width:100%">
              <thead><tr><th>Módulo</th><th>N° Operaciones</th><th>Valor Total</th><th>Estado Predominante</th></tr></thead>
              <tbody>
                ${resumen.map(r => `<tr>
                  <td>${r.modulo}</td>
                  <td class="mono">${r.n_ops}</td>
                  <td class="mono">${fmtMoney(r.valor)}</td>
                  <td style="font-size:12px;color:var(--text-muted)">${r.estado_top}</td>
                </tr>`).join("")}
              </tbody>
            </table>
          </div>
        </div>

      </div>`;

    // Chart 1 — Evolución por mes (barras agrupadas)
    if (allMeses.length) {
      newDashChart(area.querySelector("#comp-evolucion"), {
        type: "bar",
        data: {
          labels: allMeses.map(k => { const p = k.split("-"); return _MESES[parseInt(p[1],10)-1] || k; }),
          datasets: [
            { label: "Ventas", data: allMeses.map(k => ventasMes[k] || 0), backgroundColor: C.amberBar, borderColor: C.amber, borderWidth: 1, borderRadius: 3 },
            { label: "Facturado", data: allMeses.map(k => facturaMes[k] || 0), backgroundColor: "rgba(122,179,232,.5)", borderColor: C.blue, borderWidth: 1, borderRadius: 3 },
            { label: "Compras", data: allMeses.map(k => comprasMes[k] || 0), backgroundColor: "rgba(244,112,103,.5)", borderColor: C.red, borderWidth: 1, borderRadius: 3 },
          ],
        },
        options: { ...chartOpts(), scales: chartScales(v => `S/ ${Number(v).toLocaleString()}`) },
      });
    }

    // Chart 2 — Estado pedidos (donut)
    const pedEstLabels = Object.keys(pedEstMap);
    if (pedEstLabels.length) {
      newDashChart(area.querySelector("#comp-ped-estado"), {
        type: "doughnut",
        data: {
          labels: pedEstLabels,
          datasets: [{ data: Object.values(pedEstMap), backgroundColor: C.palette, borderWidth: 0 }],
        },
        options: chartOpts({ plugins: { legend: { position: "bottom", labels: { color: C.text, font: { family: FONT.body, size: 10 }, padding: 8, boxWidth: 12 } } } }),
      });
    }

  } catch(e) { showError(area, e.message); }
}

