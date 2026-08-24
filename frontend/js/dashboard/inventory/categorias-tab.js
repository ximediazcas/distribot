import { getHeaders } from '../../auth.js';
import { escHtml } from '../shared.js';
import { inputStyle } from '../shared/form-helpers.js';

export function renderTabCategorias(cats, wrap, onEdit, onDelete) {
  if (!cats.length) {
    wrap.innerHTML = `<p style="color:var(--text-muted);padding:24px;text-align:center">Sin categorías. Crea la primera con "+ Nueva Categoría".</p>`;
    return;
  }

  const ths = ["Nombre", "Estado", ""].map(h => `<th>${h}</th>`).join("");
  const trs = cats.map(c => `<tr>
    <td>${escHtml(c.nombre)}</td>
    <td>${c.activo ? '<span class="badge badge-green">Activa</span>' : '<span class="badge badge-red">Inactiva</span>'}</td>
    <td><span style="display:inline-flex;gap:4px">
      <button class="cat-edit-btn" data-id="${c.id}" title="Editar" aria-label="Editar categoría ${escHtml(c.nombre)}"
        style="padding:2px 7px;font-size:10px;background:var(--surface2);border:1px solid var(--border);border-radius:4px;color:var(--text);cursor:pointer">✏</button>
      <button class="cat-del-btn" data-id="${c.id}" data-nombre="${escHtml(c.nombre)}" title="Desactivar" aria-label="Desactivar categoría ${escHtml(c.nombre)}"
        style="padding:2px 7px;font-size:10px;background:transparent;border:1px solid var(--red);border-radius:4px;color:var(--red);cursor:pointer">✕</button>
    </span></td>
  </tr>`).join("");
  wrap.innerHTML = `<div class="data-table-wrap"><table class="data-table"><thead><tr>${ths}</tr></thead><tbody>${trs}</tbody></table></div>`;

  wrap.addEventListener("click", async e => {
    const editBtn = e.target.closest(".cat-edit-btn");
    const delBtn  = e.target.closest(".cat-del-btn");
    if (editBtn) {
      const id  = parseInt(editBtn.dataset.id);
      const raw = cats.find(c => c.id === id);
      if (raw) onEdit(`Editar Categoría: ${escHtml(raw.nombre)}`, raw);
    }
    if (delBtn) {
      const id     = parseInt(delBtn.dataset.id);
      const nombre = delBtn.dataset.nombre;
      if (!confirm(`¿Desactivar la categoría "${escHtml(nombre)}"?\nSolo se puede si no tiene productos activos.`)) return;
      try {
        const r = await fetch(`/api/categorias/${id}`, { method: "DELETE", headers: getHeaders() });
        const res = await r.json();
        if (!res.success) throw new Error(res.detail || res.message || "Error");
        onDelete();
      } catch(err) { alert("Error: " + err.message); }
    }
  });
}

export function renderFormCat(body, raw) {
  const isEdit = raw !== null;
  body.innerHTML = `
    <div style="max-width:380px;display:flex;flex-direction:column;gap:10px">
      <label style="font-size:12px;color:var(--text-muted)">Nombre *
        <input id="cf-nombre" type="text" value="${escHtml(raw?.nombre||"")}" placeholder="Ej: Bebidas, Lácteos…" style="${inputStyle()}">
      </label>
      <div id="cf-err" style="color:var(--red);font-size:11px;display:none"></div>
      <div style="display:flex;gap:8px;margin-top:4px">
        <button id="cf-save" class="btn-primary" style="padding:7px 18px;font-size:12px">
          ${isEdit ? "Guardar cambios" : "Crear Categoría"}
        </button>
      </div>
    </div>`;

  return new Promise((resolve) => {
    body.querySelector("#cf-save").addEventListener("click", async () => {
      const errEl  = body.querySelector("#cf-err");
      const nombre = body.querySelector("#cf-nombre").value.trim();
      errEl.style.display = "none";
      if (!nombre) { errEl.textContent = "El nombre es requerido."; errEl.style.display = "block"; return; }
      try {
        const url    = isEdit ? `/api/categorias/${raw.id}` : "/api/categorias";
        const method = isEdit ? "PUT" : "POST";
        const r = await fetch(url, { method, headers: { ...getHeaders(), "Content-Type": "application/json" }, body: JSON.stringify({ nombre }) });
        const res = await r.json();
        if (!r.ok || !res.success) throw new Error(res.detail || res.message || "Error");
        resolve(true);
      } catch(err) { errEl.textContent = err.message; errEl.style.display = "block"; }
    });
  });
}
