import { DATA }             from "../state.js";
import { formatFecha, escHtml }      from "../utils.js";
import * as apiTransf       from "../api/transferencias.js";

const ESTADOS = { completada: "ok", pendiente: "warn", cancelada: "danger" };

export function renderTransferenciasTable() {
  const tbody = document.getElementById("transferenciasBody");
  if (!tbody) return;
  const items = DATA.transferencias?.items ?? [];
  if (!items.length) {
    tbody.innerHTML = `<tr><td colspan="7" class="empty-row">Sin transferencias registradas</td></tr>`;
    return;
  }
  tbody.innerHTML = items.map(r => {
    const cls = ESTADOS[r.estado] ?? "";
    return `<tr>
      <td>${formatFecha(r.fecha)}</td>
      <td>${escHtml(r.producto)}</td>
      <td>${escHtml(r.categoria ?? "")}</td>
      <td>${escHtml(r.sede_origen)}</td>
      <td>${escHtml(r.sede_destino)}</td>
      <td>${r.cantidad} ${escHtml(r.unidad ?? "")}</td>
      <td><span class="tag ${cls}">${escHtml(r.estado)}</span></td>
      <td style="color:var(--text-2);font-size:0.82rem">${escHtml(r.observacion || "—")}</td>
    </tr>`;
  }).join("");

  const total = DATA.transferencias?.total ?? items.length;
  const shown = items.length;
  const info  = document.getElementById("transferenciasInfo");
  if (info) info.textContent = shown < total ? `Mostrando ${shown} de ${total}` : `${total} transferencia${total !== 1 ? "s" : ""}`;
}

export function initTransferenciasFilters(onFetch) {
  const btnFetch = document.getElementById("btnFetchTransferencias");
  const sedeEl   = document.getElementById("transferenciasSede");

  function _load() {
    const params = {};
    if (sedeEl?.value) params.sede_id = sedeEl.value;
    onFetch(params);
  }

  btnFetch?.addEventListener("click", _load);

  // Modal nueva transferencia
  document.getElementById("btnNuevaTransferencia")?.addEventListener("click", () => {
    _poblarSedesModal();
    document.getElementById("transfModalOverlay").style.display = "flex";
  });
  document.getElementById("btnCancelarTransf")?.addEventListener("click", _cerrarModal);
  document.getElementById("transfModalOverlay")?.addEventListener("click", e => {
    if (e.target === document.getElementById("transfModalOverlay")) _cerrarModal();
  });
  document.getElementById("formNuevaTransferencia")?.addEventListener("submit", async e => {
    e.preventDefault();
    const btn = document.getElementById("btnGuardarTransf");
    btn.disabled = true;
    try {
      const body = {
        producto_id:     parseInt(document.getElementById("transfProductoId").value),
        sede_origen_id:  parseInt(document.getElementById("transfOrigen").value),
        sede_destino_id: parseInt(document.getElementById("transfDestino").value),
        cantidad:        parseInt(document.getElementById("transfCantidad").value),
        observacion:     document.getElementById("transfObs").value.trim(),
      };
      await apiTransf.crearTransferencia(body);
      _cerrarModal();
      _load();
    } catch (err) {
      document.getElementById("transfFormError").textContent = err.message || "Error al guardar";
    } finally {
      btn.disabled = false;
    }
  });
}

function _poblarSedesModal() {
  const sedes = DATA.sedes ?? [];
  ["transfOrigen", "transfDestino"].forEach(id => {
    const sel = document.getElementById(id);
    if (!sel) return;
    sel.innerHTML = `<option value="">— Seleccionar —</option>` +
      sedes.map(s => `<option value="${s.id}">${s.nombre}</option>`).join("");
  });
}

function _cerrarModal() {
  document.getElementById("transfModalOverlay").style.display = "none";
  document.getElementById("formNuevaTransferencia")?.reset();
  if (document.getElementById("transfFormError"))
    document.getElementById("transfFormError").textContent = "";
}
