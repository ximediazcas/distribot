/* ── Inventario: Lotes de Productos ───────────────────────────────────────── */

import { getHeaders } from "../../auth.js";
import { showLoading, showError, pageHeader, emptyState, table, fmtFecha } from "../shared.js";
import { invFilterBar } from "./_shared.js";
import { attachPaginator } from "../../components/paginator.js";

export async function renderInventarioLotes(area) {
  showLoading(area, "Lotes");
  let _page = 1, _search = "", _searchTimer, _data = { items: [], total: 0, per_page: 50 };

  const _fetch = async () => {
    const params = new URLSearchParams({ page: _page, per_page: 50 });
    if (_search) params.set("search", _search);
    const res = await fetch(`/api/lotes?${params}`, { headers: getHeaders() });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const body = await res.json();
    _data = body.data || { items: [], total: 0, per_page: 50, page: 1 };
  };

  const _render = async () => {
    try {
      await _fetch();
      const now = new Date();
      const rows = (_data.items || []).map(r => {
        const rawFecha = r.fecha_venc || r.fecha_vencimiento;
        const exp = rawFecha ? new Date(rawFecha) : null;
        const daysLeft = exp ? Math.ceil((exp - now) / 86400000) : null;
        let estadoHtml;
        if (daysLeft !== null) {
          if (daysLeft < 0) estadoHtml = `<span class="badge badge-red">Vencido</span>`;
          else if (daysLeft <= 30) estadoHtml = `<span class="badge badge-yellow">${daysLeft}d restantes</span>`;
          else estadoHtml = `<span class="badge badge-green">${daysLeft}d restantes</span>`;
        } else {
          estadoHtml = r.activo !== false
            ? `<span class="badge badge-green">Activo</span>`
            : `<span class="badge badge-red">Inactivo</span>`;
        }
        return {
          ...r,
          numero_lote: r.lote_codigo || r.numero_lote || "—",
          producto: r.producto_nombre || r.nombre || r.producto || "—",
          fecha_vencimiento: rawFecha ? fmtFecha(rawFecha) : "Sin vencimiento",
          estado_exp: estadoHtml,
        };
      });

      area.innerHTML = `
        ${pageHeader({ title: "Lotes de Productos", subtitle: "Control de vencimientos y trazabilidad", actions: `<span style="font-size:11px;color:var(--ink-mute)">${_data.total} lotes</span>` })}
        ${invFilterBar([{ type: "search", id: "invLotSearch", placeholder: "Buscar lote o producto…" }])}
        <div id="invLotTableWrap"></div>
        <div id="invLotPaginationWrap"></div>`;

      area.querySelector("#invLotTableWrap").innerHTML = rows.length
        ? table([
            { key: "numero_lote",       label: "N° Lote" },
            { key: "producto",          label: "Producto" },
            { key: "cantidad",          label: "Cantidad", cls: "is-num" },
            { key: "fecha_vencimiento", label: "Vencimiento" },
            { key: "estado_exp",        label: "Estado",   raw: true },
          ], rows)
        : emptyState({ glyph: "▥", title: "Sin lotes registrados", hint: "Los lotes de entrada aparecerán aquí." });

      attachPaginator(area.querySelector("#invLotPaginationWrap"), {
        onPageChange: (newPage) => { _page = newPage; _render(); },
        total: _data.total,
        page: _page,
        perPage: _data.per_page,
      });

      // _render() reescribe area.innerHTML → hay que re-registrar y restaurar el input
      const input = area.querySelector("#invLotSearch");
      if (input) {
        input.value = _search;
        input.addEventListener("input", e => {
          clearTimeout(_searchTimer);
          const val = e.target.value.trim();
          _searchTimer = setTimeout(() => {
            _search = val;
            _page = 1;
            _render().then(() => {
              const el = area.querySelector("#invLotSearch");
              if (el) { el.focus(); el.setSelectionRange(el.value.length, el.value.length); }
            });
          }, 300);
        });
      }
    } catch (e) { showError(area, e.message); }
  };

  await _render();
}
