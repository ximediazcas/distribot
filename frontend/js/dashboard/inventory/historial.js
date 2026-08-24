/* ── Inventario: Historial de Operaciones ─────────────────────────────────── */

import { getHeaders } from "../../auth.js";
import { showLoading, showError, pageHeader, emptyState, table, fmtFecha, escHtml } from "../shared.js";
import { invFilterBar } from "./_shared.js";

const _FUENTE_BADGE = {
  crud:    `<span class="badge badge-blue">CRUD</span>`,
  ia_chat: `<span class="badge badge-green">IA</span>`,
};
const _ACCION_BADGE = {
  crear:          `<span class="badge badge-green">Crear</span>`,
  actualizar:     `<span class="badge badge-blue">Editar</span>`,
  desactivar:     `<span class="badge badge-red">Desactivar</span>`,
  anular:         `<span class="badge badge-red">Anular</span>`,
  cambiar_estado: `<span class="badge badge-yellow">Cambiar Estado</span>`,
  eliminar:       `<span class="badge badge-red">Eliminar</span>`,
};

async function _load(desde = "", hasta = "", buscar = "", page = 1) {
  const params = new URLSearchParams({ page });
  if (desde)  params.set("fecha_desde", desde);
  if (hasta)  params.set("fecha_hasta", hasta);
  if (buscar) params.set("buscar", buscar);
  const res = await fetch(`/api/panels/data/historial?${params}`, { headers: getHeaders() });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  const body = await res.json();
  return body.data;
}

function _renderTable(items, wrap, paginEl, data, desde, hasta, buscar) {
  const rows = items.map(r => ({
    fecha_hora:  fmtFecha(r.fecha_hora),
    usuario:     `<span class="mono" style="font-size:11px">${escHtml(r.usuario)}</span>`,
    accion:      _ACCION_BADGE[r.accion] || `<span class="badge">${escHtml(r.accion)}</span>`,
    tabla:       `<span class="mono" style="font-size:11px">${escHtml(r.tabla)}</span>`,
    registro_id: r.registro_id ?? "—",
    fuente:      _FUENTE_BADGE[r.fuente] || escHtml(r.fuente),
  }));
  wrap.innerHTML = rows.length
    ? table([
        { key: "fecha_hora",  label: "Fecha/Hora" },
        { key: "usuario",     label: "Usuario",     raw: true },
        { key: "accion",      label: "Acción",      raw: true },
        { key: "tabla",       label: "Tabla",       raw: true },
        { key: "registro_id", label: "ID Registro", cls: "is-num" },
        { key: "fuente",      label: "Fuente",      raw: true },
      ], rows)
    : emptyState({ glyph: "◧", title: "Sin actividad registrada", hint: "Las acciones CRUD e IA aparecerán aquí." });

  if (data.pages > 1) {
    paginEl.innerHTML = `
      <button data-page="${data.page - 1}" ${data.page <= 1 ? "disabled" : ""} class="btn btn-sm btn-ghost">‹ Ant.</button>
      <span style="font-size:11px;color:var(--text-muted)">Pág ${data.page} / ${data.pages} — ${data.total} registros</span>
      <button data-page="${data.page + 1}" ${data.page >= data.pages ? "disabled" : ""} class="btn btn-sm btn-ghost">Sig. ›</button>`;
    paginEl.querySelectorAll("button[data-page]").forEach(btn => {
      btn.addEventListener("click", async () => {
        const pg = parseInt(btn.dataset.page);
        const d2 = await _load(desde, hasta, buscar, pg).catch(() => null);
        if (d2) _renderTable(d2.items, wrap, paginEl, d2, desde, hasta, buscar);
      });
    });
  } else {
    paginEl.innerHTML = `<span style="font-size:11px;color:var(--text-muted)">${data.total} registros</span>`;
  }
}

export async function renderInventarioHistorial(area) {
  showLoading(area, "Historial");
  try {
    const data = await _load();

    area.innerHTML = `
      ${pageHeader({ title: "Historial de Operaciones", subtitle: "Registro de todas las acciones del sistema" })}
      ${invFilterBar([
        { type: "search", id: "invHisSearch", placeholder: "Buscar acción o tabla…" },
        { type: "date",   id: "invHisDesde",  label: "Desde" },
        { type: "date",   id: "invHisHasta",  label: "Hasta" },
      ])}
      <div id="invHisTableWrap" style="padding:0 20px"></div>
      <div id="invHisPagin" style="display:flex;gap:8px;align-items:center;padding:12px 20px;font-size:12px"></div>`;

    const wrap  = area.querySelector("#invHisTableWrap");
    const pagin = area.querySelector("#invHisPagin");
    _renderTable(data.items, wrap, pagin, data, "", "", "");

    let _debounce;
    const _refresh = () => {
      clearTimeout(_debounce);
      _debounce = setTimeout(async () => {
        const buscar = area.querySelector("#invHisSearch")?.value.trim() || "";
        const desde  = area.querySelector("#invHisDesde")?.value || "";
        const hasta  = area.querySelector("#invHisHasta")?.value || "";
        const d2 = await _load(desde, hasta, buscar, 1).catch(() => null);
        if (d2) _renderTable(d2.items, wrap, pagin, d2, desde, hasta, buscar);
      }, 400);
    };

    area.querySelector("#invHisSearch")?.addEventListener("input", _refresh);
    area.querySelector("#invHisDesde")?.addEventListener("change", _refresh);
    area.querySelector("#invHisHasta")?.addEventListener("change", _refresh);
  } catch (e) { showError(area, e.message); }
}
