/* ── Pedidos de Venta ──────────────────────────────────────────────────────── */

import { getHeaders } from "../../auth.js";
import { escHtml } from "../../utils.js";
import {
  showLoading, showError, showToast, pageHeader, emptyState,
  table, badge, fmtFecha, fmtMoney,
  fetchPanelData, summaryCard, jsonOrThrow,
} from "../shared.js";
import { fetchKpisData, drawerPedidosHoy, drawerVentasMes, drawerClientesMes } from "../kpis.js";
import { openDrawer } from "../drawer.js";
import { pushSubPanel, popSubPanel } from "./_subpanel.js";

const _PED_DRAWERS = {
  ventas_mes:      { title: "Ventas del Mes",   subtitle: "Resumen de ventas y tendencia",       icon: "📈", accentColor: "var(--green)",  loadFn: drawerVentasMes },
  pedidos_hoy:     { title: "Pedidos de Hoy",   subtitle: "Detalle de pedidos registrados hoy",  icon: "🛒", accentColor: "var(--blue)",   loadFn: drawerPedidosHoy },
  ticket_promedio: { title: "Ventas del Mes",   subtitle: "Resumen de ventas y tendencia",       icon: "📈", accentColor: "var(--yellow)", loadFn: drawerVentasMes },
  clientes_unicos: { title: "Top Clientes",     subtitle: "Clientes activos este mes",           icon: "👥", accentColor: "var(--green)",  loadFn: drawerClientesMes },
};

// Espejo de _TRANSICIONES_PEDIDO del backend, que es quien valida de verdad.
const _TRANS_PED = {
  pendiente:  ["confirmado", "cancelado"],
  confirmado: ["entregado",  "cancelado", "pendiente"],
  cancelado:  ["pendiente"],
  entregado:  [],
};
// Espejo de _ESTADOS_PEDIDO_EDITABLE
const _EDITABLE_PED = new Set(["pendiente", "confirmado", "cancelado"]);

const _BTN_STYLE_PED = {
  confirmado: "background:var(--blue);color:#fff;border-color:var(--blue)",
  entregado:  "background:var(--green);color:#fff;border-color:var(--green)",
  cancelado:  "background:var(--red);color:#fff;border-color:var(--red)",
  pendiente:  "background:var(--yellow);color:#000;border-color:var(--yellow)",
};
const _BTN_LABEL_PED = {
  confirmado: "Confirmar",
  entregado:  "Entregar",
  cancelado:  "Cancelar",
  pendiente:  "Reabrir",
};

