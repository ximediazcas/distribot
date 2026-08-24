/* ── Clientes CRUD ─────────────────────────────────────────────────────────── */

import { getHeaders } from "../../auth.js";
import { showLoading, showError, pageHeader, emptyState, table, escHtml, jsonOrThrow, validarDocumento } from "../shared.js";
import { pushSubPanel, popSubPanel } from "./_subpanel.js";
import { createModal } from "../shared/modal.js";

function _tplInputStyle(extra = "") {
  return `width:100%;margin-top:4px;padding:7px;box-sizing:border-box;background:var(--surface2);border:1px solid var(--border);border-radius:6px;color:var(--text);font-size:12px;${extra}`;
}

function _tplFormCliente(cliente, tiposDoc) {
  const isEdit = !!cliente;
  const inp    = _tplInputStyle;
  const tdOpts = (tiposDoc || []).map(t =>
    `<option value="${t.id}" ${isEdit && cliente.tipo_documento_id === t.id ? "selected" : ""}>${escHtml(t.nombre)}</option>`
  ).join("");
  return `
    <div style="max-width:480px;display:flex;flex-direction:column;gap:10px">
      <label style="font-size:12px;color:var(--text-muted)">Nombre *
        <input id="cl-f-nombre" type="text" value="${isEdit ? escHtml(cliente.nombre) : ""}" maxlength="200" style="${inp()}">
      </label>
      <div style="display:flex;gap:8px">
        <label style="font-size:12px;color:var(--text-muted);flex:1">Tipo de Documento
          <select id="cl-f-tipo" style="${inp()}">
            <option value="">— ninguno —</option>${tdOpts}
          </select>
        </label>
        <label style="font-size:12px;color:var(--text-muted);flex:1">Nro. Documento
          <input id="cl-f-numdoc" type="text" value="${isEdit ? escHtml(cliente.numero_documento || "") : ""}" maxlength="20"
            class="mono" style="${inp()}">
        </label>
      </div>
      <label style="font-size:12px;color:var(--text-muted)">Teléfono
        <input id="cl-f-tel" type="text" value="${isEdit ? escHtml(cliente.telefono || "") : ""}" style="${inp()}">
      </label>
      <label style="font-size:12px;color:var(--text-muted)">Email
        <input id="cl-f-email" type="email" value="${isEdit ? escHtml(cliente.email || "") : ""}" style="${inp()}">
      </label>
      <label style="font-size:12px;color:var(--text-muted)">Dirección
        <input id="cl-f-dir" type="text" value="${isEdit ? escHtml(cliente.direccion || "") : ""}" style="${inp()}">
      </label>
      <div id="cl-f-err" style="color:var(--red);font-size:11px;display:none"></div>
      <div style="display:flex;gap:8px;margin-top:4px">
        <button id="cl-f-save" class="btn-primary" style="padding:7px 18px;font-size:12px">${isEdit ? "Guardar Cambios" : "Crear Cliente"}</button>
      </div>
    </div>`;
}

function _bindFormCliente(body, cliente, area, refreshFn, tiposDoc = []) {
  const isEdit = !!cliente;
  body.querySelector("#cl-f-save").addEventListener("click", async () => {
    const nombre = body.querySelector("#cl-f-nombre").value.trim();
    const errEl  = body.querySelector("#cl-f-err");
    if (!nombre) { errEl.textContent = "El nombre es obligatorio."; errEl.style.display = "block"; return; }
    const tdVal = body.querySelector("#cl-f-tipo").value;

    const tipoNombre = tiposDoc.find(t => String(t.id) === tdVal)?.nombre;
    const errDoc = validarDocumento(tipoNombre, body.querySelector("#cl-f-numdoc").value);
    if (errDoc) { errEl.textContent = errDoc; errEl.style.display = "block"; return; }

    const payload = {
      nombre,
      tipo_documento_id: tdVal ? parseInt(tdVal) : null,
      numero_documento:  body.querySelector("#cl-f-numdoc").value.trim(),
      telefono:  body.querySelector("#cl-f-tel").value.trim(),
      email:     body.querySelector("#cl-f-email").value.trim(),
      direccion: body.querySelector("#cl-f-dir").value.trim(),
    };
    try {
      const url    = isEdit ? `/api/clientes/${cliente.id}` : "/api/clientes";
      const method = isEdit ? "PUT" : "POST";
      const r      = await fetch(url, { method, headers: { ...getHeaders(), "Content-Type": "application/json" }, body: JSON.stringify(payload) });
      await jsonOrThrow(r);
      popSubPanel(area);
      refreshFn();
    } catch (err) { errEl.textContent = err.message; errEl.style.display = "block"; }
  });
}

function _showDeleteModal(cliente, refreshFn) {
  const m = createModal(`
    <div style="max-width:360px">
      <h3 style="margin:0 0 12px;font-size:14px">¿Desactivar cliente?</h3>
      <p style="font-size:13px;color:var(--text-muted);margin:0 0 16px">
        Se desactivará a <strong>${escHtml(cliente.nombre)}</strong>. No se eliminará permanentemente.
      </p>
      <div id="cl-d-err" style="color:var(--red);font-size:11px;margin-bottom:8px;display:none"></div>
      <div style="display:flex;gap:8px;justify-content:flex-end">
        <button id="cl-d-cancel" class="btn-secondary" style="padding:6px 14px;font-size:12px">Cancelar</button>
        <button id="cl-d-confirm" style="padding:6px 14px;font-size:12px;background:var(--red);border:none;border-radius:6px;color:#fff;cursor:pointer">Desactivar</button>
      </div>
    </div>`, { onClose: () => {} });
  m.querySelector("#cl-d-cancel").addEventListener("click", () => m.remove());
  m.querySelector("#cl-d-confirm").addEventListener("click", async () => {
    const errEl = m.querySelector("#cl-d-err");
    try {
      const r = await fetch(`/api/clientes/${cliente.id}`, { method: "DELETE", headers: getHeaders() });
      await jsonOrThrow(r);
      m.remove();
      refreshFn();
    } catch (err) { errEl.textContent = err.message; errEl.style.display = "block"; }
  });
}

