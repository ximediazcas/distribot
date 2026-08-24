/* ── Órdenes de Compra CRUD ────────────────────────────────────────────────── */

import { getHeaders } from "../../auth.js";
import {
  showLoading, showError, showToast, pageHeader, emptyState,
  table, badge, fmtFecha, fmtMoney,
  escHtml, jsonOrThrow, fetchPanelData, getPanelConfig,
} from "../shared.js";
import { pushSubPanel, popSubPanel } from "./_subpanel.js";

// Transiciones de estado por rol — espejo de _TRANSICIONES_ORDEN/_TRANSICIONES_ROL
// del backend, que es la fuente de verdad: si se desincroniza, el backend responde
// 400 con el detalle de las transiciones permitidas.
function _getEstadosOC(panelType) {
  if (panelType === "finanzas")  return { pendiente: ["aprobada", "cancelada"], aprobada: [], en_proceso: ["cancelada"], recibida: [], cancelada: [] };
  if (panelType === "logistica") return { pendiente: [], aprobada: ["recibida"], en_proceso: ["recibida"], recibida: [], cancelada: [] };
  return { pendiente: ["aprobada", "cancelada"], aprobada: ["en_proceso", "cancelada", "recibida"], en_proceso: ["recibida", "cancelada"], recibida: [], cancelada: [] };
}

// Espejo de _ESTADOS_ORDEN_EDITABLE del backend
const _EDITABLE_OC = new Set(["pendiente", "aprobada", "en_proceso"]);

// Paneles que pueden crear/editar órdenes — espejo de _ROL_LOGISTICA del backend
const _PANELES_COMPRA = new Set(["admin", "finanzas", "logistica"]);

const _BTN_STYLE = {
  aprobada:   "background:var(--blue);color:#fff;border-color:var(--blue)",
  recibida:   "background:var(--green);color:#000;border-color:var(--green)",
  en_proceso: "background:var(--yellow);color:#000;border-color:var(--yellow)",
  cancelada:  "background:var(--red);color:#fff;border-color:var(--red)",
};
const _BTN_LABEL = {
  aprobada:   "Aprobar",
  en_proceso: "En Proceso",
  recibida:   "Marcar Recibida",
  cancelada:  "Cancelar",
};

function _tplInputStyle(extra = "") {
  return `width:100%;margin-top:4px;padding:7px;box-sizing:border-box;background:var(--surface2);border:1px solid var(--border);border-radius:6px;color:var(--text);font-size:12px;${extra}`;
}

function _tplItemRow() {
  return `
    <td><input type="text" placeholder="Descripción" class="oc-desc" style="width:100%;padding:5px;background:var(--surface2);border:1px solid var(--border);border-radius:5px;color:var(--text);font-size:11px;box-sizing:border-box"></td>
    <td><input type="number" min="1" placeholder="0" class="oc-qty" style="width:100%;padding:5px;background:var(--surface2);border:1px solid var(--border);border-radius:5px;color:var(--text);font-size:11px;box-sizing:border-box"></td>
    <td><input type="number" min="0" step="0.01" placeholder="0.00" class="oc-price" style="width:100%;padding:5px;background:var(--surface2);border:1px solid var(--border);border-radius:5px;color:var(--text);font-size:11px;box-sizing:border-box"></td>
    <td><button class="oc-rm" style="padding:3px 7px;background:none;border:1px solid var(--border);border-radius:4px;color:var(--red);cursor:pointer;font-size:11px">✕</button></td>`;
}

