/* ── Stock Actual ──────────────────────────────────────────────────────────── */

import { getHeaders } from "../../auth.js";
import { showLoading, showError, pageHeader, skeletonTable, emptyState, table, fmtMoney } from "../shared.js";
import { invFilterBar } from "./_shared.js";
import { attachPaginator } from "../../components/paginator.js";

export async function renderInventarioStock(area) {
  showLoading(area, "Stock");
  try {
    // Cargar sedes para el filtro de almacén
    const sedesRes = await fetch("/api/sedes", { headers: getHeaders() });
    const sedesBody = sedesRes.ok ? await sedesRes.json() : [];
    const sedes = Array.isArray(sedesBody) ? sedesBody : [];

    // Cargar categorías inicialmente (podrían venir vacías si no hay productos)
    let allCats = [];
    try {
      const catsRes = await fetch("/api/stock/categorias", { headers: getHeaders() });
      const catsBody = catsRes.ok ? await catsRes.json() : [];
      allCats = Array.isArray(catsBody) ? catsBody : [];
    } catch (_) {}

    let _page = 1, _search = "", _cat = "", _sedeId = "";
    let _totalPages = 1, _data = [];

    area.innerHTML = `
      ${pageHeader({ title: "Stock Actual", subtitle: "Inventario por almacén y categoría", actions: `<span class="page-head-count" id="invStockTotal" style="font-size:11px;color:var(--ink-mute)">— registros</span>` })}
      ${invFilterBar([
        { type: "search", id: "invStockSearch",  placeholder: "Buscar producto o código…" },
        { type: "select", id: "invStockAlmacen", label: "Almacén", options: sedes.map(s => ({ id: s.id, nombre: s.nombre })) },
        { type: "select", id: "invStockCat",     label: "Categoría", options: allCats },
      ])}
      <div id="invStockTableWrap"></div>
      <div id="invStockPaginationWrap" style="margin-top:16px;display:flex;gap:8px;justify-content:center;align-items:center"></div>`;

    const _fetch = async () => {
      const params = new URLSearchParams({ page: _page });
      if (_search) params.set("nombre", _search);
      if (_cat) params.set("categoria", _cat);
      if (_sedeId) params.set("sede_id", _sedeId);
      const r = await fetch(`/api/stock?${params}`, { headers: getHeaders() });
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      const res = await r.json();
      _data = res.data || { items: [], total: 0, page: 1, per_page: 50 };
      _totalPages = Math.ceil(_data.total / _data.per_page);
    };

    const _render = async () => {
      try {
        await _fetch();
        const rows = (_data.items || []).map(r => {
          const qty = r.cantidad ?? r.stock ?? 0;
          const min = r.stock_min ?? r.minimo ?? 0;
          const stockHtml = qty <= 0
            ? `<span class="badge badge-red">Sin stock</span>`
            : qty <= min
              ? `<span class="badge badge-yellow">${qty} ⚠</span>`
              : `<span class="badge badge-green">${qty}</span>`;
          const estadoBadge = r.estado === "SIN STOCK"
            ? `<span class="badge badge-red">Sin stock</span>`
            : r.estado === "STOCK BAJO"
              ? `<span class="badge badge-yellow">Stock bajo</span>`
              : `<span class="badge badge-green">OK</span>`;
          return { ...r, stock_status: stockHtml, estado_badge: estadoBadge, precio_venta: fmtMoney(r.precio_venta) };
        });

        area.querySelector("#invStockTotal").textContent = `${_data.total} registros`;
        area.querySelector("#invStockTableWrap").innerHTML = rows.length
          ? table([
              { key: "almacen",      label: "Almacén" },
              { key: "codigo",       label: "Código" },
              { key: "nombre",       label: "Producto" },
              { key: "categoria",    label: "Categoría" },
              { key: "stock_status", label: "Stock",        raw: true },
              { key: "estado_badge", label: "Estado",       raw: true },
              { key: "unidad",       label: "Unidad" },
              { key: "precio_venta", label: "Precio Venta", cls: "is-num" },
            ], rows)
          : emptyState({ glyph: "▤", title: "Sin productos en stock", hint: "Registra una entrada para agregar productos al inventario." });

        attachPaginator(area.querySelector("#invStockPaginationWrap"), {
          onPageChange: (newPage) => { _page = newPage; _render(); },
          total: _data.total,
          page: _page,
          perPage: _data.per_page,
        });
      } catch (e) { showError(area, e.message); }
    };

    // Iniciar
    await _render();

    // Event listeners para filtros
    let _searchTimer;
    area.querySelector("#invStockSearch")?.addEventListener("input", e => {
      clearTimeout(_searchTimer);
      _searchTimer = setTimeout(() => {
        _search = e.target.value.trim().toLowerCase();
        _page = 1;
        _render();
      }, 300);
    });
    area.querySelector("#invStockAlmacen")?.addEventListener("change", e => {
      _sedeId = e.target.value;
      _page = 1;
      _render();
    });
    area.querySelector("#invStockCat")?.addEventListener("change", e => {
      _cat = e.target.value;
      _page = 1;
      _render();
    });
  } catch (e) { showError(area, e.message); }
}
