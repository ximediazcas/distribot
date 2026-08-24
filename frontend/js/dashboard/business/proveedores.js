/* ── Proveedores CRUD ──────────────────────────────────────────────────────── */

import { getHeaders } from "../../auth.js";
import { showLoading, showError, pageHeader, emptyState, table, escHtml, jsonOrThrow, validarDocumento } from "../shared.js";
import { pushSubPanel, popSubPanel } from "./_subpanel.js";
import { createModal } from "../shared/modal.js";
import { attachPaginator } from "../../components/paginator.js";

function _tplInputStyle(extra = "") {
  return `width:100%;margin-top:4px;padding:7px;box-sizing:border-box;background:var(--surface2);border:1px solid var(--border);border-radius:6px;color:var(--text);font-size:12px;${extra}`;
}

function _tplFormProveedor(prov, tiposDoc) {
  const isEdit = !!prov;
  const inp    = _tplInputStyle;
  const tdOpts = (tiposDoc || []).map(t =>
    `<option value="${t.id}" ${isEdit && prov.tipo_documento_id === t.id ? "selected" : ""}>${escHtml(t.nombre)}</option>`
  ).join("");
  return `
    <div style="max-width:480px;display:flex;flex-direction:column;gap:10px">
      <label style="font-size:12px;color:var(--text-muted)">Nombre *
        <input id="pv-f-nombre" type="text" value="${isEdit ? escHtml(prov.nombre) : ""}" maxlength="200" style="${inp()}">
      </label>
      <div style="display:flex;gap:8px">
        <label style="font-size:12px;color:var(--text-muted);flex:1">Tipo documento
          <select id="pv-f-tipodoc" style="${inp()}">
            <option value="">— ninguno —</option>${tdOpts}
          </select>
        </label>
        <label style="font-size:12px;color:var(--text-muted);flex:1">Nro. documento
          <input id="pv-f-numdoc" type="text" value="${isEdit ? escHtml(prov.numero_documento || "") : ""}" maxlength="20" class="mono" style="${inp()}">
        </label>
      </div>
      <label style="font-size:12px;color:var(--text-muted)">Contacto
        <input id="pv-f-contacto" type="text" value="${isEdit ? escHtml(prov.contacto || "") : ""}" style="${inp()}">
      </label>
      <label style="font-size:12px;color:var(--text-muted)">Teléfono
        <input id="pv-f-tel" type="text" value="${isEdit ? escHtml(prov.telefono || "") : ""}" style="${inp()}">
      </label>
      <label style="font-size:12px;color:var(--text-muted)">Email
        <input id="pv-f-email" type="email" value="${isEdit ? escHtml(prov.email || "") : ""}" style="${inp()}">
      </label>
      <label style="font-size:12px;color:var(--text-muted)">Días de entrega promedio
        <input id="pv-f-dias" type="number" min="0" value="${isEdit ? (prov.tiempo_entrega_dias || "") : ""}" style="${inp()}">
      </label>
      <div id="pv-f-err" style="color:var(--red);font-size:11px;display:none"></div>
      <div style="display:flex;gap:8px;margin-top:4px">
        <button id="pv-f-save" class="btn-primary" style="padding:7px 18px;font-size:12px">${isEdit ? "Guardar Cambios" : "Crear Proveedor"}</button>
      </div>
    </div>`;
}

