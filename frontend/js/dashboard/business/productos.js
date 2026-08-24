/* ── Productos disponibles y Stock (vistas de solo lectura) ────────────────── */

import { showError, table, fmtMoney } from "../shared.js";
import { getHeaders } from "../../auth.js";
import { attachPaginator } from "../../components/paginator.js";

export async function renderPaginaProductosDisponibles(area) {
  let _page = 1;
  let _data = { items: [], total: 0, per_page: 50 };

  const _render = async () => {
    try {
      const params = new URLSearchParams({ page: _page, per_page: 50 });
      const r = await fetch(`/api/productos?${params}`, { headers: getHeaders() });
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      const res = await r.json();
      _data = res.data || { items: [], total: 0, per_page: 50, page: 1 };

      const mapped = (_data.items || []).map(r => ({
        ...r,
        precio_venta: fmtMoney(r.precio_venta),
        stock_label: r.stock <= 0
          ? `<span style="color:var(--red)">${r.stock || 0}</span>`
          : r.stock || 0,
      }));

      area.innerHTML = `<h3 style="margin:0 0 16px;font-size:15px;">Productos Disponibles</h3>
        <div id="productosDiponiblesTable"></div>
        <div id="productosDiponiblesPagination"></div>`;

      area.querySelector("#productosDiponiblesTable").innerHTML = table([
        { key: "nombre",       label: "Producto" },
        { key: "categoria",    label: "Categoría" },
        { key: "stock_label",  label: "Stock" },
        { key: "unidad",       label: "Unidad" },
        { key: "precio_venta", label: "Precio Venta" },
      ], mapped, "Sin productos");

      attachPaginator(area.querySelector("#productosDiponiblesPagination"), {
        onPageChange: (newPage) => { _page = newPage; _render(); },
        total: _data.total,
        page: _page,
        perPage: _data.per_page,
      });
    } catch (e) { showError(area, e.message); }
  };

  await _render();
}

export async function renderPaginaStock(area) {
  let _page = 1;
  let _data = { items: [], total: 0, per_page: 50 };

  const _render = async () => {
    try {
      const params = new URLSearchParams({ page: _page, per_page: 50 });
      const r = await fetch(`/api/productos?${params}`, { headers: getHeaders() });
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      const res = await r.json();
      _data = res.data || { items: [], total: 0, per_page: 50, page: 1 };

      const mapped = (_data.items || []).map(r => ({
        ...r,
        precio_venta: fmtMoney(r.precio_venta),
        estado_stock: r.stock <= 0
          ? `<span style="color:var(--red)">Sin stock</span>`
          : (r.stock || 0) <= 10
            ? `<span style="color:var(--yellow)">${r.stock || 0} (bajo)</span>`
            : `<span style="color:var(--green)">${r.stock || 0}</span>`,
      }));

      area.innerHTML = `<h3 style="margin:0 0 16px;font-size:15px;">Stock Actual</h3>
        <div id="stockTable"></div>
        <div id="stockPagination"></div>`;

      area.querySelector("#stockTable").innerHTML = table([
        { key: "nombre",       label: "Producto" },
        { key: "categoria",    label: "Categoría" },
        { key: "estado_stock", label: "Stock" },
        { key: "unidad",       label: "Unidad" },
        { key: "precio_venta", label: "Precio Venta" },
      ], mapped, "Sin productos");

      attachPaginator(area.querySelector("#stockPagination"), {
        onPageChange: (newPage) => { _page = newPage; _render(); },
        total: _data.total,
        page: _page,
        perPage: _data.per_page,
      });
    } catch (e) { showError(area, e.message); }
  };

  await _render();
}