function _renderFormOrden(body, proveedores, area, refreshFn, orden = null) {
  const esEdicion = !!orden;
  const inp     = _tplInputStyle;
  const provOpts = proveedores.filter(p => p.activo !== false).map(p =>
    `<option value="${p.id}" ${orden && orden.proveedor_id === p.id ? "selected" : ""}>${escHtml(p.nombre)}</option>`
  ).join("");

  body.innerHTML = `
    <div style="max-width:700px;display:flex;flex-direction:column;gap:10px">
      <label style="font-size:12px;color:var(--text-muted)">Proveedor *
        <select id="oc-f-prov" style="${inp()}" ${esEdicion ? "disabled" : ""}>
          <option value="">— seleccionar —</option>${provOpts}
        </select>
      </label>
      <div id="oc-f-prods-panel" style="display:none;background:var(--surface2);border:1px solid var(--border);border-radius:6px;padding:10px;max-height:180px;overflow-y:auto">
        <div style="font-size:11px;color:var(--text-muted);margin-bottom:6px;font-weight:600">Productos vinculados — click para agregar</div>
        <div id="oc-f-prods-list" style="display:flex;flex-wrap:wrap;gap:4px"></div>
      </div>
      <div style="font-size:12px;color:var(--text-muted);font-weight:600;margin-top:4px">Ítems *</div>
      <table class="form-items-table">
        <thead><tr><th>Descripción</th><th style="width:70px">Qty</th><th style="width:90px">P. Unit</th><th style="width:30px"></th></tr></thead>
        <tbody id="oc-f-items"></tbody>
      </table>
      <button id="oc-f-add" class="btn-secondary" style="padding:4px 10px;font-size:11px;align-self:flex-start">+ Añadir ítem manual</button>
      <label style="font-size:12px;color:var(--text-muted)">Fecha Entrega Estimada
        <input id="oc-f-fent" type="date" style="${inp()}" value="${orden?.fecha_entrega ? String(orden.fecha_entrega).slice(0, 10) : ""}">
      </label>
      <div id="oc-f-total" class="mono" style="font-size:13px;text-align:right;color:var(--blue);font-weight:600"></div>
      <div id="oc-f-err" style="color:var(--red);font-size:11px;display:none"></div>
      <div style="display:flex;gap:8px;margin-top:4px">
        <button id="oc-f-save" class="btn-primary" style="padding:7px 18px;font-size:12px">${esEdicion ? "Guardar Cambios" : "Crear Orden"}</button>
      </div>
    </div>`;

  const tbody = body.querySelector("#oc-f-items");
  const prodsPanel = body.querySelector("#oc-f-prods-panel");
  const prodsList  = body.querySelector("#oc-f-prods-list");

  const _updateTotal = () => {
    let total = 0;
    tbody.querySelectorAll("tr").forEach(tr => {
      total += (parseFloat(tr.querySelector(".oc-qty")?.value) || 0)
             * (parseFloat(tr.querySelector(".oc-price")?.value) || 0);
    });
    body.querySelector("#oc-f-total").textContent = `Total: ${fmtMoney(total)}`;
  };
  const _addRow = (nombre = "", precio = 0, prodId = null, cantidad = null) => {
    const tr = document.createElement("tr");
    tr.innerHTML = _tplItemRow();
    if (nombre)   tr.querySelector(".oc-desc").value  = nombre;
    if (precio)   tr.querySelector(".oc-price").value = precio;
    if (cantidad) tr.querySelector(".oc-qty").value   = cantidad;
    if (prodId) tr.dataset.productoId = prodId;
    tr.querySelectorAll("input").forEach(i => i.addEventListener("input", _updateTotal));
    tr.querySelector(".oc-rm").addEventListener("click", () => { tr.remove(); _updateTotal(); });
    tbody.appendChild(tr);
    _updateTotal();
  };

  // Load products when proveedor changes
  body.querySelector("#oc-f-prov").addEventListener("change", async () => {
    const provId = parseInt(body.querySelector("#oc-f-prov").value);
    if (!provId) { prodsPanel.style.display = "none"; return; }
    try {
      const r = await fetch(`/api/finanzas/proveedores/${provId}/productos`, { headers: getHeaders() });
      if (!r.ok) { prodsPanel.style.display = "none"; return; }
      const res = await r.json();
      const prods = res.data || [];
      if (!prods.length) { prodsPanel.style.display = "none"; return; }
      prodsList.innerHTML = prods.map(p =>
        `<button type="button" data-prod-id="${p.producto_id}" data-nombre="${escHtml(p.nombre)}" data-precio="${p.precio_compra || 0}"
          class="btn-secondary" style="padding:3px 8px;font-size:11px;cursor:pointer">${escHtml(p.nombre)}</button>`
      ).join("");
      prodsPanel.style.display = "";
      prodsList.querySelectorAll("button").forEach(btn => {
        btn.addEventListener("click", () => {
          _addRow(btn.dataset.nombre, parseFloat(btn.dataset.precio) || 0, btn.dataset.prodId);
        });
      });
    } catch { prodsPanel.style.display = "none"; }
  });

  // En edición, precargar los ítems existentes
  if (esEdicion) (orden.items || []).forEach(it =>
    _addRow(it.nombre, it.precio_unit, it.producto_id, it.cantidad));

  body.querySelector("#oc-f-add").addEventListener("click", () => _addRow());
  body.querySelector("#oc-f-save").addEventListener("click", async () => {
    const provId = parseInt(body.querySelector("#oc-f-prov").value) || orden?.proveedor_id;
    const errEl  = body.querySelector("#oc-f-err");
    if (!provId) { errEl.textContent = "Selecciona un proveedor."; errEl.style.display = "block"; return; }
    const items = [];
    tbody.querySelectorAll("tr").forEach(tr => {
      const desc  = tr.querySelector(".oc-desc")?.value.trim();
      const qty   = parseFloat(tr.querySelector(".oc-qty")?.value) || 0;
      const price = parseFloat(tr.querySelector(".oc-price")?.value) || 0;
      const prodId = tr.dataset.productoId ? parseInt(tr.dataset.productoId) : null;
      if (desc && qty > 0) items.push({ producto_id: prodId, nombre: desc, cantidad: qty, precio_unit: price });
    });
    if (!items.length) { errEl.textContent = "Agrega al menos un ítem válido."; errEl.style.display = "block"; return; }
    const fechaEntrega = body.querySelector("#oc-f-fent").value || null;
    const payload = esEdicion
      ? { items, fecha_entrega: fechaEntrega }
      : { proveedor_id: provId, items, fecha_entrega: fechaEntrega };
    try {
      const r = await fetch(
        esEdicion ? `/api/finanzas/ordenes/${orden.id}` : "/api/finanzas/ordenes",
        {
          method: esEdicion ? "PUT" : "POST",
          headers: { ...getHeaders(), "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        },
      );
      await jsonOrThrow(r);
      popSubPanel(area);
      refreshFn();
    } catch (err) { errEl.textContent = err.message; errEl.style.display = "block"; }
  });
}

export async function renderPaginaOrdenesCompra(area) {
  const panelType    = getPanelConfig()?.panel_type;
  const puedeCrear   = _PANELES_COMPRA.has(panelType);
  const _ESTADOS_OC  = _getEstadosOC(panelType);

  const _render = async () => {
    showLoading(area, "Órdenes de Compra");
    let rows, proveedores;
    try {
      [rows, proveedores] = await Promise.all([fetchPanelData("ordenes-compra"), fetchPanelData("proveedores")]);
    } catch (e) { showError(area, e.message); return; }

    const mapped = rows.map(r => {
      const btns    = (_ESTADOS_OC[r.estado] || []);
      const editBtn = puedeCrear && _EDITABLE_OC.has(r.estado)
        ? `<button data-id="${r.id}" data-action="editar"
             style="padding:3px 10px;font-size:11px;font-weight:600;border:1px solid var(--border);border-radius:4px;cursor:pointer;background:none;color:var(--text)"
           >Editar</button>`
        : "";
      return {
        proveedor_el: escHtml(r.proveedor || "—"),
        items_el:     `${Array.isArray(r.items) ? r.items.length : "—"} ítems`,
        total_el:     `<span class="mono">${fmtMoney(r.total)}</span>`,
        estado_el:    badge(r.estado),
        fecha_c:      fmtFecha(r.fecha_creacion),
        fecha_e:      fmtFecha(r.fecha_entrega),
        acciones:     (btns.length || editBtn)
          ? `<div style="display:flex;gap:4px;flex-wrap:wrap">${btns.map(s =>
              `<button data-id="${r.id}" data-estado="${s}" data-action="estado"
                style="padding:3px 10px;font-size:11px;font-weight:600;border:1px solid;border-radius:4px;cursor:pointer;${_BTN_STYLE[s] || ''}"
              >${_BTN_LABEL[s] ?? s}</button>`
            ).join("")}${editBtn}</div>`
          : "",
      };
    });

    area.innerHTML = `
      ${pageHeader({ title: "Órdenes de Compra", subtitle: "Seguimiento de compras a proveedores", actions: puedeCrear ? `<button id="oc-btn-new" class="btn btn-primary">+ Nueva Orden</button>` : "" })}
      <div style="padding:20px"><div id="oc-table-wrap"></div></div>`;

    area.querySelector("#oc-table-wrap").innerHTML = mapped.length
      ? table([
          { key: "proveedor_el", label: "Proveedor" },
          { key: "items_el",     label: "Ítems",        raw: true },
          { key: "total_el",     label: "Total",        raw: true, cls: "is-num" },
          { key: "estado_el",    label: "Estado",       raw: true },
          { key: "fecha_c",      label: "Creación" },
          { key: "fecha_e",      label: "Entrega Est." },
          { key: "acciones",     label: "",             raw: true },
        ], mapped)
      : emptyState({ glyph: "⊜", title: "Sin órdenes de compra", hint: "Crea una orden para iniciar el proceso de compra." });

    area.querySelector("#oc-btn-new")?.addEventListener("click", () =>
      pushSubPanel(area, "Nueva Orden de Compra", b => _renderFormOrden(b, proveedores, area, _render)));

    area.querySelector("#oc-table-wrap").addEventListener("click", async e => {
      const btn = e.target.closest("[data-action]");
      if (!btn) return;
      const id = parseInt(btn.dataset.id);

      if (btn.dataset.action === "editar") {
        const orden = rows.find(o => o.id === id);
        if (orden) pushSubPanel(area, `Editar Orden #${id}`,
          b => _renderFormOrden(b, proveedores, area, _render, orden));
        return;
      }

      if (btn.dataset.action !== "estado") return;
      try {
        const r = await fetch(`/api/finanzas/ordenes/${id}/estado`, { method: "PUT", headers: { ...getHeaders(), "Content-Type": "application/json" }, body: JSON.stringify({ estado: btn.dataset.estado }) });
        await jsonOrThrow(r);
        _render();
      } catch (err) { showToast(err.message, "error"); }
    });
  };

  _render();
}
