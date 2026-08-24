import { DATA }       from "../state.js";
import { formatFecha, escHtml } from "../utils.js";
import * as apiLotes   from "../api/lotes.js";
import { getSedeId }   from "../state.js";

function _diasParaVencer(fechaVenc) {
  if (!fechaVenc) return null;
  const diff = Math.ceil((new Date(fechaVenc) - new Date()) / (1000 * 60 * 60 * 24));
  return diff;
}

export function renderLotesTable() {
  const tbody = document.getElementById("lotesBody");
  if (!tbody) return;
  const items = DATA.lotes ?? [];
  if (!items.length) {
    tbody.innerHTML = `<tr><td colspan="7" class="empty-row">Sin lotes registrados</td></tr>`;
    return;
  }
  tbody.innerHTML = items.map(r => {
    const dias = _diasParaVencer(r.fecha_venc);
    let estadoCls = "ok", estadoTxt = "Vigente";
    if (dias === null) { estadoCls = ""; estadoTxt = "Sin venc."; }
    else if (dias < 0) { estadoCls = "danger"; estadoTxt = "Vencido"; }
    else if (dias <= 7) { estadoCls = "danger"; estadoTxt = `${dias}d`; }
    else if (dias <= 30) { estadoCls = "warn";   estadoTxt = `${dias}d`; }

    const toggleLabel = r.activo ? "Desactivar" : "Activar";
    const toggleCls   = r.activo ? "btn-ghost" : "btn-primary";
    return `<tr>
      <td>${escHtml(r.lote_codigo || "—")}</td>
      <td>${escHtml(r.producto)}</td>
      <td>${escHtml(r.categoria ?? "")}</td>
      <td>${r.cantidad} ${escHtml(r.unidad ?? "")}</td>
      <td>${r.fecha_venc ? formatFecha(r.fecha_venc) : "—"}</td>
      <td><span class="tag ${estadoCls}">${escHtml(estadoTxt)}</span></td>
      <td><span class="tag ${r.activo ? "ok" : ""}">${r.activo ? "Activo" : "Inactivo"}</span></td>
      <td>
        <button class="btn ${toggleCls} btn-sm" data-lote-toggle="${r.id}" data-lote-activo="${r.activo}">${toggleLabel}</button>
      </td>
    </tr>`;
  }).join("");
}

export function renderVencimientosAlert() {
  const container = document.getElementById("lotesVencAlert");
  if (!container) return;
  const prox = (DATA.lotes ?? []).filter(l => {
    const d = _diasParaVencer(l.fecha_venc);
    return d !== null && d >= 0 && d <= 30;
  });
  if (!prox.length) { container.style.display = "none"; return; }
  container.style.display = "";
  container.innerHTML = `<span class="tag warn">⚠ ${prox.length} lote${prox.length > 1 ? "s" : ""} vencen en ≤30 días</span>`;
}

export function initLotesPage(onFetch) {
  const soloActivos = document.getElementById("lotesSoloActivos");
  soloActivos?.addEventListener("change", () => onFetch({ solo_activos: soloActivos.checked }));

  // Toggle activo/inactivo por delegación de eventos
  document.getElementById("lotesBody")?.addEventListener("click", async e => {
    const btn = e.target.closest("[data-lote-toggle]");
    if (!btn) return;
    const loteId = parseInt(btn.dataset.loteToggle);
    const nuevoActivo = btn.dataset.loteActivo === "true" ? false : true;
    btn.disabled = true;
    try {
      await apiLotes.actualizarLote(loteId, { activo: nuevoActivo });
      onFetch({ solo_activos: soloActivos?.checked ?? true });
    } catch (err) {
      alert(err.message || "Error al actualizar lote");
    } finally {
      btn.disabled = false;
    }
  });

  // Modal para registrar lote manualmente
  document.getElementById("btnNuevoLote")?.addEventListener("click", () => {
    document.getElementById("loteModalOverlay").style.display = "flex";
  });
  document.getElementById("btnCancelarLote")?.addEventListener("click", _cerrarModal);
  document.getElementById("loteModalOverlay")?.addEventListener("click", e => {
    if (e.target === document.getElementById("loteModalOverlay")) _cerrarModal();
  });
  document.getElementById("formNuevoLote")?.addEventListener("submit", async e => {
    e.preventDefault();
    const btn = document.getElementById("btnGuardarLote");
    btn.disabled = true;
    try {
      const body = {
        producto_id: parseInt(document.getElementById("loteProductoId").value),
        cantidad:    parseInt(document.getElementById("loteCantidad").value),
        lote_codigo: document.getElementById("loteCodigo").value.trim(),
        fecha_venc:  document.getElementById("loteFechaVenc").value || null,
        sede_id:     getSedeId() ?? undefined,
      };
      await apiLotes.crearLote(body);
      _cerrarModal();
      onFetch({ solo_activos: soloActivos?.checked ?? true });
    } catch (err) {
      document.getElementById("loteFormError").textContent = err.message || "Error al guardar";
    } finally {
      btn.disabled = false;
    }
  });
}

function _cerrarModal() {
  document.getElementById("loteModalOverlay").style.display = "none";
  document.getElementById("formNuevoLote")?.reset();
  if (document.getElementById("loteFormError"))
    document.getElementById("loteFormError").textContent = "";
}
