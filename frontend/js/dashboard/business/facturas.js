/* ── Facturas CRUD ─────────────────────────────────────────────────────────── */

import { getHeaders } from "../../auth.js";
import { escHtml } from "../../utils.js";
import {
  showLoading, showError, pageHeader, emptyState,
  table, badge, fmtFecha, fmtMoney,
  jsonOrThrow, fetchPanelData, summaryCard,
} from "../shared.js";
import { fetchKpisData } from "../kpis.js";
import { pushSubPanel, popSubPanel } from "./_subpanel.js";
import { createModal } from "../shared/modal.js";

function _tplInputStyle(extra = "") {
  return `width:100%;margin-top:4px;padding:7px;box-sizing:border-box;background:var(--surface2);border:1px solid var(--border);border-radius:6px;color:var(--text);font-size:12px;${extra}`;
}

function _tplItemRow() {
  return `
    <td><input type="text" placeholder="Descripción" class="fz-desc" style="width:100%;padding:5px;background:var(--surface2);border:1px solid var(--border);border-radius:5px;color:var(--text);font-size:11px;box-sizing:border-box"></td>
    <td><input type="number" min="1" placeholder="0" class="fz-qty" style="width:100%;padding:5px;background:var(--surface2);border:1px solid var(--border);border-radius:5px;color:var(--text);font-size:11px;box-sizing:border-box"></td>
    <td><input type="number" min="0" step="0.01" placeholder="0.00" class="fz-price" style="width:100%;padding:5px;background:var(--surface2);border:1px solid var(--border);border-radius:5px;color:var(--text);font-size:11px;box-sizing:border-box"></td>
    <td><button class="fz-rm" style="padding:3px 7px;background:none;border:1px solid var(--border);border-radius:4px;color:var(--red);cursor:pointer;font-size:11px">✕</button></td>`;
}

function _calcTotal(tbody) {
  let subtotal = 0;
  tbody.querySelectorAll("tr").forEach(tr => {
    subtotal += (parseFloat(tr.querySelector(".fz-qty")?.value) || 0)
              * (parseFloat(tr.querySelector(".fz-price")?.value) || 0);
  });
  return subtotal;
}

