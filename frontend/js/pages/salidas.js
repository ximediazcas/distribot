/* ── Página Salidas de Inventario ────────────────────────────────────────── */
import { DATA }        from "../state.js";
import { formatFecha } from "../utils.js";
import { escHtml }     from "../utils.js";
import * as apiMov     from "../api/movimientos.js";
import { apiGet }      from "../api/client.js";

export function renderSalidasTable() {
  const tbody = document.getElementById("salidasBody");
  const items = DATA.salidas?.items ?? DATA.salidas ?? [];
  const total = DATA.salidas?.total;

  if (!items.length) {
    tbody.innerHTML = `<tr><td colspan="6" class="empty-row">Sin resultados</td></tr>`;
    return;
  }

  tbody.innerHTML = items.map(r => `
    <tr>
      <td>${formatFecha(r.fecha)}</td>
      <td>${escHtml(r.producto)}</td>
      <td>${escHtml(r.categoria)}</td>
      <td><span class="num" style="color:var(--red)">-${r.cantidad}</span></td>
      <td>${escHtml(r.cliente || "—")}</td>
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

export async function showModalSalida(onRefresh) {
  const sedesRes = await apiMov.fetchSedes();
  const sedes    = sedesRes?.data ?? sedesRes ?? [];
  const autoSede = sedes.length === 1 ? sedes[0] : null;

  const overlay = document.createElement("div");
  overlay.className = "modal-overlay";
  overlay.innerHTML = `
    <div class="modal" style="max-width:460px">
      <div class="modal-title">Nueva Salida de Inventario</div>
      <form id="formNuevaSalida">
        <div class="field">
          <label>Almacén de Origen *</label>
          <select id="nSalSede" required>
            <option value="">— Seleccionar —</option>
            ${sedes.map(s => `<option value="${s.id}">${escHtml(s.nombre)}</option>`).join("")}
          </select>
        </div>
        <div class="field">
          <label>Producto *</label>
          <select id="nSalProducto" required ${!autoSede ? "disabled" : ""}>
            <option value="">${autoSede ? "Cargando…" : "— Selecciona un almacén primero —"}</option>
          </select>
        </div>
        <div class="field">
          <label>Cantidad *</label>
          <input type="number" id="nSalCantidad" min="1" max="50000" required placeholder="Ej: 10">
        </div>
        <div class="field">
          <label>Precio Unitario (S/.)</label>
          <input type="number" id="nSalPrecio" min="0" step="0.01" placeholder="Ej: 25.00">
        </div>
        <div class="field">
          <label>Cliente</label>
          <input type="text" id="nSalCliente" placeholder="Ej: Distribuidora Norte SAC">
        </div>
        <div class="field">
          <label>Observación</label>
          <textarea id="nSalObs" rows="2" placeholder="Ej: Despacho urgente cliente X"></textarea>
        </div>
        <div id="nSalError" class="error-box"></div>
        <div class="modal-actions">
          <button type="button" class="btn btn-ghost" id="btnCancelSalida">Cancelar</button>
          <button type="submit" class="btn btn-primary" id="btnGuardarSalida">Crear Salida</button>
        </div>
      </form>
    </div>`;

  document.body.appendChild(overlay);

  const _loadProductosPorSede = async (sedeId) => {
    const prodSel = overlay.querySelector("#nSalProducto");
    prodSel.innerHTML = `<option value="">Cargando…</option>`;
    prodSel.disabled  = true;
    try {
      const r    = await apiGet(`/productos?sede_id=${sedeId}&solo_con_stock=true`);
      const list = r.ok ? (await r.json()) : [];
      if (!list.length) {
        prodSel.innerHTML = `<option value="">Sin stock en este almacén</option>`;
      } else {
        prodSel.innerHTML = `<option value="">— Seleccionar —</option>` +
          list.map(p => `<option value="${p.id}">${escHtml(p.nombre)} (stock: ${p.cantidad})</option>`).join("");
        prodSel.disabled = false;
      }
    } catch { prodSel.innerHTML = `<option value="">Error al cargar productos</option>`; }
  };

  if (autoSede) {
    overlay.querySelector("#nSalSede").value = autoSede.id;
    await _loadProductosPorSede(autoSede.id);
  }

  overlay.querySelector("#nSalSede").addEventListener("change", async e => {
    if (e.target.value) await _loadProductosPorSede(e.target.value);
    else {
      const prodSel = overlay.querySelector("#nSalProducto");
      prodSel.innerHTML = `<option value="">— Selecciona un almacén primero —</option>`;
      prodSel.disabled  = true;
    }
  });

  overlay.querySelector("#btnCancelSalida").addEventListener("click", () => overlay.remove());
  overlay.addEventListener("click", e => { if (e.target === overlay) overlay.remove(); });

  overlay.querySelector("#formNuevaSalida").addEventListener("submit", async e => {
    e.preventDefault();
    const errEl = overlay.querySelector("#nSalError");
    const btn   = overlay.querySelector("#btnGuardarSalida");
    errEl.classList.remove("show");
    btn.disabled = true;

    const body = {
      producto_id: parseInt(overlay.querySelector("#nSalProducto").value),
      cantidad:    parseInt(overlay.querySelector("#nSalCantidad").value),
      precio_unit: parseFloat(overlay.querySelector("#nSalPrecio").value || "0"),
      cliente:     overlay.querySelector("#nSalCliente").value || null,
      sede_id:     parseInt(overlay.querySelector("#nSalSede").value) || null,
      observacion: overlay.querySelector("#nSalObs").value || null,
    };

    try {
      const res = await apiMov.crearSalida(body);
      if (res?.success === false) throw new Error(res.message || "Error al crear salida");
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
