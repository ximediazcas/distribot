/* ── Movimientos: Tabs Entradas | Salidas | Transferencias | Productos | Cat. ───────────
   Este módulo contiene el orquestador de tabs con CRUD inline de entradas,
   salidas, transferencias, productos y categorías para el rol logística.
──────────────────────────────────────────────────────────────────────────── */

import { getHeaders } from '../../auth.js';
import {
  showLoading, showError,
  pageHeader, table, badge, fmtFecha, fmtMoney,
  extractError, summaryCard, newDashChart,
  escHtml,
  C,
} from '../shared.js';
import { fetchKpisData, refreshKpisRow } from '../kpis.js';
import { invFilterBar } from './_shared.js';
import { inputStyle } from '../shared/form-helpers.js';
import { renderTabProductos, renderFormProducto } from './productos-tab.js';
import { renderTabCategorias, renderFormCat } from './categorias-tab.js';

export async function renderMovimientos(area) {
  showLoading(area, "Movimientos");
  try {
    const [sedesRes, provRes] = await Promise.all([
      fetch("/api/sedes",       { headers: getHeaders() }),
      fetch("/api/proveedores", { headers: getHeaders() }),
    ]);
    const sedesBody = sedesRes.ok ? await sedesRes.json() : {};
    const provBody  = provRes.ok  ? await provRes.json()  : [];
    const sedes      = (sedesBody.data || sedesBody.items || sedesBody || []).filter(s => s.activo !== false);
    const proveedores = (Array.isArray(provBody) ? provBody : (provBody?.data || provBody?.items || [])).filter(p => p.activo !== false);

    const _sedeOpts = (excludeId = null) => sedes
      .filter(s => s.id !== excludeId)
      .map(s => `<option value="${s.id}">${escHtml(s.nombre)}</option>`).join("");


    let activeTab = "entradas";
    let movData   = { entradas: [], salidas: [], transferencias: [], productos: [], categorias: [] };
    let _pages    = { entradas: 1, salidas: 1, transferencias: 1 };
    let _totals   = { entradas: 0, salidas: 0, transferencias: 0 };

    const _tabStyle = (tab) =>
      `padding:8px 18px;font-size:12px;font-weight:600;border:none;border-radius:6px;cursor:pointer;transition:all .15s;` +
      (activeTab === tab
        ? tab === "productos"
          ? `background:var(--blue,#7ab3e8);color:#000`
          : `background:var(--accent,#00D084);color:#000`
        : `background:var(--surface2);color:var(--text-muted);`);

    const _btnAcc = (id, tipo) =>
      `<span style="display:inline-flex;gap:4px">
        <button class="mv-edit-btn" data-id="${id}" data-tipo="${tipo}" title="Editar"
          style="padding:2px 7px;font-size:10px;background:var(--surface2);border:1px solid var(--border);border-radius:4px;color:var(--text);cursor:pointer">✏</button>
        <button class="mv-del-btn" data-id="${id}" data-tipo="${tipo}" title="Eliminar"
          style="padding:2px 7px;font-size:10px;background:transparent;border:1px solid var(--red);border-radius:4px;color:var(--red);cursor:pointer">✕</button>
      </span>`;

    const _tableWithActions = (cols, rows, emptyMsg) => {
      if (!rows.length) return `<p style="color:var(--text-muted);padding:24px;text-align:center;">${escHtml(emptyMsg)}</p>`;
      const ths = [...cols.map(c => `<th>${escHtml(c.label)}</th>`), "<th></th>"].join("");
      const trs = rows.map(r =>
        `<tr>${cols.map(c => `<td>${escHtml(r[c.key] ?? "—")}</td>`).join("")}<td>${r._actions}</td></tr>`
      ).join("");
      return `<div class="data-table-wrap"><table class="data-table"><thead><tr>${ths}</tr></thead><tbody>${trs}</tbody></table></div>`;
    };

    const _renderTabContent = (tab, data, tableWrapId) => {
      const wrap = area.querySelector("#" + tableWrapId);
      if (tab === "entradas") {
        const rows = data.map(r => ({
          _raw:      r,
          fecha:     fmtFecha(r.fecha || r.created_at),
          producto:  r.producto || "—",
          cantidad:  r.cantidad,
          proveedor: r.proveedor || "—",
          lote:      r.lote_codigo || r.lote || "—",
          sede:      r.sede || "—",
          obs:       r.observacion || "—",
          _actions:  _btnAcc(r.id, "entrada"),
        }));
        wrap.innerHTML = _tableWithActions([
          { key: "fecha", label: "Fecha" }, { key: "producto", label: "Producto" },
          { key: "cantidad", label: "Cant." }, { key: "proveedor", label: "Proveedor" },
          { key: "lote", label: "Lote" }, { key: "sede", label: "Sede" }, { key: "obs", label: "Obs." },
        ], rows, "Sin entradas registradas");
      } else if (tab === "salidas") {
        const rows = data.map(r => ({
          _raw:     r,
          fecha:    fmtFecha(r.fecha || r.created_at),
          producto: r.producto || "—",
          cantidad: r.cantidad,
          cliente:  r.cliente || "—",
          sede:     r.sede || "—",
          obs:      r.observacion || "—",
          _actions: _btnAcc(r.id, "salida"),
        }));
        wrap.innerHTML = _tableWithActions([
          { key: "fecha", label: "Fecha" }, { key: "producto", label: "Producto" },
          { key: "cantidad", label: "Cant." }, { key: "cliente", label: "Cliente" },
          { key: "sede", label: "Sede" }, { key: "obs", label: "Obs." },
        ], rows, "Sin salidas registradas");
      } else {
        const rows = data.map(r => ({
          _raw:         r,
          fecha:        fmtFecha(r.fecha || r.created_at),
          producto:     r.producto || "—",
          cantidad:     r.cantidad,
          sede_origen:  r.sede_origen || "—",
          sede_destino: r.sede_destino || "—",
          estado:       badge(r.estado || ""),
          obs:          r.observacion || "—",
          _actions:     _btnAcc(r.id, "transferencia"),
        }));
        wrap.innerHTML = _tableWithActions([
          { key: "fecha", label: "Fecha" }, { key: "producto", label: "Producto" },
          { key: "cantidad", label: "Cant." }, { key: "sede_origen", label: "Origen" },
          { key: "sede_destino", label: "Destino" }, { key: "estado", label: "Estado" }, { key: "obs", label: "Obs." },
        ], rows, "Sin transferencias registradas");
      }

      // Delegación de eventos para editar / eliminar
      wrap.addEventListener("click", e => {
        const editBtn = e.target.closest(".mv-edit-btn");
        const delBtn  = e.target.closest(".mv-del-btn");
        if (editBtn) {
          const id   = parseInt(editBtn.dataset.id);
          const tipo = editBtn.dataset.tipo;
          const raw  = data.find(r => r.id === id);
          if (!raw) return;
          if (tipo === "entrada")
            _showForm(`Editar Entrada #${id}`, b => _renderFormEditEntrada(b, raw));
          else if (tipo === "salida")
            _showForm(`Editar Salida #${id}`, b => _renderFormEditSalida(b, raw));
          else
            _showForm(`Editar Transferencia #${id}`, b => _renderFormEditTransferencia(b, raw));
        }
        if (delBtn) {
          const id   = parseInt(delBtn.dataset.id);
          const tipo = delBtn.dataset.tipo;
          if (!confirm(`¿Eliminar este registro de ${tipo}? Esta acción revertirá el stock asociado.`)) return;
          fetch(`/api/movimientos/${tipo}/${id}`, { method: "DELETE", headers: getHeaders() })
            .then(r => r.json())
            .then(res => {
              if (!res.success) throw new Error(res.message || "Error al eliminar");
              _loadAndRender();
              refreshKpisRow();
            })
            .catch(err => alert("Error: " + err.message));
        }
      });
    };

    const _updateTabStyles = () => {
      ["entradas", "salidas", "transferencias", "productos", "categorias"].forEach(t => {
        const el = area.querySelector(`#mv-tab-${t}`);
        if (!el) return;
        if (t === activeTab) {
          el.style.background = (t === "productos" || t === "categorias") ? "var(--blue,#7ab3e8)" : "var(--accent,#00D084)";
          el.style.color = "#000";
        } else {
          el.style.background = "var(--surface2)";
          el.style.color = "var(--text-muted)";
        }
      });
    };



    const _loadAndRender = async () => {
      // Tab Categorías: rama independiente
      if (activeTab === "categorias") {
        _updateTabStyles();
        const wrap = area.querySelector("#mv-table-wrap");
        wrap.innerHTML = `<div style="display:flex;justify-content:flex-end;margin-bottom:10px">
          <button id="mv-btn-new-cat" class="btn-primary" style="padding:6px 14px;font-size:12px">+ Nueva Categoría</button>
        </div><div id="mv-cat-wrap"><p style="color:var(--text-muted);padding:24px;text-align:center">Cargando…</p></div>`;
        area.querySelector("#mv-btn-new-cat").addEventListener("click", () => {
          _showForm("Nueva Categoría", b => renderFormCat(b, null));
        });
        try {
          const r    = await fetch("/api/categorias", { headers: getHeaders() });
          const body = r.ok ? await r.json() : {};
          const cats = body.data || [];
          movData.categorias = cats;
          renderTabCategorias(cats, area.querySelector("#mv-cat-wrap"),
            (title, raw) => _showForm(title, b => renderFormCat(b, raw)),
            () => _loadAndRender()
          );
        } catch(e) {
          area.querySelector("#mv-cat-wrap").innerHTML = `<p style="color:var(--red);padding:24px">${escHtml(e.message)}</p>`;
        }
        return;
      }

      // Tab Productos: rama independiente
      if (activeTab === "productos") {
        _updateTabStyles();
        const wrap = area.querySelector("#mv-table-wrap");
        wrap.innerHTML = `<div style="display:flex;justify-content:flex-end;margin-bottom:10px">
          <button id="mv-btn-new-prod" class="btn-primary" style="padding:6px 14px;font-size:12px">+ Nuevo Producto</button>
        </div><div id="mv-prod-wrap"><p style="color:var(--text-muted);padding:24px;text-align:center">Cargando…</p></div>`;
        area.querySelector("#mv-btn-new-prod").addEventListener("click", () =>
          _showForm("Nuevo Producto", b => renderFormProducto(b, null))
        );
        try {
          const r = await fetch("/api/productos", { headers: getHeaders() });
          const body = r.ok ? await r.json() : {};
          const prods = body.data || body || [];
          movData.productos = Array.isArray(prods) ? prods : [];
          renderTabProductos(movData.productos, area.querySelector("#mv-prod-wrap"),
            (title, raw) => _showForm(title, b => renderFormProducto(b, raw)),
            () => _loadAndRender()
          );
        } catch(e) {
          area.querySelector("#mv-prod-wrap").innerHTML = `<p style="color:var(--red);padding:24px">${escHtml(e.message)}</p>`;
        }
        return;
      }

      const sedeFilter = area.querySelector("#mv-sede")?.value || "";
      const desde = area.querySelector("#mv-fecha-desde")?.value || "";
      const hasta  = area.querySelector("#mv-fecha-hasta")?.value || "";
      const tipo   = activeTab.replace("entradas","entrada").replace("salidas","salida").replace("transferencias","transferencia");
      let url = `/api/movimientos/lista?tipo=${tipo}&page=${_pages[activeTab]}`;
      if (sedeFilter) url += `&sede_id=${sedeFilter}`;
      if (desde) url += `&fecha_desde=${desde}`;
      if (hasta) url += `&fecha_hasta=${hasta}T23:59:59`;
      const res  = await fetch(url, { headers: getHeaders() });
      const body = res.ok ? await res.json() : {};
      const items = body.data?.items || body.items || [];
      _totals[activeTab] = body.data?.total || 0;
      movData[activeTab] = items;

      _updateTabStyles();
      const wrap = area.querySelector("#mv-table-wrap");
      const newBtnText = activeTab === "entradas" ? "+ Nueva Entrada" : activeTab === "salidas" ? "+ Nueva Salida" : "+ Nueva Transferencia";
      const totalPages = Math.ceil(_totals[activeTab] / 50);
      const paginationHtml = totalPages > 1 ? `
        <div style="margin-top:16px;display:flex;gap:8px;justify-content:center;align-items:center">
          <button id="mv-prev-btn" class="btn-secondary" style="padding:4px 12px;font-size:12px" ${_pages[activeTab] <= 1 ? "disabled" : ""}>← Anterior</button>
          <span style="font-size:12px;color:var(--text-muted)">Página <strong>${_pages[activeTab]}</strong> de <strong>${totalPages}</strong></span>
          <button id="mv-next-btn" class="btn-secondary" style="padding:4px 12px;font-size:12px" ${_pages[activeTab] >= totalPages ? "disabled" : ""}>Siguiente →</button>
        </div>
      ` : "";

      wrap.innerHTML = `
        <div style="display:flex;justify-content:flex-end;margin-bottom:10px">
          <button id="mv-btn-new" class="btn-primary" style="padding:6px 14px;font-size:12px">${newBtnText}</button>
        </div>
        <div id="mv-content-wrap"></div>
        ${paginationHtml}`;

      _renderTabContent(activeTab, items, "mv-content-wrap");

      area.querySelector("#mv-btn-new")?.addEventListener("click", () => {
        if (activeTab === "entradas")
          _showForm("Nueva Entrada de Inventario", b => _renderFormEntrada(b));
        else if (activeTab === "salidas")
          _showForm("Nueva Salida de Inventario", b => _renderFormSalida(b));
        else
          _showForm("Nueva Transferencia entre Sedes", b => _renderFormTransferencia(b));
      });

      area.querySelector("#mv-prev-btn")?.addEventListener("click", () => {
        if (_pages[activeTab] > 1) { _pages[activeTab]--; _loadAndRender(); }
      });
      area.querySelector("#mv-next-btn")?.addEventListener("click", () => {
        const totalPages = Math.ceil(_totals[activeTab] / 50);
        if (_pages[activeTab] < totalPages) { _pages[activeTab]++; _loadAndRender(); }
      });
    };

    const _showForm = (title, renderFn) => {
      const mainEl = area.querySelector("#mv-main");
      const formEl = area.querySelector("#mv-form-area");
      mainEl.style.display = "none";
      formEl.style.display = "block";
      formEl.innerHTML = `
        <div style="display:flex;align-items:center;gap:10px;margin-bottom:16px">
          <button id="mv-back-btn" class="btn-secondary" style="padding:4px 12px;font-size:12px">← Volver</button>
          <span style="font-size:13px;font-weight:600">${title}</span>
        </div>
        <div id="mv-form-body"></div>`;
      formEl.querySelector("#mv-back-btn").addEventListener("click", () => {
        formEl.style.display = "none";
        formEl.innerHTML = "";
        mainEl.style.display = "block";
        _loadAndRender();
      });
      renderFn(formEl.querySelector("#mv-form-body"));
    };

    const _hideForm = (stockChanged = false) => {
      const mainEl = area.querySelector("#mv-main");
      const formEl = area.querySelector("#mv-form-area");
      formEl.style.display = "none";
      formEl.innerHTML = "";
      mainEl.style.display = "block";
      if (stockChanged) refreshKpisRow();
    };

    const _provOpts = () => proveedores.map(p => `<option value="${p.id}">${escHtml(p.nombre)}</option>`).join("");

    const _renderFormEntrada = (body) => {
      const _inp = (extra="") => `width:100%;margin-top:4px;padding:7px;box-sizing:border-box;background:var(--surface2);border:1px solid var(--border);border-radius:6px;color:var(--text);font-size:12px;${extra}`;
      const _provCards = () => proveedores.length === 0
        ? `<p style="font-size:11px;color:var(--text-muted)">Sin proveedores registrados</p>`
        : proveedores.map(p => {
            const rating = p.rating != null ? `★ ${escHtml(parseFloat(p.rating).toFixed(1))}` : "";
            const prodList = p.productos || [];
            const prods = prodList.length
              ? prodList.map(nombre => `<span style="background:var(--surface);border:1px solid var(--border);border-radius:10px;padding:2px 7px;font-size:10px;white-space:nowrap">${escHtml(nombre)}</span>`).join("")
              : `<span style="font-size:10px;color:var(--text-muted);font-style:italic">Sin entradas registradas</span>`;
            return `<div style="background:var(--surface2);border:1px solid var(--border);border-radius:8px;padding:10px 12px;margin-bottom:8px;cursor:pointer" data-prov-id="${p.id}" data-prov-nombre="${escHtml(p.nombre)}">
              <div style="display:flex;justify-content:space-between;align-items:center">
                <span style="font-size:12px;font-weight:600">${escHtml(p.nombre)}</span>
                <span style="font-size:11px;color:var(--yellow)">${rating}</span>
              </div>
              <div style="font-size:11px;color:var(--text-muted);margin:2px 0">Entrega: ${escHtml(p.tiempo_entrega_dias ?? "—")}d</div>
              <div style="display:flex;flex-wrap:wrap;gap:4px;margin-top:4px">${prods}</div>
            </div>`;
          }).join("");

      const _loadProdsEntrada = async (sedeId) => {
        const prodSel = body.querySelector("#mv-e-prod");
        prodSel.innerHTML = `<option value="">Cargando…</option>`;
        prodSel.disabled  = true;
        try {
          const r = await fetch(`/api/productos?sede_id=${sedeId}`, { headers: getHeaders() });
          const prods = r.ok ? await r.json() : [];
          if (!prods.length) {
            prodSel.innerHTML = `<option value="">Sin productos en este almacén</option>`;
          } else {
            prodSel.innerHTML = `<option value="">— seleccionar —</option>` +
              prods.map(p => `<option value="${p.id}" data-precio="${p.precio_compra || p.precio_venta || 0}">${escHtml(p.nombre)}</option>`).join("");
            prodSel.disabled = false;
          }
        } catch { prodSel.innerHTML = `<option value="">Error al cargar productos</option>`; }
      };

      const autoSede = sedes.length === 1 ? sedes[0] : null;

      body.innerHTML = `
        <div style="display:flex;gap:20px;align-items:flex-start">
          <div style="flex:0 0 380px;display:flex;flex-direction:column;gap:10px">
            <label style="font-size:12px;color:var(--text-muted)">Almacén *
              <select id="mv-e-sede" style="${_inp()}">
                <option value="">— seleccionar —</option>${_sedeOpts()}
              </select>
            </label>
            <label style="font-size:12px;color:var(--text-muted)">Producto *
              <select id="mv-e-prod" style="${_inp()}" disabled>
                <option value="">${autoSede ? "Cargando…" : "— Selecciona un almacén primero —"}</option>
              </select>
            </label>
            <label style="font-size:12px;color:var(--text-muted)">Cantidad *
              <input id="mv-e-cant" type="number" min="1" placeholder="0" style="${_inp()}">
            </label>
            <label style="font-size:12px;color:var(--text-muted)">Proveedor *
              <select id="mv-e-prov" style="${_inp()}" required>
                <option value="">— seleccionar —</option>${_provOpts()}
              </select>
            </label>
            <label style="font-size:12px;color:var(--text-muted)">Precio Unitario
              <input id="mv-e-precio" type="number" min="0" step="0.01" placeholder="0.00" style="${_inp()}">
            </label>
            <label style="font-size:12px;color:var(--text-muted)">Referencia
              <input id="mv-e-ref" type="text" placeholder="Ej: OC-001, Factura #123 (opcional)" style="${_inp()}">
            </label>
            <label style="font-size:12px;color:var(--text-muted)">Código de Lote
              <input id="mv-e-lote" type="text" placeholder="Ej: LOT-2026-001 (opcional)" style="${_inp()}">
            </label>
            <label style="font-size:12px;color:var(--text-muted)">Fecha de Vencimiento
              <input id="mv-e-venc" type="date" style="${_inp()}">
            </label>
            <label style="font-size:12px;color:var(--text-muted)">Observación
              <input id="mv-e-obs" type="text" placeholder="Opcional" style="${_inp()}">
            </label>
            <div id="mv-e-err" style="color:var(--red);font-size:11px;display:none"></div>
            <div style="display:flex;gap:8px;margin-top:4px">
              <button id="mv-e-save" class="btn-primary" style="padding:7px 18px;font-size:12px">Registrar Entrada</button>
            </div>
          </div>
          <div style="flex:1;min-width:220px">
            <div style="font-size:11px;font-weight:700;letter-spacing:.08em;color:var(--text-muted);margin-bottom:8px">PROVEEDORES REGISTRADOS</div>
            <div id="mv-e-prov-cards">${_provCards()}</div>
          </div>
        </div>`;

      if (autoSede) { body.querySelector("#mv-e-sede").value = autoSede.id; _loadProdsEntrada(autoSede.id); }

      body.querySelector("#mv-e-sede").addEventListener("change", e => {
        const sedeId = e.target.value;
        if (sedeId) _loadProdsEntrada(sedeId);
        else {
          const prodSel = body.querySelector("#mv-e-prod");
          prodSel.innerHTML = `<option value="">— Selecciona un almacén primero —</option>`;
          prodSel.disabled  = true;
        }
      });

      body.querySelector("#mv-e-prod").addEventListener("change", e => {
        const precio = e.target.selectedOptions[0]?.dataset.precio || "";
        if (precio) body.querySelector("#mv-e-precio").value = parseFloat(precio).toFixed(2);
      });
      body.querySelectorAll("[data-prov-id]").forEach(card => {
        card.addEventListener("click", () => {
          body.querySelector("#mv-e-prov").value = card.dataset.provId;
          body.querySelectorAll("[data-prov-id]").forEach(c => c.style.borderColor = "var(--border)");
          card.style.borderColor = "var(--accent, #00D084)";
        });
      });
      body.querySelector("#mv-e-save").addEventListener("click", async () => {
        const sedeId = parseInt(body.querySelector("#mv-e-sede").value);
        const prodId = parseInt(body.querySelector("#mv-e-prod").value);
        const cant   = parseInt(body.querySelector("#mv-e-cant").value);
        const errEl  = body.querySelector("#mv-e-err");
        if (!sedeId) { errEl.textContent = "Selecciona un almacén."; errEl.style.display = "block"; return; }
        if (!prodId || !cant || cant <= 0) { errEl.textContent = "Selecciona un producto e ingresa cantidad válida."; errEl.style.display = "block"; return; }
        const provId = body.querySelector("#mv-e-prov").value;
        if (!provId) { errEl.textContent = "Selecciona un proveedor."; errEl.style.display = "block"; return; }
        const payload = {
          producto_id:  prodId, cantidad: cant,
          sede_id:      sedeId,
          proveedor_id: parseInt(provId),
          precio_unit:  parseFloat(body.querySelector("#mv-e-precio").value) || 0,
          referencia:   body.querySelector("#mv-e-ref").value.trim() || null,
          lote_codigo:  body.querySelector("#mv-e-lote").value.trim(),
          fecha_venc:   body.querySelector("#mv-e-venc").value || null,
          observacion:  body.querySelector("#mv-e-obs").value.trim(),
        };
        try {
          const r = await fetch("/api/movimientos/entrada", { method: "POST", headers: { ...getHeaders(), "Content-Type": "application/json" }, body: JSON.stringify(payload) });
          const res = await r.json();
          if (!r.ok) throw new Error(extractError(res));
          _hideForm(true); _loadAndRender();
        } catch(err) { errEl.textContent = err.message; errEl.style.display = "block"; }
      });
    };

    const _renderFormSalida = (body) => {
      const _inp = (extra="") => `width:100%;margin-top:4px;padding:7px;box-sizing:border-box;background:var(--surface2);border:1px solid var(--border);border-radius:6px;color:var(--text);font-size:12px;${extra}`;

      const _loadProdsSalida = async (sedeId) => {
        const prodSel = body.querySelector("#mv-s-prod");
        prodSel.innerHTML = `<option value="">Cargando…</option>`;
        prodSel.disabled  = true;
        try {
          const r = await fetch(`/api/productos?sede_id=${sedeId}&solo_con_stock=true`, { headers: getHeaders() });
          const prods = r.ok ? await r.json() : [];
          if (!prods.length) {
            prodSel.innerHTML = `<option value="">Sin stock en este almacén</option>`;
          } else {
            prodSel.innerHTML = `<option value="">— seleccionar —</option>` +
              prods.map(p => `<option value="${p.id}" data-precio="${p.precio_venta || 0}">${escHtml(p.nombre)}</option>`).join("");
            prodSel.disabled = false;
          }
        } catch { prodSel.innerHTML = `<option value="">Error al cargar productos</option>`; }
      };

      const autoSede = sedes.length === 1 ? sedes[0] : null;

      body.innerHTML = `
        <div style="max-width:480px;display:flex;flex-direction:column;gap:10px">
          <label style="font-size:12px;color:var(--text-muted)">Almacén de Origen *
            <select id="mv-s-sede" style="${_inp()}">
              <option value="">— seleccionar —</option>${_sedeOpts()}
            </select>
          </label>
          <label style="font-size:12px;color:var(--text-muted)">Producto *
            <select id="mv-s-prod" style="${_inp()}" disabled>
              <option value="">${autoSede ? "Cargando…" : "— Selecciona un almacén primero —"}</option>
            </select>
          </label>
          <label style="font-size:12px;color:var(--text-muted)">Cantidad *
            <input id="mv-s-cant" type="number" min="1" placeholder="0" style="${_inp()}">
          </label>
          <label style="font-size:12px;color:var(--text-muted)">Cliente
            <input id="mv-s-cli" type="text" placeholder="Nombre del cliente" style="${_inp()}">
          </label>
          <label style="font-size:12px;color:var(--text-muted)">Precio Unitario
            <input id="mv-s-precio" type="number" min="0" step="0.01" placeholder="0.00" style="${_inp()}">
          </label>
          <label style="font-size:12px;color:var(--text-muted)">Observación
            <input id="mv-s-obs" type="text" placeholder="Opcional" style="${_inp()}">
          </label>
          <div id="mv-s-err" style="color:var(--red);font-size:11px;display:none"></div>
          <div style="display:flex;gap:8px;margin-top:4px">
            <button id="mv-s-save" class="btn-primary" style="padding:7px 18px;font-size:12px">Registrar Salida</button>
          </div>
        </div>`;

      if (autoSede) { body.querySelector("#mv-s-sede").value = autoSede.id; _loadProdsSalida(autoSede.id); }

      body.querySelector("#mv-s-sede").addEventListener("change", e => {
        const sedeId = e.target.value;
        if (sedeId) _loadProdsSalida(sedeId);
        else {
          const prodSel = body.querySelector("#mv-s-prod");
          prodSel.innerHTML = `<option value="">— Selecciona un almacén primero —</option>`;
          prodSel.disabled  = true;
        }
      });
      body.querySelector("#mv-s-prod").addEventListener("change", e => {
        const precio = e.target.selectedOptions[0]?.dataset.precio || "";
        if (precio) body.querySelector("#mv-s-precio").value = parseFloat(precio).toFixed(2);
      });
      body.querySelector("#mv-s-save").addEventListener("click", async () => {
        const sedeId = parseInt(body.querySelector("#mv-s-sede").value);
        const prodId = parseInt(body.querySelector("#mv-s-prod").value);
        const cant   = parseInt(body.querySelector("#mv-s-cant").value);
        const errEl  = body.querySelector("#mv-s-err");
        if (!sedeId) { errEl.textContent = "Selecciona un almacén."; errEl.style.display = "block"; return; }
        if (!prodId || !cant || cant <= 0) { errEl.textContent = "Selecciona un producto e ingresa cantidad válida."; errEl.style.display = "block"; return; }
        const payload = {
          producto_id: prodId, cantidad: cant,
          sede_id:     sedeId,
          cliente:     body.querySelector("#mv-s-cli").value.trim(),
          precio_unit: parseFloat(body.querySelector("#mv-s-precio").value) || 0,
          observacion: body.querySelector("#mv-s-obs").value.trim(),
        };
        try {
          const r = await fetch("/api/movimientos/salida", { method: "POST", headers: { ...getHeaders(), "Content-Type": "application/json" }, body: JSON.stringify(payload) });
          const res = await r.json();
          if (!r.ok) throw new Error(extractError(res));
          _hideForm(true); _loadAndRender();
        } catch(err) { errEl.textContent = err.message; errEl.style.display = "block"; }
      });
    };

    const _renderFormTransferencia = (body) => {
      const _inp = (extra="") => `width:100%;margin-top:4px;padding:7px;box-sizing:border-box;background:var(--surface2);border:1px solid var(--border);border-radius:6px;color:var(--text);font-size:12px;${extra}`;

      const _loadProdsTransf = async (sedeId) => {
        const prodSel = body.querySelector("#mv-t-prod");
        const destSel = body.querySelector("#mv-t-dest");
        prodSel.innerHTML = `<option value="">Cargando…</option>`;
        prodSel.disabled  = true;
        // Actualizar destinos excluyendo el origen seleccionado
        destSel.innerHTML = `<option value="">— seleccionar —</option>${_sedeOpts(parseInt(sedeId))}`;
        try {
          const r = await fetch(`/api/productos?sede_id=${sedeId}&solo_con_stock=true`, { headers: getHeaders() });
          const prods = r.ok ? await r.json() : [];
          if (!prods.length) {
            prodSel.innerHTML = `<option value="">Sin stock en este almacén</option>`;
          } else {
            prodSel.innerHTML = `<option value="">— seleccionar —</option>` +
              prods.map(p => `<option value="${p.id}">${escHtml(p.nombre)}</option>`).join("");
            prodSel.disabled = false;
          }
        } catch { prodSel.innerHTML = `<option value="">Error al cargar productos</option>`; }
      };

      body.innerHTML = `
        <div style="max-width:480px;display:flex;flex-direction:column;gap:10px">
          <label style="font-size:12px;color:var(--text-muted)">Almacén Origen *
            <select id="mv-t-orig" style="${_inp()}">
              <option value="">— seleccionar —</option>${_sedeOpts()}
            </select>
          </label>
          <label style="font-size:12px;color:var(--text-muted)">Producto *
            <select id="mv-t-prod" style="${_inp()}" disabled>
              <option value="">— Selecciona el almacén origen primero —</option>
            </select>
          </label>
          <label style="font-size:12px;color:var(--text-muted)">Almacén Destino *
            <select id="mv-t-dest" style="${_inp()}">
              <option value="">— seleccionar —</option>${_sedeOpts()}
            </select>
          </label>
          <label style="font-size:12px;color:var(--text-muted)">Cantidad *
            <input id="mv-t-cant" type="number" min="1" placeholder="0" style="${_inp()}">
          </label>
          <label style="font-size:12px;color:var(--text-muted)">Motivo
            <input id="mv-t-obs" type="text" placeholder="Opcional" style="${_inp()}">
          </label>
          <div id="mv-t-err" style="color:var(--red);font-size:11px;display:none"></div>
          <div style="display:flex;gap:8px;margin-top:4px">
            <button id="mv-t-save" class="btn-primary" style="padding:7px 18px;font-size:12px">Registrar Transferencia</button>
          </div>
        </div>`;

      body.querySelector("#mv-t-orig").addEventListener("change", e => {
        const sedeId = e.target.value;
        if (sedeId) _loadProdsTransf(sedeId);
        else {
          const prodSel = body.querySelector("#mv-t-prod");
          prodSel.innerHTML = `<option value="">— Selecciona el almacén origen primero —</option>`;
          prodSel.disabled  = true;
          body.querySelector("#mv-t-dest").innerHTML = `<option value="">— seleccionar —</option>${_sedeOpts()}`;
        }
      });
      body.querySelector("#mv-t-save").addEventListener("click", async () => {
        const origId = parseInt(body.querySelector("#mv-t-orig").value);
        const destId = parseInt(body.querySelector("#mv-t-dest").value);
        const prodId = parseInt(body.querySelector("#mv-t-prod").value);
        const cant   = parseInt(body.querySelector("#mv-t-cant").value);
        const errEl  = body.querySelector("#mv-t-err");
        if (!origId || !destId || !prodId || !cant || cant <= 0) { errEl.textContent = "Todos los campos marcados con * son obligatorios."; errEl.style.display = "block"; return; }
        if (origId === destId) { errEl.textContent = "Sede origen y destino deben ser diferentes."; errEl.style.display = "block"; return; }
        const payload = {
          producto_id: prodId, cantidad: cant,
          sede_origen_id: origId, sede_destino_id: destId,
          observacion: body.querySelector("#mv-t-obs").value.trim(),
        };
        try {
          const r = await fetch("/api/movimientos/transferencia", { method: "POST", headers: { ...getHeaders(), "Content-Type": "application/json" }, body: JSON.stringify(payload) });
          const res = await r.json();
          if (!r.ok) throw new Error(extractError(res));
          _hideForm(true); _loadAndRender();
        } catch(err) { errEl.textContent = err.message; errEl.style.display = "block"; }
      });
    };

    // ── Formularios de EDICIÓN ────────────────────────────────────────────────

    const _inp = (extra="") => `width:100%;margin-top:4px;padding:7px;box-sizing:border-box;background:var(--surface2);border:1px solid var(--border);border-radius:6px;color:var(--text);font-size:12px;${extra}`;

    const _renderFormEditEntrada = (body, raw) => {
      body.innerHTML = `
        <div style="max-width:480px;display:flex;flex-direction:column;gap:10px">
          <label style="font-size:12px;color:var(--text-muted)">Almacén *
            <select id="mv-ee-sede" style="${_inp()}">
              <option value="">— seleccionar —</option>${sedes.map(s => `<option value="${s.id}"${s.id === raw.sede_id ? " selected" : ""}>${escHtml(s.nombre)}</option>`).join("")}
            </select>
          </label>
          <label style="font-size:12px;color:var(--text-muted)">Cantidad *
            <input id="mv-ee-cant" type="number" min="1" value="${raw.cantidad}" style="${_inp()}">
          </label>
          <label style="font-size:12px;color:var(--text-muted)">Proveedor
            <select id="mv-ee-prov" style="${_inp()}">
              <option value="">— Ninguno —</option>${proveedores.map(p => `<option value="${p.id}"${p.id === raw.proveedor_id ? " selected" : ""}>${escHtml(p.nombre)}</option>`).join("")}
            </select>
          </label>
          <label style="font-size:12px;color:var(--text-muted)">Precio Unitario
            <input id="mv-ee-precio" type="number" min="0" step="0.01" value="${raw.precio_unit ?? 0}" style="${_inp()}">
          </label>
          <label style="font-size:12px;color:var(--text-muted)">Referencia
            <input id="mv-ee-ref" type="text" value="${escHtml(raw.referencia || "")}" style="${_inp()}">
          </label>
          <label style="font-size:12px;color:var(--text-muted)">Observación
            <input id="mv-ee-obs" type="text" value="${escHtml(raw.observacion || "")}" style="${_inp()}">
          </label>
          <div id="mv-ee-err" style="color:var(--red);font-size:11px;display:none"></div>
          <div style="display:flex;gap:8px;margin-top:4px">
            <button id="mv-ee-save" class="btn-primary" style="padding:7px 18px;font-size:12px">Guardar cambios</button>
          </div>
        </div>`;

      body.querySelector("#mv-ee-save").addEventListener("click", async () => {
        const errEl   = body.querySelector("#mv-ee-err");
        const cant    = parseInt(body.querySelector("#mv-ee-cant").value);
        if (!cant || cant <= 0) { errEl.textContent = "La cantidad debe ser mayor a 0."; errEl.style.display = "block"; return; }
        const sedeId  = parseInt(body.querySelector("#mv-ee-sede").value) || null;
        const provId  = body.querySelector("#mv-ee-prov").value;
        const payload = {
          sede_id:      sedeId,
          cantidad:     cant,
          proveedor_id: provId ? parseInt(provId) : null,
          proveedor:    provId ? (proveedores.find(p => p.id == provId)?.nombre || "") : "",
          precio_unit:  parseFloat(body.querySelector("#mv-ee-precio").value) || 0,
          referencia:   body.querySelector("#mv-ee-ref").value.trim(),
          observacion:  body.querySelector("#mv-ee-obs").value.trim(),
        };
        try {
          const r = await fetch(`/api/movimientos/entrada/${raw.id}`, {
            method: "PUT", headers: { ...getHeaders(), "Content-Type": "application/json" },
            body: JSON.stringify(payload),
          });
          const res = await r.json();
          if (!r.ok) throw new Error(res.detail || res.message || "Error");
          _hideForm(true); _loadAndRender();
        } catch(err) { errEl.textContent = err.message; errEl.style.display = "block"; }
      });
    };

    const _renderFormEditSalida = (body, raw) => {
      body.innerHTML = `
        <div style="max-width:480px;display:flex;flex-direction:column;gap:10px">
          <label style="font-size:12px;color:var(--text-muted)">Almacén de Origen *
            <select id="mv-es-sede" style="${_inp()}">
              <option value="">— seleccionar —</option>${sedes.map(s => `<option value="${s.id}"${s.id === raw.sede_id ? " selected" : ""}>${escHtml(s.nombre)}</option>`).join("")}
            </select>
          </label>
          <label style="font-size:12px;color:var(--text-muted)">Cantidad *
            <input id="mv-es-cant" type="number" min="1" value="${raw.cantidad}" style="${_inp()}">
          </label>
          <label style="font-size:12px;color:var(--text-muted)">Cliente
            <input id="mv-es-cli" type="text" value="${escHtml(raw.cliente || "")}" style="${_inp()}">
          </label>
          <label style="font-size:12px;color:var(--text-muted)">Precio Unitario
            <input id="mv-es-precio" type="number" min="0" step="0.01" value="${raw.precio_unit ?? 0}" style="${_inp()}">
          </label>
          <label style="font-size:12px;color:var(--text-muted)">Observación
            <input id="mv-es-obs" type="text" value="${escHtml(raw.observacion || "")}" style="${_inp()}">
          </label>
          <div id="mv-es-err" style="color:var(--red);font-size:11px;display:none"></div>
          <div style="display:flex;gap:8px;margin-top:4px">
            <button id="mv-es-save" class="btn-primary" style="padding:7px 18px;font-size:12px">Guardar cambios</button>
          </div>
        </div>`;

      body.querySelector("#mv-es-save").addEventListener("click", async () => {
        const errEl = body.querySelector("#mv-es-err");
        const cant  = parseInt(body.querySelector("#mv-es-cant").value);
        if (!cant || cant <= 0) { errEl.textContent = "La cantidad debe ser mayor a 0."; errEl.style.display = "block"; return; }
        const payload = {
          sede_id:     parseInt(body.querySelector("#mv-es-sede").value) || null,
          cantidad:    cant,
          cliente:     body.querySelector("#mv-es-cli").value.trim(),
          precio_unit: parseFloat(body.querySelector("#mv-es-precio").value) || 0,
          observacion: body.querySelector("#mv-es-obs").value.trim(),
        };
        try {
          const r = await fetch(`/api/movimientos/salida/${raw.id}`, {
            method: "PUT", headers: { ...getHeaders(), "Content-Type": "application/json" },
            body: JSON.stringify(payload),
          });
          const res = await r.json();
          if (!r.ok) throw new Error(res.detail || res.message || "Error");
          _hideForm(true); _loadAndRender();
        } catch(err) { errEl.textContent = err.message; errEl.style.display = "block"; }
      });
    };

    const _renderFormEditTransferencia = (body, raw) => {
      body.innerHTML = `
        <div style="max-width:480px;display:flex;flex-direction:column;gap:10px">
          <div style="padding:10px;background:var(--surface2);border-radius:6px;font-size:11px;color:var(--text-muted)">
            <strong style="color:var(--text)">${escHtml(raw.producto)}</strong><br>
            ${escHtml(raw.sede_origen)} → ${escHtml(raw.sede_destino)}
          </div>
          <label style="font-size:12px;color:var(--text-muted)">Cantidad *
            <input id="mv-et-cant" type="number" min="1" value="${raw.cantidad}" style="${_inp()}">
          </label>
          <label style="font-size:12px;color:var(--text-muted)">Motivo / Observación
            <input id="mv-et-obs" type="text" value="${escHtml(raw.observacion || "")}" style="${_inp()}">
          </label>
          <div id="mv-et-err" style="color:var(--red);font-size:11px;display:none"></div>
          <div style="display:flex;gap:8px;margin-top:4px">
            <button id="mv-et-save" class="btn-primary" style="padding:7px 18px;font-size:12px">Guardar cambios</button>
          </div>
        </div>`;

      body.querySelector("#mv-et-save").addEventListener("click", async () => {
        const errEl = body.querySelector("#mv-et-err");
        const cant  = parseInt(body.querySelector("#mv-et-cant").value);
        if (!cant || cant <= 0) { errEl.textContent = "La cantidad debe ser mayor a 0."; errEl.style.display = "block"; return; }
        const payload = { cantidad: cant, observacion: body.querySelector("#mv-et-obs").value.trim() };
        try {
          const r = await fetch(`/api/movimientos/transferencia/${raw.id}`, {
            method: "PUT", headers: { ...getHeaders(), "Content-Type": "application/json" },
            body: JSON.stringify(payload),
          });
          const res = await r.json();
          if (!r.ok) throw new Error(res.detail || res.message || "Error");
          _hideForm(true); _loadAndRender();
        } catch(err) { errEl.textContent = err.message; errEl.style.display = "block"; }
      });
    };

    const _todayStr = new Date().toISOString().slice(0, 10);
    area.innerHTML = `
      ${pageHeader({ title: "Movimientos de Inventario", subtitle: "Entradas, salidas y transferencias" })}
      <div id="mv-main" style="padding:20px">
        <div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:16px">
          <button id="mv-tab-entradas"       style="${_tabStyle("entradas")}">Entradas</button>
          <button id="mv-tab-salidas"        style="${_tabStyle("salidas")}">Salidas</button>
          <button id="mv-tab-transferencias" style="${_tabStyle("transferencias")}">Transferencias</button>
          <span style="width:1px;background:var(--border);margin:0 4px;align-self:stretch"></span>
          <button id="mv-tab-productos"      style="${_tabStyle("productos")}">Productos</button>
          <button id="mv-tab-categorias"     style="${_tabStyle("categorias")}">Categorías</button>
        </div>
        <div id="mv-filtros" style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-bottom:12px">
          <label style="font-size:11px;color:var(--text-muted)">Sede
            <select id="mv-sede" style="margin-left:4px;padding:4px 6px;background:var(--surface2);border:1px solid var(--border);border-radius:5px;color:var(--text);font-size:11px">
              <option value="">— Todas —</option>
              ${sedes.map(s => `<option value="${s.id}">${escHtml(s.nombre)}</option>`).join("")}
            </select>
          </label>
          <label style="font-size:11px;color:var(--text-muted)">Desde
            <input type="date" id="mv-fecha-desde" value="${_todayStr}" style="margin-left:4px;padding:4px 6px;background:var(--surface2);border:1px solid var(--border);border-radius:5px;color:var(--text);font-size:11px">
          </label>
          <label style="font-size:11px;color:var(--text-muted)">Hasta
            <input type="date" id="mv-fecha-hasta" value="${_todayStr}" style="margin-left:4px;padding:4px 6px;background:var(--surface2);border:1px solid var(--border);border-radius:5px;color:var(--text);font-size:11px">
          </label>
          <button id="mv-btn-filtrar" style="padding:4px 12px;font-size:11px;background:var(--surface2);border:1px solid var(--border);border-radius:5px;color:var(--text);cursor:pointer">Filtrar</button>
        </div>
        <div id="mv-table-wrap"></div>
      </div>
      <div id="mv-form-area" style="display:none;padding:20px"></div>`;

    area.querySelector("#mv-tab-entradas").addEventListener("click", () => {
      activeTab = "entradas";
      _pages[activeTab] = 1;
      area.querySelector("#mv-filtros").style.display = "flex";
      _loadAndRender();
    });
    area.querySelector("#mv-tab-salidas").addEventListener("click", () => {
      activeTab = "salidas";
      _pages[activeTab] = 1;
      area.querySelector("#mv-filtros").style.display = "flex";
      _loadAndRender();
    });
    area.querySelector("#mv-tab-transferencias").addEventListener("click", () => {
      activeTab = "transferencias";
      _pages[activeTab] = 1;
      area.querySelector("#mv-filtros").style.display = "flex";
      _loadAndRender();
    });
    area.querySelector("#mv-tab-productos").addEventListener("click", () => {
      activeTab = "productos";
      area.querySelector("#mv-filtros").style.display = "none";
      _loadAndRender();
    });
    area.querySelector("#mv-tab-categorias").addEventListener("click", () => {
      activeTab = "categorias";
      area.querySelector("#mv-filtros").style.display = "none";
      _loadAndRender();
    });
    area.querySelector("#mv-btn-filtrar").addEventListener("click", () => { _pages[activeTab] = 1; _loadAndRender(); });
    area.querySelector("#mv-sede").addEventListener("change", () => { _pages[activeTab] = 1; _loadAndRender(); });

    await _loadAndRender();
  } catch(e) { showError(area, e.message); }
}

