import { getHeaders } from '../../auth.js';
import { escHtml } from '../../utils.js';
import { inputStyle } from '../shared/form-helpers.js';

export async function renderTabProductos(prods, wrap, onEdit, onDelete) {
  if (!prods.length) {
    wrap.innerHTML = `<p style="color:var(--text-muted);padding:24px;text-align:center">Sin productos registrados. Crea el primero con "+ Nuevo Producto".</p>`;
    return;
  }

  const ths = ["Código","Nombre","Categoría","Unidad","P. Compra","P. Venta","Stock Mín",""].map(h => `<th>${h}</th>`).join("");
  const trs = prods.map(p => `<tr>
    <td class="mono" style="font-size:11px">${escHtml(p.codigo||"—")}</td>
    <td>${escHtml(p.nombre||"—")}</td>
    <td>${escHtml(p.categoria||"—")}</td>
    <td>${escHtml(p.unidad||"—")}</td>
    <td class="mono">S/ ${(p.precio_compra||0).toFixed(2)}</td>
    <td class="mono">S/ ${(p.precio_venta||0).toFixed(2)}</td>
    <td style="text-align:center">${p.stock_min??0}</td>
    <td><span style="display:inline-flex;gap:4px">
      <button class="prod-edit-btn" data-id="${p.id}" title="Editar" aria-label="Editar producto ${escHtml(p.nombre)}"
        style="padding:2px 7px;font-size:10px;background:var(--surface2);border:1px solid var(--border);border-radius:4px;color:var(--text);cursor:pointer">✏</button>
      <button class="prod-del-btn" data-id="${p.id}" data-nombre="${escHtml(p.nombre)}" title="Desactivar" aria-label="Desactivar producto ${escHtml(p.nombre)}"
        style="padding:2px 7px;font-size:10px;background:transparent;border:1px solid var(--red);border-radius:4px;color:var(--red);cursor:pointer">✕</button>
    </span></td>
  </tr>`).join("");
  wrap.innerHTML = `<div class="data-table-wrap"><table class="data-table"><thead><tr>${ths}</tr></thead><tbody>${trs}</tbody></table></div>`;

  wrap.addEventListener("click", async e => {
    const editBtn = e.target.closest(".prod-edit-btn");
    const delBtn  = e.target.closest(".prod-del-btn");
    if (editBtn) {
      const id  = parseInt(editBtn.dataset.id);
      const raw = prods.find(p => p.id === id);
      if (raw) onEdit(`Editar Producto: ${raw.nombre}`, raw);
    }
    if (delBtn) {
      const id     = parseInt(delBtn.dataset.id);
      const nombre = delBtn.dataset.nombre;
      if (!confirm(`¿Desactivar el producto "${nombre}"?\nSolo se puede si no tiene stock activo.`)) return;
      try {
        const r = await fetch(`/api/productos/${id}`, { method: "DELETE", headers: getHeaders() });
        const res = await r.json();
        if (!res.success) throw new Error(res.detail || res.message || "Error");
        onDelete();
      } catch(err) { alert("Error: " + err.message); }
    }
  });
}