export async function renderPaginaClientes(area) {
  let _page = 1, _search = "", _data = { items: [], total: 0, total_activos: 0, limite: 5000 };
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
    const r = await fetch(`/api/clientes?${params}`, { headers: getHeaders() });
    if (!r.ok) throw new Error(`HTTP ${r.status}`);
    const body = await r.json();
    _data = body.data || { items: [], total: 0, total_activos: 0, limite: 5000 };
  };

  const _render = async () => {
    showLoading(area, "Clientes");
    try { await Promise.all([_fetch(), _tiposDoc.length ? Promise.resolve() : _fetchTiposDoc()]); } catch (e) { showError(area, e.message); return; }

    const rows = _data.items.map(c => ({
      ...c,
      nombre_el:   `<span style="font-weight:600">${escHtml(c.nombre)}</span>`,
      tipo_doc_el: `<span class="mono" style="font-size:11px;color:var(--text-muted)">${escHtml(c.tipo_documento || "—")}</span>`,
      doc_el:      c.numero_documento ? `<span class="mono">${escHtml(c.numero_documento)}</span>` : `<span style="color:var(--text-muted)">—</span>`,
      acciones:    `<div style="display:flex;gap:6px">
                     <button data-id="${c.id}" data-action="edit" class="btn-secondary" style="padding:3px 8px;font-size:11px">Editar</button>
                     <button data-id="${c.id}" data-action="del"  class="btn-danger" style="padding:3px 8px;font-size:11px;background:rgba(244,112,103,.15);border:1px solid var(--red);color:var(--red);border-radius:4px;cursor:pointer">Desactivar</button>
                   </div>`,
    }));

    area.innerHTML = `
      ${pageHeader({ title: "Clientes", subtitle: `${_data.total_activos} / ${_data.limite} activos`, actions: `<button id="cl-btn-new" class="btn btn-primary">+ Nuevo Cliente</button>` })}
      <div style="padding:20px">
        <div style="margin-bottom:12px">
          <input id="cl-search" type="text" placeholder="Buscar por nombre…" value="${_search}"
            style="padding:7px 12px;width:280px;box-sizing:border-box;background:var(--surface2);border:1px solid var(--border);border-radius:6px;color:var(--text);font-size:12px">
        </div>
        <div id="cl-table-wrap"></div>
        <div id="cl-pagination" style="display:flex;gap:8px;margin-top:12px;align-items:center;font-size:12px;color:var(--text-muted)"></div>
      </div>`;

    area.querySelector("#cl-table-wrap").innerHTML = rows.length
      ? table([
          { key: "nombre_el",   label: "Nombre",    raw: true },
          { key: "tipo_doc_el", label: "Tipo Doc.", raw: true },
          { key: "doc_el",      label: "Documento", raw: true },
          { key: "telefono",    label: "Teléfono" },
          { key: "email",       label: "Email" },
          { key: "acciones",    label: "",          raw: true },
        ], rows)
      : emptyState({ glyph: "◐", title: "Sin clientes registrados", action: `<button id="cl-btn-new-empty" class="btn btn-primary">+ Nuevo Cliente</button>` });

    // Paginación
    const totalPages = Math.ceil(_data.total / 50);
    if (totalPages > 1) {
      area.querySelector("#cl-pagination").innerHTML =
        `<span>Página ${_page} de ${totalPages}</span>` +
        (_page > 1 ? `<button id="cl-prev" class="btn-secondary" style="padding:4px 10px;font-size:11px">← Anterior</button>` : "") +
        (_page < totalPages ? `<button id="cl-next" class="btn-secondary" style="padding:4px 10px;font-size:11px">Siguiente →</button>` : "");
      area.querySelector("#cl-prev")?.addEventListener("click", () => { _page--; _render(); });
      area.querySelector("#cl-next")?.addEventListener("click", () => { _page++; _render(); });
    }

    // Búsqueda con debounce
    let _timer;
    area.querySelector("#cl-search").addEventListener("input", e => {
      clearTimeout(_timer);
      _timer = setTimeout(() => { _search = e.target.value.trim(); _page = 1; _render(); }, 300);
    });

    // Nuevo cliente
    area.querySelector("#cl-btn-new").addEventListener("click", () =>
      pushSubPanel(area, "Nuevo Cliente", b => {
        b.innerHTML = _tplFormCliente(null, _tiposDoc);
        _bindFormCliente(b, null, area, () => { _page = 1; _render(); }, _tiposDoc);
      }));

    // Acciones de tabla (editar / desactivar)
    area.querySelector("#cl-table-wrap").addEventListener("click", e => {
      const btn = e.target.closest("[data-action]");
      if (!btn) return;
      const id   = parseInt(btn.dataset.id);
      const item = _data.items.find(c => c.id === id);
      if (btn.dataset.action === "edit") {
        pushSubPanel(area, "Editar Cliente", b => {
          b.innerHTML = _tplFormCliente(item, _tiposDoc);
          _bindFormCliente(b, item, area, () => { _page = 1; _render(); }, _tiposDoc);
        });
      }
      if (btn.dataset.action === "del") _showDeleteModal(item, _render);
    });
  };

  _render();
}
