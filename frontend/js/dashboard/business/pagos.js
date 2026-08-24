/* ── Pagos CRUD ────────────────────────────────────────────────────────────── */

import { getHeaders } from "../../auth.js";
import { escHtml } from "../../utils.js";
import {
  showLoading, showError, pageHeader, emptyState,
  table, badge, fmtFecha, fmtMoney,
  extractError, fetchPanelData,
} from "../shared.js";
import { pushSubPanel, popSubPanel } from "./_subpanel.js";

function _tplInputStyle(extra = "") {
  return `width:100%;margin-top:4px;padding:7px;box-sizing:border-box;background:var(--surface2);border:1px solid var(--border);border-radius:6px;color:var(--text);font-size:12px;${extra}`;
}

function _renderFormPago(body, facturasPend, area, refreshFn) {
  const inp = _tplInputStyle;
  body.innerHTML = `
    <div style="max-width:480px;display:flex;flex-direction:column;gap:10px">
      <label style="font-size:12px;color:var(--text-muted)">Factura *
        <select id="pg-f-fac" style="${inp()}">
          <option value="">— seleccionar —</option>
          ${facturasPend.map(f => `<option value="${f.id}" data-total="${f.total}" data-pagado="${f.pagado || 0}">${escHtml(f.numero)} — ${fmtMoney(f.total)}</option>`).join("")}
        </select>
      </label>
      <div id="pg-f-saldo" class="mono" style="font-size:11px;color:var(--text-muted)"></div>
      <label style="font-size:12px;color:var(--text-muted)">Monto *
        <input id="pg-f-monto" type="number" min="0.01" step="0.01" placeholder="0.00" style="${inp()}">
      </label>
      <label style="font-size:12px;color:var(--text-muted)">Método de Pago *
        <select id="pg-f-metodo" style="${inp()}">
          <option value="efectivo">Efectivo</option>
          <option value="transferencia">Transferencia</option>
          <option value="tarjeta">Tarjeta</option>
          <option value="yape">Yape</option>
          <option value="plin">Plin</option>
        </select>
      </label>
      <label style="font-size:12px;color:var(--text-muted)">Referencia / N° Operación
        <input id="pg-f-ref" type="text" placeholder="Opcional" style="${inp()}">
      </label>
      <label style="font-size:12px;color:var(--text-muted)">Fecha
        <input id="pg-f-fecha" type="date" style="${inp()}">
      </label>
      <div id="pg-f-err" style="color:var(--red);font-size:11px;display:none"></div>
      <div style="display:flex;gap:8px;margin-top:4px">
        <button id="pg-f-save" class="btn-primary" style="padding:7px 18px;font-size:12px">Registrar Pago</button>
      </div>
    </div>`;

  body.querySelector("#pg-f-fac").addEventListener("change", e => {
    const opt    = e.target.selectedOptions[0];
    const total  = parseFloat(opt?.dataset.total  || 0);
    const pagado = parseFloat(opt?.dataset.pagado || 0);
    const saldo  = total - pagado;
    body.querySelector("#pg-f-saldo").textContent = opt?.value ? `Saldo pendiente: ${fmtMoney(saldo)}` : "";
    if (saldo > 0) body.querySelector("#pg-f-monto").value = saldo.toFixed(2);
  });

  body.querySelector("#pg-f-save").addEventListener("click", async () => {
    const facId  = parseInt(body.querySelector("#pg-f-fac").value);
    const monto  = parseFloat(body.querySelector("#pg-f-monto").value);
    const errEl  = body.querySelector("#pg-f-err");
    if (!facId || !monto || monto <= 0) { errEl.textContent = "Selecciona factura e ingresa un monto válido."; errEl.style.display = "block"; return; }
    const payload = {
      factura_id: facId, monto,
      metodo:     body.querySelector("#pg-f-metodo").value,
      referencia: body.querySelector("#pg-f-ref").value.trim(),
      fecha:      body.querySelector("#pg-f-fecha").value || null,
    };
    try {
      const r   = await fetch("/api/finanzas/pagos", { method: "POST", headers: { ...getHeaders(), "Content-Type": "application/json" }, body: JSON.stringify(payload) });
      const res = await r.json();
      if (!r.ok) throw new Error(extractError(res));
      popSubPanel(area);
      refreshFn();
    } catch (err) { errEl.textContent = err.message; errEl.style.display = "block"; }
  });
}

export async function renderPaginaPagos(area) {
  const _render = async () => {
    showLoading(area, "Pagos");
    let pagos, facturas;
    try {
      [pagos, facturas] = await Promise.all([fetchPanelData("pagos"), fetchPanelData("facturas")]);
    } catch (e) { showError(area, e.message); return; }

    const mapped = pagos.map(r => ({
      factura_el:  `<span class="mono">${r.factura_numero || r.factura_id || "—"}</span>`,
      monto_el:    `<span class="mono">${fmtMoney(r.monto)}</span>`,
      metodo_el:   badge(r.metodo || "efectivo"),
      referencia:  r.referencia || "—",
      fecha_el:    fmtFecha(r.fecha),
    }));

    area.innerHTML = `
      ${pageHeader({ title: "Pagos Registrados", subtitle: "Cobros recibidos por factura", actions: `<button id="pg-btn-new" class="btn btn-primary">+ Registrar Pago</button>` })}
      <div style="padding:20px"><div id="pg-table-wrap"></div></div>`;

    area.querySelector("#pg-table-wrap").innerHTML = mapped.length
      ? table([
          { key: "factura_el", label: "Factura",    raw: true },
          { key: "monto_el",   label: "Monto",      raw: true, cls: "is-num" },
          { key: "metodo_el",  label: "Método",     raw: true },
          { key: "referencia", label: "Referencia" },
          { key: "fecha_el",   label: "Fecha" },
        ], mapped)
      : emptyState({ glyph: "⊟", title: "Sin pagos registrados", hint: "Registra un pago asociado a una factura pendiente." });

    area.querySelector("#pg-btn-new").addEventListener("click", () => {
      const facPend = facturas.filter(f => f.estado === "pendiente");
      pushSubPanel(area, "Registrar Pago", b => _renderFormPago(b, facPend, area, _render));
    });
  };

  _render();
}
