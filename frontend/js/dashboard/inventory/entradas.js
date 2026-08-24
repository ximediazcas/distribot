/* ── Inventario: Entradas (vista de solo lectura con filtros) ──────────────── */

import { apiGet, buildQS } from "../../api/client.js";
import { escHtml } from "../../utils.js";
import { showLoading, showError, pageHeader, emptyState, table, fmtFecha } from "../shared.js";
import { invFilterBar } from "./_shared.js";

export async function renderInventarioEntradas(area) {
  showLoading(area, "Entradas");
  try {
    const [entRes, sedesRes] = await Promise.all([
      apiGet("/movimientos/entradas"),
      apiGet("/sedes"),
    ]);
    if (!entRes.ok) throw new Error(`HTTP ${entRes.status}`);
    const body  = await entRes.json();
    const sBody = sedesRes.ok ? await sedesRes.json() : {};
    const sedes = (sBody.data || sBody.items || sBody || []).filter(s => s.activo !== false);

    let rows = (body.items || body.data || body.movimientos || []).map(r => ({
      ...r,
      fecha_iso: String(r.fecha || r.created_at || "").slice(0, 10),
      fecha:     fmtFecha(r.fecha || r.created_at),
      producto:  r.producto_nombre || r.nombre || r.producto || "—",
      lote:      r.lote_codigo || r.lote || "Sin lote",
      motivo:    r.observacion || r.motivo || "—",
    }));

    const todayStr = new Date().toISOString().slice(0, 10);
    area.innerHTML = `
      ${pageHeader({ title: "Entradas de Inventario", subtitle: "Registro de ingresos al almacén", actions: `<span id="invEntCount" style="font-size:11px;color:var(--ink-mute)">${rows.length} registros</span>` })}
      ${invFilterBar([
        { type: "search", id: "invEntSearch", placeholder: "Buscar producto…" },
        { type: "date",   id: "invEntDesde",  label: "Desde", value: todayStr },
        { type: "date",   id: "invEntHasta",  label: "Hasta", value: todayStr },
      ])}
      <div id="invEntTableWrap"></div>`;

    // Insertar select de sede al inicio de la barra de filtros
    const filterBar = area.querySelector(".inv-filter-bar");
    if (filterBar) {
      const sel = document.createElement("select");
      sel.className = "inv-filter-input inv-filter-select";
      sel.id = "invEntSede";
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
      const r  = await apiGet(`/movimientos/entradas${buildQS({ sede_id: sedeId })}`);
      if (!r.ok) return;
      const b = await r.json();
      rows = (b.items || b.data || b.movimientos || []).map(r => ({
        ...r,
        fecha_iso: String(r.fecha || r.created_at || "").slice(0, 10),
        fecha:     fmtFecha(r.fecha || r.created_at),
        producto:  r.producto_nombre || r.nombre || r.producto || "—",
        lote:      r.lote_codigo || r.lote || "Sin lote",
        motivo:    r.observacion || r.motivo || "—",
      }));
      area.querySelector("#invEntCount").textContent = `${rows.length} registros`;
      render();
    };

    const render = () => {
      const q     = (area.querySelector("#invEntSearch")?.value || "").toLowerCase();
      const desde = area.querySelector("#invEntDesde")?.value || "";
      const hasta = area.querySelector("#invEntHasta")?.value || "";
      const filtered = rows.filter(r =>
        (!q     || r.producto?.toLowerCase().includes(q)) &&
        (!desde || r.fecha_iso >= desde) &&
        (!hasta || r.fecha_iso <= hasta)
      );
      area.querySelector("#invEntTableWrap").innerHTML = filtered.length
        ? table([
            { key: "fecha",    label: "Fecha" },
            { key: "producto", label: "Producto" },
            { key: "cantidad", label: "Cantidad", cls: "is-num" },
            { key: "unidad",   label: "Unidad" },
            { key: "lote",     label: "Lote" },
            { key: "motivo",   label: "Motivo" },
          ], filtered)
        : emptyState({ glyph: "↓", title: "Sin entradas en este período", hint: "Ajusta los filtros de fecha o sede." });
    };

    render();
    area.querySelector("#invEntSearch")?.addEventListener("input", render);
    area.querySelector("#invEntDesde")?.addEventListener("change", render);
    area.querySelector("#invEntHasta")?.addEventListener("change", render);
    area.querySelector("#invEntSede")?.addEventListener("change", () => {
      loadData(area.querySelector("#invEntSede").value);
    });
  } catch (e) { showError(area, e.message); }
}
