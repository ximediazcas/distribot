/* ── Página Stock ─────────────────────────────────────────────────────────── */
import { DATA } from "../state.js";
import { escHtml } from "../utils.js";

export function poblarCategorias() {
  const cats = [...new Set(DATA.stock.map(r => r.categoria))].sort();
  const sel  = document.getElementById("stockCat");
  const cur  = sel.value;
  sel.innerHTML =
    `<option value="">Todas las categorías</option>` +
    cats.map(c => `<option value="${escHtml(c)}" ${c === cur ? "selected" : ""}>${escHtml(c)}</option>`).join("");
}

export function renderStockTable(filtro = "", categoria = "") {
  const tbody = document.getElementById("stockBody");
  const items = DATA.stock.filter(r =>
    r.nombre?.toLowerCase().includes(filtro.toLowerCase()) &&
    (!categoria || r.categoria === categoria)
  );

  if (!items.length) {
    tbody.innerHTML = `<tr><td colspan="6" class="empty-row">Sin resultados</td></tr>`;
    return;
  }

  tbody.innerHTML = items.map(r => `
    <tr>
      <td>${escHtml(r.nombre)}</td>
      <td>${escHtml(r.categoria)}</td>
      <td><span class="num">${r.cantidad?.toLocaleString()}</span></td>
      <td><span class="num">${r.stock_min}</span></td>
      <td>${escHtml(r.unidad)}</td>
      <td>${r.bajo_minimo
        ? `<span class="badge badge-danger">Bajo mínimo</span>`
        : `<span class="badge badge-ok">OK</span>`}</td>
    </tr>`).join("");
}

export function initStockFilters() {
  document.getElementById("stockSearch").addEventListener("input", e =>
    renderStockTable(e.target.value, document.getElementById("stockCat").value)
  );
  document.getElementById("stockCat").addEventListener("change", e =>
    renderStockTable(document.getElementById("stockSearch").value, e.target.value)
  );
}
