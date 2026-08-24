/* ── Página Entradas de Inventario ───────────────────────────────────────── */
import { DATA }        from "../state.js";
import { formatFecha, escHtml } from "../utils.js";
import * as apiMov     from "../api/movimientos.js";

export function renderEntradasTable() {
  const tbody = document.getElementById("entradasBody");
  const items = DATA.entradas?.items ?? DATA.entradas ?? [];
  const total = DATA.entradas?.total;

  if (!items.length) {
    tbody.innerHTML = `<tr><td colspan="6" class="empty-row">Sin resultados</td></tr>`;
    return;
  }

  tbody.innerHTML = items.map(r => `
    <tr>
      <td>${formatFecha(r.fecha)}</td>
      <td>${escHtml(r.producto)}</td>
      <td>${escHtml(r.categoria)}</td>
      <td><span class="num" style="color:var(--green)">+${r.cantidad}</span></td>
      <td>${escHtml(r.proveedor || "—")}</td>
      <td>${r.precio_unit ? `S/. ${Number(r.precio_unit).toFixed(2)}` : "—"}</td>
    </tr>`).join("");

  if (total != null && total > items.length) {
    tbody.insertAdjacentHTML(
      "beforeend",
      `<tr><td colspan="6" class="empty-row" style="color:var(--text-muted)">` +
      `Mostrando ${items.length} de ${total} registros</td></tr>`
    );
  }
}

export async function showModalEntrada(onRefresh) {
  const [proveedoresRes, sedesRes] = await Promise.all([
    apiMov.fetchProveedores(),
    apiMov.fetchSedes(),
  ]);
  const proveedores = proveedoresRes?.data  ?? proveedoresRes  ?? [];
  const sedes       = sedesRes?.data        ?? sedesRes        ?? [];
  const autoSede    = sedes.length === 1 ? sedes[0] : null;

  const overlay = document.createElement("div");
  overlay.className = "modal-overlay";
  overlay.innerHTML = `
    <div class="modal" style="max-width:460px">
      <div class="modal-title">Nueva Entrada de Inventario</div>
      <form id="formNuevaEntrada">
        <div class="field">
          <label>Almacén *</label>
          <select id="nEntSede" required>
            <option value="">— Seleccionar —</option>
            ${sedes.map(s => `<option value="${s.id}">${escHtml(s.nombre)}</option>`).join("")}
          </select>
        </div>
        <div class="field">
          <label>Producto *</label>
          <select id="nEntProducto" required ${!autoSede ? "disabled" : ""}>
            <option value="">${autoSede ? "— Seleccionar —" : "— Selecciona un almacén primero —"}</option>
          </select>
        </div>
        <div class="field">
          <label>Cantidad *</label>
          <input type="number" id="nEntCantidad" min="1" max="50000" required placeholder="Ej: 100">
        </div>
        <div class="field">
          <label>Proveedor *</label>
          <select id="nEntProveedor" required>
            <option value="">— Seleccionar —</option>
            ${proveedores.map(p => `<option value="${p.id}">${escHtml(p.nombre)}</option>`).join("")}
          </select>
        </div>
        <div class="field">
          <label>Precio Unitario (S/.)</label>
          <input type="number" id="nEntPrecio" min="0" step="0.01" placeholder="Ej: 12.50">
        </div>
        <div class="field">
          <label>Código de Lote</label>
          <input type="text" id="nEntLote" placeholder="Ej: LOT-2026-001">
        </div>
        <div class="field">
          <label>Fecha de Vencimiento</label>
          <input type="date" id="nEntFechaVenc">
        </div>
        <div class="field">
          <label>Referencia</label>
          <input type="text" id="nEntReferencia" placeholder="Ej: OC-001, Factura #123">
        </div>
        <div class="field">
          <label>Observación</label>
          <textarea id="nEntObs" rows="2" placeholder="Ej: Recibido del proveedor XYZ"></textarea>
        </div>
        <div id="nEntError" class="error-box"></div>
        <div class="modal-actions">
          <button type="button" class="btn btn-ghost" id="btnCancelEntrada">Cancelar</button>
          <button type="submit" class="btn btn-primary" id="btnGuardarEntrada">Crear Entrada</button>
        </div>
      </form>
    </div>`;

  document.body.appendChild(overlay);

  const _loadProductos = async () => {
    const prodSel = overlay.querySelector("#nEntProducto");
    prodSel.innerHTML = `<option value="">Cargando…</option>`;
    prodSel.disabled  = true;
    const res  = await apiMov.fetchProductos();
    const list = res?.data ?? res ?? [];
    prodSel.innerHTML = `<option value="">— Seleccionar —</option>` +
      list.map(p => `<option value="${p.id}">${escHtml(p.nombre)} (${escHtml(p.codigo)})</option>`).join("");
    prodSel.disabled = false;
  };

  if (autoSede) {
    overlay.querySelector("#nEntSede").value = autoSede.id;
    await _loadProductos();
  }

  overlay.querySelector("#nEntSede").addEventListener("change", async e => {
    if (e.target.value) await _loadProductos();
    else {
      const prodSel = overlay.querySelector("#nEntProducto");
      prodSel.innerHTML = `<option value="">— Selecciona un almacén primero —</option>`;
      prodSel.disabled  = true;
    }
  });

  overlay.querySelector("#btnCancelEntrada").addEventListener("click", () => overlay.remove());
  overlay.addEventListener("click", e => { if (e.target === overlay) overlay.remove(); });

  overlay.querySelector("#formNuevaEntrada").addEventListener("submit", async e => {
    e.preventDefault();
    const errEl = overlay.querySelector("#nEntError");
    const btn   = overlay.querySelector("#btnGuardarEntrada");
    errEl.classList.remove("show");
    btn.disabled = true;

    const provId = overlay.querySelector("#nEntProveedor")?.value;
    const body = {
      producto_id:  parseInt(overlay.querySelector("#nEntProducto").value),
      cantidad:     parseInt(overlay.querySelector("#nEntCantidad").value),
      proveedor_id: provId ? parseInt(provId) : null,
      precio_unit:  parseFloat(overlay.querySelector("#nEntPrecio").value || "0"),
      lote_codigo:  overlay.querySelector("#nEntLote").value || null,
      fecha_venc:   overlay.querySelector("#nEntFechaVenc").value || null,
      sede_id:      parseInt(overlay.querySelector("#nEntSede").value) || null,
      observacion:  overlay.querySelector("#nEntObs").value || null,
      referencia:   overlay.querySelector("#nEntReferencia").value || null,
    };

    try {
      const res = await apiMov.crearEntrada(body);
      if (res?.success === false) throw new Error(res.message || "Error al crear entrada");
      overlay.remove();
      onRefresh();
    } catch (err) {
      errEl.textContent = err.message || "Error desconocido";
      errEl.classList.add("show");
    } finally {
      btn.disabled = false;
    }
  });
}