function _renderFormFactura(body, clientes, area, refreshFn) {
  const inp = _tplInputStyle;
  body.innerHTML = `
    <div style="max-width:600px;display:flex;flex-direction:column;gap:10px">
      <label style="font-size:12px;color:var(--text-muted)">Cliente *
        <select id="fz-f-cli" style="${inp()}">
          <option value="">Seleccionar cliente...</option>
          ${clientes.map(c => `<option value="${c.id}">${escHtml(c.nombre)}</option>`).join("")}
        </select>
      </label>
      <div style="font-size:12px;color:var(--text-muted);font-weight:600;margin-top:4px">Ítems</div>
      <table class="form-items-table">
        <thead><tr><th>Descripción</th><th style="width:70px">Qty</th><th style="width:90px">P. Unit</th><th style="width:30px"></th></tr></thead>
        <tbody id="fz-f-items"></tbody>
      </table>
      <button id="fz-f-add" class="btn-secondary" style="padding:4px 10px;font-size:11px;align-self:flex-start">+ Añadir ítem</button>
      <label style="font-size:12px;color:var(--text-muted)">Fecha Vencimiento
        <input id="fz-f-fvenc" type="date" style="${inp()}">
      </label>
      <div id="fz-f-total" class="mono" style="font-size:13px;text-align:right;color:var(--green);font-weight:600"></div>
      <div id="fz-f-err" style="color:var(--red);font-size:11px;display:none"></div>
      <div style="display:flex;gap:8px;margin-top:4px">
        <button id="fz-f-save" class="btn-primary" style="padding:7px 18px;font-size:12px">Crear Factura</button>
      </div>
    </div>`;

  const tbody = body.querySelector("#fz-f-items");

  const _updateTotal = () => {
    const subtotal = _calcTotal(tbody);
    const igv      = subtotal * 0.18;
    body.querySelector("#fz-f-total").textContent =
      `Subtotal: ${fmtMoney(subtotal)} + IGV 18%: ${fmtMoney(igv)} = Total: ${fmtMoney(subtotal + igv)}`;
  };

  const _addRow = () => {
    const tr = document.createElement("tr");
    tr.innerHTML = _tplItemRow();
    tr.querySelectorAll("input").forEach(i => i.addEventListener("input", _updateTotal));
    tr.querySelector(".fz-rm").addEventListener("click", () => { tr.remove(); _updateTotal(); });
    tbody.appendChild(tr);
  };
  _addRow();

  body.querySelector("#fz-f-add").addEventListener("click", _addRow);
  body.querySelector("#fz-f-save").addEventListener("click", async () => {
    const cliente_id = parseInt(body.querySelector("#fz-f-cli").value);
    const errEl      = body.querySelector("#fz-f-err");
    if (!cliente_id) { errEl.textContent = "Selecciona un cliente."; errEl.style.display = "block"; return; }
    const items = [];
    tbody.querySelectorAll("tr").forEach(tr => {
      const desc  = tr.querySelector(".fz-desc")?.value.trim();
      const qty   = parseFloat(tr.querySelector(".fz-qty")?.value) || 0;
      const price = parseFloat(tr.querySelector(".fz-price")?.value) || 0;
      if (desc && qty > 0) items.push({ producto: desc, cantidad: qty, precio_unit: price });
    });
    if (!items.length) { errEl.textContent = "Agrega al menos un ítem válido."; errEl.style.display = "block"; return; }
    const payload = { cliente_id, items, fecha_vencimiento: body.querySelector("#fz-f-fvenc").value || null };
    try {
      const r = await fetch("/api/finanzas/facturas", { method: "POST", headers: { ...getHeaders(), "Content-Type": "application/json" }, body: JSON.stringify(payload) });
      await jsonOrThrow(r);
      popSubPanel(area);
      refreshFn();
    } catch (err) { errEl.textContent = err.message; errEl.style.display = "block"; }
  });
}

async function _abrirFormFactura(area, refreshFn) {
  let clientes = [];
  try {
    const r  = await fetch("/api/clientes?page=1", { headers: getHeaders() });
    clientes = (await jsonOrThrow(r)).data?.items || [];
  } catch {
    // ponytail: sin lista no se puede facturar; el form se abre igual y avisa
  }
  pushSubPanel(area, "Nueva Factura", b => {
    _renderFormFactura(b, clientes, area, refreshFn);
    if (!clientes.length) {
      const err = b.querySelector("#fz-f-err");
      err.textContent  = "No hay clientes registrados. Crea uno en la sección Clientes antes de facturar.";
      err.style.display = "block";
    }
  });
}

function _showAnularModal(id, rows, refreshFn) {
  const factura = rows.find(r => r.id === id);
  const m       = createModal(`
    <div style="max-width:380px">
      <h3 style="margin:0 0 12px;font-size:14px">Anular Factura</h3>
      <p style="font-size:13px;color:var(--text-muted);margin:0 0 10px">Factura: <strong class="mono">${escHtml(factura?.numero || id)}</strong></p>
      <label style="font-size:12px;color:var(--text-muted)">Motivo de anulación *
        <textarea id="fz-a-motivo" rows="3" style="width:100%;margin-top:4px;padding:7px;box-sizing:border-box;background:var(--surface2);border:1px solid var(--border);border-radius:6px;color:var(--text);font-size:12px;resize:none"></textarea>
      </label>
      <div id="fz-a-err" style="color:var(--red);font-size:11px;margin-top:8px;display:none"></div>
      <div style="display:flex;gap:8px;justify-content:flex-end;margin-top:16px">
        <button id="fz-a-cancel" class="btn-secondary" style="padding:6px 14px;font-size:12px">Cancelar</button>
        <button id="fz-a-confirm" style="padding:6px 14px;font-size:12px;background:var(--red);border:none;border-radius:6px;color:#fff;cursor:pointer">Anular Factura</button>
      </div>
    </div>`, { onClose: () => {} });
  m.querySelector("#fz-a-cancel").addEventListener("click", () => m.remove());
  m.querySelector("#fz-a-confirm").addEventListener("click", async () => {
    const motivo = m.querySelector("#fz-a-motivo").value.trim();
    const errEl  = m.querySelector("#fz-a-err");
    if (!motivo) { errEl.textContent = "El motivo es obligatorio."; errEl.style.display = "block"; return; }
    try {
      const r = await fetch(`/api/finanzas/facturas/${id}/anular`, { method: "PUT", headers: { ...getHeaders(), "Content-Type": "application/json" }, body: JSON.stringify({ motivo }) });
      await jsonOrThrow(r);
      m.remove();
      refreshFn();
    } catch (err) { errEl.textContent = err.message; errEl.style.display = "block"; }
  });
}