function _renderFormPedido(body, clientes, productos, area, pedido = null) {
  const esEdicion = !!pedido;
  body.innerHTML = `
    <div style="max-width:600px;display:flex;flex-direction:column;gap:12px;padding:20px">
      <label style="font-size:12px;color:var(--text-muted)">Cliente *
        <select id="pedido-cliente" style="width:100%;padding:8px;margin-top:4px;border:1px solid var(--border);border-radius:6px;background:var(--surface2);color:var(--text);font-size:12px;box-sizing:border-box">
          <option value="">Seleccionar cliente...</option>
          ${clientes.map(c => `<option value="${c.id}" ${pedido?.cliente_id === c.id ? "selected" : ""}>${escHtml(c.nombre)}</option>`).join("")}
        </select>
      </label>

      <div style="font-size:12px;color:var(--text-muted);font-weight:600;margin-top:4px">Ítems *</div>
      <div id="pedido-items-container"></div>
      <button id="btn-agregar-item" class="btn-secondary" style="padding:5px 12px;font-size:11px;align-self:flex-start">+ Agregar Ítem</button>

      <div class="mono" style="text-align:right;font-size:13px;color:var(--green);font-weight:600" id="pedido-total-wrap">
        Total: <span id="pedido-total">S/. 0.00</span>
      </div>
      <div id="pedido-err" style="color:var(--red);font-size:11px;display:none"></div>
      <div style="display:flex;gap:8px;margin-top:4px">
        <button id="btn-guardar-pedido" class="btn-primary" style="padding:7px 20px;font-size:12px">${esEdicion ? "Guardar Cambios" : "Guardar Pedido"}</button>
      </div>
    </div>`;

  let items = esEdicion
    ? (pedido.items || []).map(it => ({
        producto_id: it.producto_id,
        cantidad:    it.cantidad,
        precio_unit: it.precio_unit,
      }))
    : [];

  function actualizarTotal() {
    const total = items.reduce((sum, it) => sum + it.precio_unit * it.cantidad, 0);
    body.querySelector("#pedido-total").textContent = fmtMoney(total);
  }

  function renderItems() {
    const container = body.querySelector("#pedido-items-container");
    container.innerHTML = items.map((item, idx) => `
      <div style="border:1px solid var(--border);padding:12px;margin-bottom:8px;border-radius:6px;background:var(--surface2)">
        <label style="display:block;margin-bottom:8px;font-size:12px;color:var(--text-muted)">Producto
          <select data-item-producto="${idx}" style="width:100%;padding:6px;margin-top:4px;border:1px solid var(--border);border-radius:4px;background:var(--bg);color:var(--text);font-size:12px">
            <option value="">Seleccionar...</option>
            ${productos.map(p => `<option value="${p.id}" ${item.producto_id === p.id ? "selected" : ""}>${escHtml(p.nombre)}</option>`).join("")}
          </select>
        </label>
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-bottom:8px">
          <label style="font-size:12px;color:var(--text-muted)">Cantidad
            <input type="number" data-item-cantidad="${idx}" value="${item.cantidad}" min="1"
              style="width:100%;padding:6px;margin-top:4px;border:1px solid var(--border);border-radius:4px;background:var(--bg);color:var(--text);box-sizing:border-box">
          </label>
          <label style="font-size:12px;color:var(--text-muted)">Precio Unitario (S/.)
            <input type="number" data-item-precio="${idx}" value="${item.precio_unit}" step="0.01"
              style="width:100%;padding:6px;margin-top:4px;border:1px solid var(--border);border-radius:4px;background:var(--bg);color:var(--text);box-sizing:border-box">
          </label>
        </div>
        <div style="display:flex;justify-content:space-between;align-items:center">
          <span style="font-size:11px;color:var(--text-muted)">Subtotal: <span class="mono">${fmtMoney(item.cantidad * item.precio_unit)}</span></span>
          <button data-remove-item="${idx}" style="padding:3px 8px;background:none;border:1px solid var(--red);color:var(--red);border-radius:4px;cursor:pointer;font-size:11px">✕ Eliminar</button>
        </div>
      </div>
    `).join("");

    items.forEach((_, idx) => {
      body.querySelector(`[data-item-producto="${idx}"]`).addEventListener("change", e => {
        items[idx].producto_id = parseInt(e.target.value);
        const prod = productos.find(p => p.id === items[idx].producto_id);
        if (prod) items[idx].precio_unit = prod.precio_venta || 0;
        renderItems();
        actualizarTotal();
      });
      body.querySelector(`[data-item-cantidad="${idx}"]`).addEventListener("change", e => {
        items[idx].cantidad = parseInt(e.target.value) || 0;
        actualizarTotal();
      });
      body.querySelector(`[data-item-precio="${idx}"]`).addEventListener("change", e => {
        items[idx].precio_unit = parseFloat(e.target.value) || 0;
        actualizarTotal();
      });
      body.querySelector(`[data-remove-item="${idx}"]`).addEventListener("click", () => {
        items.splice(idx, 1);
        renderItems();
        actualizarTotal();
      });
    });
  }

  if (esEdicion) { renderItems(); actualizarTotal(); }

  body.querySelector("#btn-agregar-item").addEventListener("click", () => {
    items.push({ producto_id: 0, cantidad: 1, precio_unit: 0 });
    renderItems();
    actualizarTotal();
  });

  body.querySelector("#btn-guardar-pedido").addEventListener("click", async () => {
    const cliente_id = parseInt(body.querySelector("#pedido-cliente").value);
    const errEl = body.querySelector("#pedido-err");
    errEl.style.display = "none";
    if (!cliente_id) { errEl.textContent = "Selecciona un cliente."; errEl.style.display = "block"; return; }
    if (!items.length) { errEl.textContent = "Agrega al menos un ítem."; errEl.style.display = "block"; return; }

    const payload = {
      cliente_id,
      items: items.map(it => ({ producto_id: it.producto_id, cantidad: it.cantidad, precio_unit: it.precio_unit })),
    };

    try {
      const resp = await fetch(esEdicion ? `/api/pedidos/${pedido.id}` : "/api/pedidos", {
        method: esEdicion ? "PUT" : "POST",
        headers: { ...getHeaders(), "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      await jsonOrThrow(resp);
      showToast(esEdicion ? "Pedido actualizado" : "Pedido creado correctamente", "success");
      popSubPanel(area);
      renderPaginaPedidos(area);
    } catch (e) {
      errEl.textContent = e.message;
      errEl.style.display = "block";
    }
  });
}

async function abrirFormPedido(area, pedido = null) {
  try {
    const headers = getHeaders();
    const [clientesResp, productosResp] = await Promise.all([
      fetch("/api/clientes?page=1", { headers }),
      fetch("/api/productos?page=1", { headers }),
    ]);
    if (!clientesResp.ok || !productosResp.ok) throw new Error("Error al cargar datos");
    const clientes  = (await clientesResp.json()).data?.items  || [];
    const productos = (await productosResp.json()).data?.items || [];
    pushSubPanel(area, pedido ? `Editar Pedido #${pedido.id}` : "Nuevo Pedido",
      body => _renderFormPedido(body, clientes, productos, area, pedido));
  } catch (e) { showError(area, e.message); }
}

async function cambiarEstadoPedido(pedidoId, nuevoEstado, area) {
  try {
    const resp = await fetch(`/api/pedidos/${pedidoId}/estado`, {
      method: "PATCH",
      headers: { ...getHeaders(), "Content-Type": "application/json" },
      body: JSON.stringify({ estado: nuevoEstado }),
    });
    await jsonOrThrow(resp);
    showToast("Estado actualizado", "success");
    renderPaginaPedidos(area);
  } catch (e) {
    showToast(e.message, "error");
  }
}

export async function renderPaginaPedidos(area) {
  showLoading(area, "Pedidos de Venta");
  try {
    const [rows, kpis] = await Promise.all([fetchPanelData("pedidos"), fetchKpisData()]);
    const mapped = rows.map(r => {
      const btns    = _TRANS_PED[r.estado] || [];
      const editBtn = _EDITABLE_PED.has(r.estado)
        ? `<button data-id="${r.id}" data-action="editar"
             style="padding:3px 10px;font-size:11px;font-weight:600;border:1px solid var(--border);border-radius:4px;cursor:pointer;background:none;color:var(--text)"
           >Editar</button>`
        : "";
      return {
        ...r,
        total:    fmtMoney(r.total),
        fecha:    fmtFecha(r.fecha),
        estado:   badge(r.estado),
        // /api/panels/data/pedidos devuelve cliente como string; /api/pedidos lo anida
        cliente:  typeof r.cliente === "string" ? r.cliente : (r.cliente?.nombre || "—"),
        acciones: (btns.length || editBtn)
          ? `<div style="display:flex;gap:4px;flex-wrap:wrap">${btns.map(s =>
              `<button data-id="${r.id}" data-estado="${s}" data-action="estado"
                style="padding:3px 10px;font-size:11px;font-weight:600;border:1px solid;border-radius:4px;cursor:pointer;${_BTN_STYLE_PED[s] || ''}"
              >${_BTN_LABEL_PED[s] ?? s}</button>`
            ).join("")}${editBtn}</div>`
          : `<span style="font-size:11px;color:var(--text-muted)">—</span>`,
      };
    });

    const kpiHtml = kpis ? `
      <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:12px;margin-bottom:20px">
        ${summaryCard("Ventas del Mes",   fmtMoney(kpis.ventas_total),                `${kpis.n_pedidos} pedidos`,  "var(--green)",  null, "ventas_mes")}
        ${summaryCard("Pedidos Hoy",      (kpis.pedidos_hoy ?? 0).toString(),          "del día",                    "var(--blue)",   null, "pedidos_hoy")}
        ${summaryCard("Ticket Promedio",  fmtMoney(kpis.ticket_promedio ?? 0),         "por pedido",                 "var(--yellow)", null, "ticket_promedio")}
        ${summaryCard("Clientes Únicos",  (kpis.clientes_unicos_mes ?? 0).toString(),  "este mes",                   "var(--green)",  null, "clientes_unicos")}
      </div>` : "";

    area.innerHTML = `
      ${pageHeader({ title: "Pedidos de Venta", subtitle: "Gestión de órdenes de clientes", actions: `<button id="btn-nuevo-pedido" class="btn btn-primary">+ Nuevo Pedido</button>` })}
      <div style="padding:20px">
        ${kpiHtml}
        ${mapped.length
          ? table([
              { key: "id",       label: "ID",      cls: "is-num" },
              { key: "cliente",  label: "Cliente" },
              { key: "total",    label: "Total",   cls: "is-num" },
              { key: "estado",   label: "Estado",  raw: true },
              { key: "fecha",    label: "Fecha" },
              { key: "acciones", label: "",        raw: true },
            ], mapped)
          : emptyState({ glyph: "⊟", title: "Sin pedidos registrados", action: `<button id="btn-nuevo-pedido-empty" class="btn btn-primary">+ Nuevo Pedido</button>` })}
      </div>`;

    area.querySelector("#btn-nuevo-pedido").addEventListener("click", () => abrirFormPedido(area));

    area.querySelectorAll("[data-drawer]").forEach(card => {
      const cfg = _PED_DRAWERS[card.dataset.drawer];
      if (cfg) card.addEventListener("click", () => openDrawer(cfg));
    });

    area.addEventListener("click", e => {
      const btn = e.target.closest("[data-action]");
      if (!btn) return;
      const id = parseInt(btn.dataset.id);
      if (btn.dataset.action === "editar") {
        const pedido = rows.find(p => p.id === id);
        if (pedido) abrirFormPedido(area, pedido);
      } else if (btn.dataset.action === "estado") {
        cambiarEstadoPedido(id, btn.dataset.estado, area);
      }
    });
  } catch (e) { showError(area, e.message); }
}