export async function renderFormProducto(body, raw) {
  const isEdit = raw !== null;

  // Cargar categorías y (si nuevo) código siguiente en paralelo
  const [catsRes, codigoRes] = await Promise.all([
    fetch("/api/categorias", { headers: getHeaders() }),
    isEdit ? Promise.resolve(null) : fetch("/api/productos/next-codigo", { headers: getHeaders() }),
  ]);
  const catsBody   = catsRes.ok ? await catsRes.json() : {};
  const cats       = catsBody.data || [];
  const nextCodigo = (!isEdit && codigoRes?.ok) ? (await codigoRes.json()).data?.codigo || "" : "";

  const catOpts = cats.map(c =>
    `<option value="${c.id}" ${(raw?.categoria_id === c.id) ? "selected" : ""}>${escHtml(c.nombre)}</option>`
  ).join("");

  body.innerHTML = `
    <div style="max-width:480px;display:flex;flex-direction:column;gap:10px">
      <label style="font-size:12px;color:var(--text-muted)">Código *
        <input id="pf-codigo" type="text" value="${escHtml(isEdit ? (raw?.codigo||"") : nextCodigo)}"
          ${isEdit?"disabled":""} placeholder="Ej: PRD016"
          style="${inputStyle(isEdit?"opacity:.6":"")}">
      </label>
      <label style="font-size:12px;color:var(--text-muted)">Nombre *
        <input id="pf-nombre" type="text" value="${escHtml(raw?.nombre||"")}" placeholder="Nombre del producto" style="${inputStyle()}">
      </label>
      <label style="font-size:12px;color:var(--text-muted)">Categoría
        <select id="pf-cat-id" style="${inputStyle()}">
          <option value="">— Sin categoría —</option>
          ${catOpts}
        </select>
      </label>
      <label style="font-size:12px;color:var(--text-muted)">Unidad
        <input id="pf-unidad" type="text" value="${escHtml(raw?.unidad||"UND")}" placeholder="UND, KG, LT…" style="${inputStyle()}">
      </label>
      <div style="display:grid;grid-template-columns:1fr 1fr;gap:10px">
        <label style="font-size:12px;color:var(--text-muted)">Precio Compra (S/.)
          <input id="pf-pcompra" type="number" min="0" step="0.01" value="${raw?.precio_compra??0}" style="${inputStyle()}">
        </label>
        <label style="font-size:12px;color:var(--text-muted)">Precio Venta (S/.)
          <input id="pf-pventa" type="number" min="0" step="0.01" value="${raw?.precio_venta??0}" style="${inputStyle()}">
        </label>
      </div>
      <label style="font-size:12px;color:var(--text-muted)">Stock Mínimo (alerta)
        <input id="pf-stockmin" type="number" min="0" value="${raw?.stock_min??0}" style="${inputStyle()}">
      </label>
      <div id="pf-err" style="color:var(--red);font-size:11px;display:none"></div>
      <div style="display:flex;gap:8px;margin-top:4px">
        <button id="pf-save" class="btn-primary" style="padding:7px 18px;font-size:12px">
          ${isEdit ? "Guardar cambios" : "Crear Producto"}
        </button>
      </div>
    </div>`;

  return new Promise((resolve) => {
    body.querySelector("#pf-save").addEventListener("click", async () => {
      const errEl      = body.querySelector("#pf-err");
      const nombre     = body.querySelector("#pf-nombre").value.trim();
      const codigo     = body.querySelector("#pf-codigo").value.trim();
      const catIdRaw   = body.querySelector("#pf-cat-id").value;
      errEl.style.display = "none";
      if (!nombre) { errEl.textContent = "El nombre es requerido."; errEl.style.display = "block"; return; }
      if (!isEdit && !codigo) { errEl.textContent = "El código es requerido."; errEl.style.display = "block"; return; }
      const payload = {
        nombre,
        categoria_id:  catIdRaw ? parseInt(catIdRaw) : null,
        unidad:        body.querySelector("#pf-unidad").value.trim() || "UND",
        precio_compra: parseFloat(body.querySelector("#pf-pcompra").value) || 0,
        precio_venta:  parseFloat(body.querySelector("#pf-pventa").value) || 0,
        stock_min:     parseInt(body.querySelector("#pf-stockmin").value) || 0,
      };
      if (!isEdit) payload.codigo = codigo;
      try {
        const url    = isEdit ? `/api/productos/${raw.id}` : "/api/productos";
        const method = isEdit ? "PUT" : "POST";
        const r      = await fetch(url, { method, headers: { ...getHeaders(), "Content-Type": "application/json" }, body: JSON.stringify(payload) });
        const res    = await r.json();
        if (!r.ok || !res.success) throw new Error(res.detail || res.message || "Error");
        resolve(true);
      } catch(err) { errEl.textContent = err.message; errEl.style.display = "block"; }
    });
  });
}