export async function renderPaginaFacturas(area) {
  const _render = async () => {
    showLoading(area, "Facturas");
    let rows;
    try { rows = await fetchPanelData("facturas"); } catch (e) { showError(area, e.message); return; }

    const mapped = rows.map(r => ({
      ...r,
      numero_el:  `<span class="mono" style="font-weight:600">${escHtml(r.numero || "—")}</span>`,
      cliente_el: escHtml(r.cliente?.nombre || r.cliente || "—"),
      total_el:   `<span class="mono">${fmtMoney(r.total)}</span>`,
      estado_el:  badge(r.estado),
      fecha_el:   fmtFecha(r.fecha),
      acciones:   r.estado === "pendiente"
        ? `<button data-id="${r.id}" data-action="anular" style="padding:3px 8px;font-size:11px;background:rgba(244,112,103,.15);border:1px solid var(--red);color:var(--red);border-radius:4px;cursor:pointer">Anular</button>`
        : "",
    }));

    const kpis     = await fetchKpisData().catch(() => null);
    const kpiHtml  = kpis ? `
      <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:12px;margin-bottom:20px">
        ${summaryCard("Facturado Mes",  fmtMoney(kpis.total_facturado_mes ?? 0), "emitido este mes")}
        ${summaryCard("Pend. de Cobro", (kpis.facturas_pendientes ?? 0).toString(), fmtMoney(kpis.monto_pendiente ?? 0), "var(--yellow)")}
        ${summaryCard("Cobros del Mes", fmtMoney(kpis.cobros_mes ?? 0), "pagos recibidos", "var(--green)")}
        ${summaryCard("Fact. Vencidas", (kpis.facturas_vencidas ?? 0).toString(), "sin cobrar", "var(--red)")}
      </div>` : "";

    area.innerHTML = `
      ${pageHeader({ title: "Facturas", subtitle: "Emisión y seguimiento de cobros", actions: `<button id="fz-btn-new" class="btn btn-primary">+ Nueva Factura</button>` })}
      <div style="padding:20px">
        ${kpiHtml}
        <div id="fz-table-wrap"></div>
      </div>`;

    area.querySelector("#fz-table-wrap").innerHTML = mapped.length
      ? table([
          { key: "numero_el",  label: "N° Factura", raw: true },
          { key: "cliente_el", label: "Cliente" },
          { key: "total_el",   label: "Total",      raw: true, cls: "is-num" },
          { key: "estado_el",  label: "Estado",     raw: true },
          { key: "fecha_el",   label: "Fecha" },
          { key: "acciones",   label: "",           raw: true },
        ], mapped)
      : emptyState({ glyph: "⊞", title: "Sin facturas registradas", action: `<button id="fz-btn-new-empty" class="btn btn-primary">+ Nueva Factura</button>` });

    area.querySelector("#fz-btn-new").addEventListener("click", () => _abrirFormFactura(area, _render));

    area.querySelector("#fz-table-wrap").addEventListener("click", e => {
      const btn = e.target.closest("[data-action]");
      if (!btn) return;
      if (btn.dataset.action === "anular") _showAnularModal(parseInt(btn.dataset.id), rows, _render);
    });
  };

  _render();
}
