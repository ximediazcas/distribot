/* ── Inventario: Salidas (vista de solo lectura con filtros) ───────────────── */

import { apiGet, buildQS } from "../../api/client.js";
import { escHtml } from "../../utils.js";
import { showLoading, showError, pageHeader, emptyState, table, fmtFecha } from "../shared.js";
import { invFilterBar } from "./_shared.js";

export async function renderInventarioSalidas(area) {
  showLoading(area, "Salidas");
  try {
    const [salRes, sedesRes] = await Promise.all([
      apiGet("/movimientos/salidas"),
      apiGet("/sedes"),
    ]);
    if (!salRes.ok) throw new Error(`HTTP ${salRes.status}`);
    const body  = await salRes.json();
    const sBody = sedesRes.ok ? await sedesRes.json() : {};
    const sedes = (sBody.data || sBody.items || sBody || []).filter(s => s.activo !== false);

    let rows = (body.items || body.data || body.movimientos || []).map(r => ({
      ...r,
      fecha_iso: String(r.fecha || r.created_at || "").slice(0, 10),
      fecha:     fmtFecha(r.fecha || r.created_at),
      producto:  r.producto_nombre || r.nombre || r.producto || "—",
      motivo:    r.observacion || r.motivo || "—",
    }));

    const todayStr = new Date().toISOString().slice(0, 10);
    area.innerHTML = `
      ${pageHeader({ title: "Salidas de Inventario", subtitle: "Despachos y consumos registrados", actions: `<span id="invSalCount" style="font-size:11px;color:var(--ink-mute)">${rows.length} registros</span>` })}
      ${invFilterBar([
        { type: "search", id: "invSalSearch", placeholder: "Buscar producto…" },
        { type: "date",   id: "invSalDesde",  label: "Desde", value: todayStr },
        { type: "date",   id: "invSalHasta",  label: "Hasta", value: todayStr },
      ])}
      <div id="invSalTableWrap"></div>`;

    const filterBar = area.querySelector(".inv-filter-bar");
    if (filterBar) {
      const sel = document.createElement("select");
      sel.className = "inv-filter-input inv-filter-select";
      sel.id = "invSalSede";
      const optNone = document.createElement("option");
      optNone.value = "";
      optNone.textContent = "— Todas las sedes —";
      sel.appendChild(optNone);
      sedes.forEach(s => {
        const opt = document.createElement("option");
        opt.value = s.id;
        opt.textContent = s.nombre;
        sel.appendChild(opt);
      });
      filterBar.prepend(sel);
    }

    const loadData = async (sedeId) => {
      const r  = await apiGet(`/movimientos/salidas${buildQS({ sede_id: sedeId })}`);
      if (!r.ok) return;
      const b = await r.json();
      rows = (b.items || b.data || b.movimientos || []).map(r => ({
        ...r,
        fecha_iso: String(r.fecha || r.created_at || "").slice(0, 10),
        fecha:     fmtFecha(r.fecha || r.created_at),
        producto:  r.producto_nombre || r.nombre || r.producto || "—",
        motivo:    r.observacion || r.motivo || "—",
      }));
      area.querySelector("#invSalCount").textContent = `${rows.length} registros`;
      render();
    };

    const render = () => {
      const q     = (area.querySelector("#invSalSearch")?.value || "").toLowerCase();
      const desde = area.querySelector("#invSalDesde")?.value || "";
      const hasta = area.querySelector("#invSalHasta")?.value || "";
      const filtered = rows.filter(r =>
        (!q     || r.producto?.toLowerCase().includes(q)) &&
        (!desde || r.fecha_iso >= desde) &&
        (!hasta || r.fecha_iso <= hasta)
      );
      area.querySelector("#invSalTableWrap").innerHTML = filtered.length
        ? table([
            { key: "fecha",    label: "Fecha" },
            { key: "producto", label: "Producto" },
            { key: "cantidad", label: "Cantidad", cls: "is-num" },
            { key: "unidad",   label: "Unidad" },
            { key: "motivo",   label: "Motivo" },
          ], filtered)
        : emptyState({ glyph: "↑", title: "Sin salidas en este período", hint: "Ajusta los filtros de fecha o sede." });
    };

    render();
    area.querySelector("#invSalSearch")?.addEventListener("input", render);
    area.querySelector("#invSalDesde")?.addEventListener("change", render);
    area.querySelector("#invSalHasta")?.addEventListener("change", render);
    area.querySelector("#invSalSede")?.addEventListener("change", () => {
      loadData(area.querySelector("#invSalSede").value);
    });
  } catch (e) { showError(area, e.message); }
}
