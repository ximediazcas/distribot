/* ── Inventario: Transferencias (vista de solo lectura con filtros) ────────── */

import { getHeaders } from "../../auth.js";
import { escHtml } from "../../utils.js";
import { showLoading, showError, pageHeader, emptyState, table, badge, fmtFecha } from "../shared.js";
import { invFilterBar } from "./_shared.js";
import { attachPaginator } from "../../components/paginator.js";

export async function renderInventarioTransferencias(area) {
  showLoading(area, "Transferencias");
  let _page = 1, _origenId = "", _destinoId = "", _desde = "", _hasta = "", _search = "", _data = { items: [], total: 0, per_page: 50 };

  try {
    const sedesRes = await fetch("/api/sedes", { headers: getHeaders() });
    const sBody = sedesRes.ok ? await sedesRes.json() : {};
    const sedes = (sBody.data || sBody.items || sBody || []).filter(s => s.activo !== false);
    // El nombre va a innerHTML dentro de invFilterBar, que no escapa
    const sedeOpts = sedes.map(s => ({ id: s.id, nombre: escHtml(s.nombre) }));

    area.innerHTML = `
      ${pageHeader({ title: "Transferencias entre Sedes", subtitle: "Movimientos de stock entre almacenes", actions: `<span id="invTrfCount" style="font-size:11px;color:var(--ink-mute)">— registros</span>` })}
      ${invFilterBar([
        { type: "select", id: "invTrfOrigen",  label: "Sede origen",  options: sedeOpts },
        { type: "select", id: "invTrfDestino", label: "Sede destino", options: sedeOpts },
        { type: "search", id: "invTrfSearch", placeholder: "Buscar producto…" },
        { type: "date",   id: "invTrfDesde",  label: "Desde" },
        { type: "date",   id: "invTrfHasta",  label: "Hasta" },
      ])}
      <div id="invTrfTableWrap"></div>
      <div id="invTrfPaginationWrap"></div>`;

    const _fetch = async () => {
      const params = new URLSearchParams({ page: _page, per_page: 50 });
      if (_origenId)  params.set("sede_origen_id",  _origenId);
      if (_destinoId) params.set("sede_destino_id", _destinoId);
      if (_desde)     params.set("fecha_desde",     _desde);
      if (_hasta)     params.set("fecha_hasta",     _hasta);
      if (_search)    params.set("search",          _search);
      const r = await fetch(`/api/transferencias?${params}`, { headers: getHeaders() });
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      const b = await r.json();
      _data = b.data || { items: [], total: 0, per_page: 50, page: 1 };
    };

    const _render = async () => {
      try {
        await _fetch();
        const rows = (_data.items || []).map(r => ({
          ...r,
          fecha: fmtFecha(r.fecha || r.created_at),
          producto: r.producto_nombre || r.nombre || r.producto || "—",
          estado: r.estado ? badge(r.estado) : "—",
        }));

        area.querySelector("#invTrfCount").textContent = `${_data.total} registros`;
        area.querySelector("#invTrfTableWrap").innerHTML = rows.length
          ? table([
              { key: "fecha",        label: "Fecha" },
              { key: "producto",     label: "Producto" },
              { key: "cantidad",     label: "Cantidad", cls: "is-num" },
              { key: "sede_origen",  label: "Sede Origen" },
              { key: "sede_destino", label: "Sede Destino" },
              { key: "estado",       label: "Estado",   raw: true },
            ], rows)
          : emptyState({ glyph: "⇄", title: "Sin transferencias registradas", hint: "Las transferencias entre sedes aparecerán aquí." });

        attachPaginator(area.querySelector("#invTrfPaginationWrap"), {
          onPageChange: (newPage) => { _page = newPage; _render(); },
          total: _data.total,
          page: _page,
          perPage: _data.per_page,
        });
      } catch (e) { showError(area, e.message); }
    };

    await _render();

    // Delegado en `area` una sola vez: sobrevive a cualquier re-render interno
    let _searchTimer;
    area.addEventListener("input", e => {
      if (e.target.id !== "invTrfSearch") return;
      const val = e.target.value.trim();
      clearTimeout(_searchTimer);
      _searchTimer = setTimeout(() => { _search = val; _page = 1; _render(); }, 300);
    });

    area.addEventListener("change", e => {
      const id = e.target.id;
      if      (id === "invTrfOrigen")  _origenId  = e.target.value;
      else if (id === "invTrfDestino") _destinoId = e.target.value;
      else if (id === "invTrfDesde")   _desde     = e.target.value;
      else if (id === "invTrfHasta")   _hasta     = e.target.value;
      else return;
      _page = 1;
      _render();
    });
  } catch (e) { showError(area, e.message); }
}
