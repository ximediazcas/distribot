/* ── Inventario: Reportes ─────────────────────────────────────────────────── */

import { getHeaders } from "../../auth.js";
import { showLoading, showError, showToast, pageHeader, table, fmtMoney, summaryCard, newDashChart, C, FONT } from "../shared.js";
import { fetchKpisData } from "../kpis.js";

export async function renderInventarioReportes(area) {
  showLoading(area, "Reportes de Inventario");
  try {
    // /api/stock responde {success, data:{items,total}} y pagina de a 50 → el total sale de ahí.
    // Los conteos críticos salen de /api/stock/alertas, que no pagina (cantidad <= stock_min).
    const [kpisData, stockRes, alertasRes] = await Promise.all([
      fetchKpisData(),
      fetch("/api/stock", { headers: getHeaders() }).then(r => r.ok ? r.json() : {}),
      fetch("/api/stock/alertas", { headers: getHeaders() }).then(r => r.ok ? r.json() : []),
    ]);
    const totalProductos = stockRes.data?.total ?? (stockRes.data?.items ?? []).length;
    const alertas  = Array.isArray(alertasRes) ? alertasRes : [];
    const sinStock = alertas.filter(r => r.estado === "SIN STOCK").length;
    const bajoMin  = alertas.length - sinStock;
    const normal   = Math.max(totalProductos - alertas.length, 0);
    const hasTop = kpisData?.top_5_productos?.length > 0;

    area.innerHTML = `
      ${pageHeader({ title: "Reportes de Inventario", subtitle: "Distribución de stock y top productos" })}
      <div style="padding:20px;display:flex;flex-direction:column;gap:20px">
        <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:12px">
          ${summaryCard("Total Productos", totalProductos.toString(), "en catálogo")}
          ${summaryCard("Sin Stock",   sinStock.toString(), "productos agotados",   "var(--red)")}
          ${summaryCard("Bajo Mínimo", bajoMin.toString(),  "requieren reposición", "var(--yellow)")}
        </div>
        <div style="display:grid;grid-template-columns:${hasTop ? "1fr 1fr" : "320px"};gap:16px;align-items:start">
          <div style="background:var(--surface2);border:1px solid var(--border);border-radius:10px;padding:16px;max-height:300px;display:flex;flex-direction:column;align-items:center">
            <div style="font-size:10px;font-weight:700;text-transform:uppercase;letter-spacing:1px;color:var(--text-muted);margin-bottom:12px">Distribución de Stock</div>
            <canvas id="inv-dist-chart" style="max-height:220px"></canvas>
          </div>
          ${hasTop ? `
          <div style="background:var(--surface2);border:1px solid var(--border);border-radius:10px;padding:16px;max-height:300px">
            <div style="font-size:10px;font-weight:700;text-transform:uppercase;letter-spacing:1px;color:var(--text-muted);margin-bottom:12px">Top Productos por Venta</div>
            <canvas id="inv-top-chart" style="max-height:240px"></canvas>
          </div>` : ""}
        </div>
        ${hasTop ? `
          <div>
            <h4 style="font-size:11px;font-weight:700;text-transform:uppercase;letter-spacing:.8px;color:var(--text-muted);margin:0 0 10px">Top Productos por Venta (este mes)</h4>
            ${table(
              [{ key:"pos", label:"#" }, { key:"nombre", label:"Producto" }, { key:"ventas", label:"Ventas" }],
              kpisData.top_5_productos.map((p, i) => ({ pos: i + 1, nombre: p.nombre, ventas: fmtMoney(p.ventas) })),
              "Sin datos"
            )}
          </div>` : ""}

        <!-- Exportar Reporte -->
        <div style="background:var(--surface2);border:1px solid var(--border);border-radius:10px;padding:16px">
          <div style="font-size:10px;font-weight:700;text-transform:uppercase;letter-spacing:1px;color:var(--text-muted);margin-bottom:12px">Exportar Reporte</div>
          <div style="display:flex;flex-wrap:wrap;gap:12px;align-items:flex-end">
            <label style="font-size:11px;color:var(--text-muted);display:flex;flex-direction:column;gap:4px">Tipo
              <select id="inv-exp-tipo" style="background:var(--bg);border:1px solid var(--border);color:var(--text);border-radius:6px;padding:6px 10px;font-size:12px">
                <option value="ventas">Ventas / KPIs</option>
                <option value="inventario" selected>Inventario / Cartera</option>
                <option value="finanzas">Finanzas</option>
              </select>
            </label>
            <label style="font-size:11px;color:var(--text-muted);display:flex;flex-direction:column;gap:4px">Formato
              <select id="inv-exp-fmt" style="background:var(--bg);border:1px solid var(--border);color:var(--text);border-radius:6px;padding:6px 10px;font-size:12px">
                <option value="excel">Excel (.xlsx)</option>
                <option value="pdf">PDF</option>
              </select>
            </label>
            <label style="font-size:11px;color:var(--text-muted);display:flex;flex-direction:column;gap:4px">Desde
              <input type="date" id="inv-exp-desde" style="background:var(--bg);border:1px solid var(--border);color:var(--text);border-radius:6px;padding:6px 10px;font-size:12px">
            </label>
            <label style="font-size:11px;color:var(--text-muted);display:flex;flex-direction:column;gap:4px">Hasta
              <input type="date" id="inv-exp-hasta" style="background:var(--bg);border:1px solid var(--border);color:var(--text);border-radius:6px;padding:6px 10px;font-size:12px">
            </label>
            <button id="inv-exp-btn" style="padding:7px 18px;font-size:12px;background:var(--green);color:#111;border:none;border-radius:6px;cursor:pointer;font-weight:600">↓ Descargar</button>
          </div>
          <div id="inv-exp-err" style="color:var(--red);font-size:11px;margin-top:8px;display:none"></div>
        </div>

      </div>`;

    newDashChart(area.querySelector("#inv-dist-chart"), {
      type: "doughnut",
      data: {
        labels: ["Normal", "Bajo mínimo", "Sin stock"],
        datasets: [{ data: [normal, bajoMin, sinStock], backgroundColor: [C.green, C.yellow, C.red], borderWidth: 0 }],
      },
      options: {
        responsive: true, maintainAspectRatio: true,
        plugins: {
          legend: { position: "bottom", labels: { color: C.text, font: { family: FONT.body, size: 10 }, padding: 10, boxWidth: 12 } },
        },
      },
    });

    if (hasTop) {
      newDashChart(area.querySelector("#inv-top-chart"), {
        type: "bar",
        data: {
          labels: kpisData.top_5_productos.map(p => p.nombre.length > 18 ? p.nombre.slice(0, 16) + "…" : p.nombre),
          datasets: [{
            label: "Ventas S/",
            data:  kpisData.top_5_productos.map(p => p.ventas),
            backgroundColor: kpisData.top_5_productos.map((_, i) => C.palette[i % C.palette.length] + "99"),
            borderColor:     kpisData.top_5_productos.map((_, i) => C.palette[i % C.palette.length]),
            borderWidth: 1, borderRadius: 4,
          }],
        },
        options: {
          indexAxis: "y", responsive: true, maintainAspectRatio: false,
          plugins: { legend: { display: false } },
          scales: {
            x: { ticks: { color: C.text, font: { size: 9 }, callback: v => `S/ ${v.toLocaleString()}` }, grid: { color: C.grid } },
            y: { ticks: { color: C.text, font: { size: 10 } }, grid: { color: C.grid } },
          },
        },
      });
    }
    // Botón de exportación
    area.querySelector("#inv-exp-btn")?.addEventListener("click", async () => {
      const tipo  = area.querySelector("#inv-exp-tipo").value;
      const fmt   = area.querySelector("#inv-exp-fmt").value;
      const desde = area.querySelector("#inv-exp-desde").value;
      const hasta = area.querySelector("#inv-exp-hasta").value;
      const errEl = area.querySelector("#inv-exp-err");
      errEl.style.display = "none";

      if (!desde || !hasta) {
        errEl.textContent = "Selecciona el rango de fechas.";
        errEl.style.display = "block";
        return;
      }

      const btn = area.querySelector("#inv-exp-btn");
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
  } catch (e) { showError(area, e.message); }
}