function _bindFormProveedor(body, prov, area, refreshFn, tiposDoc = []) {
  const isEdit = !!prov;
  body.querySelector("#pv-f-save").addEventListener("click", async () => {
    const nombre = body.querySelector("#pv-f-nombre").value.trim();
    const errEl  = body.querySelector("#pv-f-err");
    if (!nombre) { errEl.textContent = "El nombre es obligatorio."; errEl.style.display = "block"; return; }
    const tdVal = body.querySelector("#pv-f-tipodoc").value;

    const tipoNombre = tiposDoc.find(t => String(t.id) === tdVal)?.nombre;
    const errDoc = validarDocumento(tipoNombre, body.querySelector("#pv-f-numdoc").value);
    if (errDoc) { errEl.textContent = errDoc; errEl.style.display = "block"; return; }

    const payload = {
      nombre,
      tipo_documento_id:   tdVal ? parseInt(tdVal) : null,
      numero_documento:    body.querySelector("#pv-f-numdoc").value.trim(),
      contacto:            body.querySelector("#pv-f-contacto").value.trim(),
      telefono:            body.querySelector("#pv-f-tel").value.trim(),
      email:               body.querySelector("#pv-f-email").value.trim(),
      tiempo_entrega_dias: parseInt(body.querySelector("#pv-f-dias").value) || null,
    };
    try {
      const url    = isEdit ? `/api/finanzas/proveedores/${prov.id}` : "/api/finanzas/proveedores";
      const method = isEdit ? "PUT" : "POST";
      const r      = await fetch(url, { method, headers: { ...getHeaders(), "Content-Type": "application/json" }, body: JSON.stringify(payload) });
      await jsonOrThrow(r);
      popSubPanel(area);
      refreshFn();
    } catch (err) { errEl.textContent = err.message; errEl.style.display = "block"; }
  });
}

function _showDeleteModal(prov, refreshFn) {
  const m = createModal(`
    <div style="max-width:360px">
      <h3 style="margin:0 0 12px;font-size:14px">¿Desactivar proveedor?</h3>
      <p style="font-size:13px;color:var(--text-muted);margin:0 0 16px">Se desactivará a <strong>${escHtml(prov.nombre)}</strong>.</p>
      <div id="pv-d-err" style="color:var(--red);font-size:11px;margin-bottom:8px;display:none"></div>
      <div style="display:flex;gap:8px;justify-content:flex-end">
        <button id="pv-d-cancel" class="btn-secondary" style="padding:6px 14px;font-size:12px">Cancelar</button>
        <button id="pv-d-confirm" style="padding:6px 14px;font-size:12px;background:var(--red);border:none;border-radius:6px;color:#fff;cursor:pointer">Desactivar</button>
      </div>
    </div>`, { onClose: () => {} });
  m.querySelector("#pv-d-cancel").addEventListener("click", () => m.remove());
  m.querySelector("#pv-d-confirm").addEventListener("click", async () => {
    const errEl = m.querySelector("#pv-d-err");
    try {
      const r = await fetch(`/api/finanzas/proveedores/${prov.id}`, { method: "DELETE", headers: getHeaders() });
      await jsonOrThrow(r);
      m.remove();
      refreshFn();
    } catch (err) { errEl.textContent = err.message; errEl.style.display = "block"; }
  });
}

