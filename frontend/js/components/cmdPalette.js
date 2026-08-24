/* ── Paleta de comandos Ctrl+K ────────────────────────────────────────────── */
import { DATA }                  from "../state.js";
import { buildSparklineSVG }     from "../utils.js";
import { fetchPrecioHistorial }  from "../api/stock.js";
import { escapeHtml }            from "../utils/string-utils.js";

let _cmdIdx = -1;

function open() {
  const el = document.getElementById("cmdPalette");
  if (!el) return;
  el.style.display = "flex";
  const input = document.getElementById("cmdInput");
  input.value = "";
  input.focus();
  _cmdIdx = -1;
  _render("");
}

function close() {
  const el = document.getElementById("cmdPalette");
  if (el) el.style.display = "none";
}

function _render(q) {
  const container = document.getElementById("cmdResults");
  if (!container) return;

  const query = q.trim().toLowerCase();
  const items = query
    ? DATA.stock
        .filter(r =>
          r.nombre?.toLowerCase().includes(query) ||
          r.categoria?.toLowerCase().includes(query)
        )
        .slice(0, 10)
    : DATA.stock.slice(0, 8);

  container._items = items;

  if (!items.length) {
    container.innerHTML = `<div class="cmd-empty">${
      query
        ? `Sin resultados para "<em>${escapeHtml(q)}</em>"`
        : "Sin data de stock cargada"
    }</div>`;
    return;
  }

  container.innerHTML = items
    .map((r, i) => {
      const bajo    = r.bajo_minimo == 1 || r.bajo_minimo === true;
      const badge   = bajo
        ? `<span class="badge badge-red">↓ mín</span>`
        : `<span class="badge badge-green">OK</span>`;
      const inicial = (r.nombre || "?")[0].toUpperCase();
      return `
        <div class="cmd-result-item${i === _cmdIdx ? " cmd-selected" : ""}" data-idx="${i}">
          <div class="cmd-result-icon">${inicial}</div>
          <div>
            <div class="cmd-result-name">${escapeHtml(r.nombre)}</div>
            <div class="cmd-result-meta">${escapeHtml(r.categoria || "—")} · ${escapeHtml(String(r.cantidad))} ${escapeHtml(r.unidad || "uds")}</div>
          </div>
          <div class="cmd-result-badge">${badge}</div>
        </div>`;
    })
    .join("");
}

async function _select(idx) {
  const container = document.getElementById("cmdResults");
  const items     = container?._items;
  if (!items || !items[idx]) return;
  const prod = items[idx];
  close();

  // Navegar a stock y filtrar por el producto
  document.querySelector('.nav-item[data-page="stock"]')?.click();
  const s = document.getElementById("stockSearch");
  if (s) { s.value = prod.nombre; s.dispatchEvent(new Event("input")); }

  // Mostrar card de detalle con sparkline
  _showProductDetail(prod);
}

async function _showProductDetail(prod) {
  const stockPage = document.getElementById("page-stock");
  if (!stockPage || !prod.id) return;

  let card = document.getElementById("prod-detail-card");
  if (!card) {
    card          = document.createElement("div");
    card.id       = "prod-detail-card";
    card.style.cssText =
      "background:var(--surface2);border:1px solid var(--border);" +
      "border-radius:10px;padding:16px;margin-bottom:16px;";
    stockPage.querySelector(".page-header")?.insertAdjacentElement("afterend", card);
  }

  const bajo = prod.bajo_minimo == 1 || prod.bajo_minimo === true;
  card.innerHTML = `
    <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:4px;">
      <strong style="font-size:1rem">${escapeHtml(prod.nombre)}</strong>
      ${bajo
        ? `<span class="badge badge-danger">Bajo mínimo</span>`
        : `<span class="badge badge-ok">OK</span>`}
    </div>
    <div style="font-size:0.85rem;color:var(--text-muted)">
      ${escapeHtml(prod.categoria || "—")} · ${escapeHtml(String(prod.cantidad?.toLocaleString() || "0"))} ${escapeHtml(prod.unidad || "uds")}
      (mín: ${escapeHtml(String(prod.stock_min))})
    </div>`;

  await _renderSparkline(prod.id, card);
}

async function _renderSparkline(productoId, container) {
  try {
    const data = await fetchPrecioHistorial(productoId);
    if (!data.length) return;

    const reversed = [...data].reverse();
    const compras  = reversed.filter(r => r.tipo === "compra").map(r => r.precio);
    const ventas   = reversed.filter(r => r.tipo === "venta").map(r => r.precio);

    let html = '<div class="sparkline-wrap">';
    if (compras.length >= 2) {
      html += `<div class="spark-label">Precio compra</div>${buildSparklineSVG(compras)}`;
    }
    if (ventas.length >= 2) {
      html += `<div class="spark-label">Precio venta</div>${buildSparklineSVG(ventas)}`;
    }
    html += "</div>";

    if (compras.length >= 2 || ventas.length >= 2) {
      container.insertAdjacentHTML("beforeend", html);
    }
  } catch { /* sparkline es opcional */ }
}

export function initCmdPalette() {
  // Ctrl+K / Cmd+K toggle
  document.addEventListener("keydown", e => {
    if ((e.ctrlKey || e.metaKey) && e.key === "k") {
      e.preventDefault();
      const el = document.getElementById("cmdPalette");
      el && (el.style.display === "flex" ? close() : open());
      return;
    }

    const palette = document.getElementById("cmdPalette");
    if (!palette || palette.style.display !== "flex") return;

    const items = document.getElementById("cmdResults")?._items || [];

    if (e.key === "Escape") { close(); return; }
    if (!items.length) return;

    if (e.key === "ArrowDown") {
      e.preventDefault();
      _cmdIdx = Math.min(_cmdIdx + 1, items.length - 1);
      _render(document.getElementById("cmdInput").value);
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      _cmdIdx = Math.max(_cmdIdx - 1, 0);
      _render(document.getElementById("cmdInput").value);
    } else if (e.key === "Enter") {
      e.preventDefault();
      _select(_cmdIdx >= 0 ? _cmdIdx : 0);
    }
  });

  // Clic en backdrop → cerrar
  document.getElementById("cmdPalette")?.addEventListener("click", e => {
    if (e.target === e.currentTarget) close();
  });

  // Búsqueda en tiempo real
  document.getElementById("cmdInput")?.addEventListener("input", e => {
    _cmdIdx = -1;
    _render(e.target.value);
  });

  // Clic en un resultado
  document.getElementById("cmdResults")?.addEventListener("click", e => {
    const item = e.target.closest("[data-idx]");
    if (item) _select(parseInt(item.dataset.idx));
  });
}