export async function renderPaginaProveedores(area) {
  let _page = 1, _search = "", _data = { items: [], total: 0, total_activos: 0, limite: 500 };
  let _tiposDoc = [];

  const _fetchTiposDoc = async () => {
    try {
      const r = await fetch("/api/finanzas/tipos-documentos", { headers: getHeaders() });
      if (r.ok) { const b = await r.json(); _tiposDoc = b.data || []; }
    } catch { /* ignore */ }
  };

  const _fetch = async () => {
    const params = new URLSearchParams({ page: _page, activo: "true" });
    if (_search) params.set("nombre", _search);
    const r = await fetch(`/api/finanzas/proveedores?${params}`, { headers: getHeaders() });
    if (!r.ok) throw new Error(`HTTP ${r.status}`);
    const body = await r.json();
    _data = body.data || { items: [], total: 0, total_activos: 0, limite: 500 };
  };

  const _render = async () => {
    showLoading(area, "Proveedores");
    try { await Promise.all([_fetch(), _tiposDoc.length ? Promise.resolve() : _fetchTiposDoc()]); } catch (e) { showError(area, e.message); return; }

    const rows = _data.items.map(p => ({
      ...p,
      nombre_el:   `<span style="font-weight:600">${escHtml(p.nombre)}</span>`,
      doc_el:      p.numero_documento ? `<span class="mono">${escHtml(p.numero_documento)}</span>` : `<span style="color:var(--text-muted)">—</span>`,
      entrega_str: p.tiempo_entrega_dias ? `${p.tiempo_entrega_dias}d` : "—",
      rating_str:  p.rating != null ? `★ ${parseFloat(p.rating).toFixed(1)}` : "—",
      acciones:    `<div style="display:flex;gap:5px">
                     <button data-id="${p.id}" data-action="edit" class="btn btn-sm btn-secondary">Editar</button>
                     <button data-id="${p.id}" data-action="del"  class="btn btn-sm btn-danger">Desactivar</button>
                   </div>`,
    }));

    area.innerHTML = `
      ${pageHeader({ title: "Proveedores", subtitle: `${_data.total_activos} / ${_data.limite} activos`, actions: `<button id="pv-btn-new" class="btn btn-primary">+ Nuevo Proveedor</button>` })}
      <div style="padding:20px">
        <div style="margin-bottom:12px">
          <input id="pv-search" type="text" placeholder="Buscar proveedor…" value="${_search}"
            style="padding:7px 12px;width:260px;box-sizing:border-box;background:var(--surface2);border:1px solid var(--border);border-radius:6px;color:var(--text);font-size:12px">
        </div>
        <div id="pv-table-wrap"></div>
        <div id="pv-pagination" style="display:flex;gap:8px;margin-top:12px;align-items:center;font-size:12px;color:var(--text-muted)"></div>
      </div>`;

    area.querySelector("#pv-table-wrap").innerHTML = rows.length
      ? table([
          { key: "nombre_el",   label: "Proveedor",  raw: true },
          { key: "doc_el",      label: "Documento",  raw: true },
          { key: "contacto",    label: "Contacto" },
          { key: "telefono",    label: "Teléfono" },
          { key: "entrega_str", label: "T. Entrega", cls: "is-num" },
          { key: "rating_str",  label: "Rating",     cls: "is-num" },
          { key: "acciones",    label: "",           raw: true },
        ], rows)
      : emptyState({ glyph: "⊜", title: "Sin proveedores registrados", action: `<button id="pv-btn-new-empty" class="btn btn-primary">+ Nuevo Proveedor</button>` });

    attachPaginator(area.querySelector("#pv-pagination"), {
      onPageChange: (newPage) => { _page = newPage; _render(); },
      total: _data.total,
      page: _page,
      perPage: 50,
    });

    let _timer;
    area.querySelector("#pv-search").addEventListener("input", e => {
      clearTimeout(_timer);
      _timer = setTimeout(() => { _search = e.target.value.trim(); _page = 1; _render(); }, 300);
    });

    area.querySelector("#pv-btn-new").addEventListener("click", () =>
      pushSubPanel(area, "Nuevo Proveedor", b => {
        b.innerHTML = _tplFormProveedor(null, _tiposDoc);
        _bindFormProveedor(b, null, area, () => { _page = 1; _render(); }, _tiposDoc);
      }));

    area.querySelector("#pv-table-wrap").addEventListener("click", e => {
      const btn = e.target.closest("[data-action]");
      if (!btn) return;
      const id   = parseInt(btn.dataset.id);
      const item = _data.items.find(p => p.id === id);
      if (btn.dataset.action === "edit") {
        pushSubPanel(area, "Editar Proveedor", b => {
          b.innerHTML = _tplFormProveedor(item, _tiposDoc);
          _bindFormProveedor(b, item, area, () => { _page = 1; _render(); }, _tiposDoc);
        });
      }
      if (btn.dataset.action === "del") _showDeleteModal(item, _render);
    });
  };

  _render();
}
