/* ── wizard.js — Generador de config.json (3 pasos) ──────────────────────────
   Requiere sesión activa (JWT). Redirige a /login si no hay token.
   Soporta: CSV, Excel (multi-hoja, multi-tabla), PostgreSQL, MySQL, SQL Server,
            API REST, Google Sheets.
────────────────────────────────────────────────────────────────────────────── */
import { API_BASE }              from "../config.js";
import { escHtml }               from "../utils.js";
import { guardAuth, getToken }   from "../auth.js";

guardAuth();

// ── Estado ────────────────────────────────────────────────────────────────────
const S = {
  step:         1,
  sourceType:   "file",   // "file" | "db" | "api" | "googlesheets"
  // File source
  file:         null,
  columns:      [],
  preview:      [],
  warnings:     [],
  totalRows:    0,
  sheets:       [],
  activeSheet:  "",
  colTypes:     {},
  // Tabla actual en edición
  tabla:        "stock",
  mapping:      {},       // { distribot_field: "columna_fuente" }
  autoMapped:   new Set(), // campos pre-seleccionados por autoMap()
  // Multi-tabla acumulado: { tabla: { hoja?, modo, mapping, query?, endpoint?, range? } }
  tablas:       {},
};

// ── Campos por tabla ──────────────────────────────────────────────────────────
const FIELDS = {
  stock:    { req: ["producto_id","cantidad"], opt: ["nombre","categoria","unidad","precio_compra","precio_venta"] },
  entradas: { req: ["producto_id","cantidad"], opt: ["fecha","nombre","proveedor","precio_unit","referencia"] },
  salidas:  { req: ["producto_id","cantidad"], opt: ["fecha","nombre","cliente","precio_unit","referencia"] },
  lotes:    { req: ["producto_id","cantidad"], opt: ["nombre","lote_codigo","fecha_venc"] },
};

const MODO     = { stock: "replace", entradas: "append", salidas: "append", lotes: "append" };
const DB_PORTS = { postgres: "5432", mysql: "3306", sqlserver: "1433" };

// ── Helpers DOM ───────────────────────────────────────────────────────────────
const $  = id  => document.getElementById(id);
const el = tag => document.createElement(tag);

function setError(msg) {
  const div = $("wz-error");
  div.textContent = msg;
  div.style.display = msg ? "block" : "none";
}

function setStep(n) {
  S.step = n;
  document.querySelectorAll(".wz-panel").forEach(p =>
    p.classList.toggle("active", p.dataset.step == n)
  );
  document.querySelectorAll(".wz-step-ind").forEach(s => {
    const sn = +s.dataset.step;
    s.classList.toggle("done",   sn < n);
    s.classList.toggle("active", sn === n);
    // Pasos completados son clickables para volver atrás
    s.onclick = sn < n ? () => setStep(sn) : null;
  });
}

// ── PASO 1: Fuente ────────────────────────────────────────────────────────────
function initStep1() {
  // Source type tabs
  document.querySelectorAll(".wz-tab").forEach(tab => {
    tab.addEventListener("click", () => {
      const src = tab.dataset.source;
      S.sourceType = src;
      document.querySelectorAll(".wz-tab").forEach(t => t.classList.toggle("active", t === tab));
      document.querySelectorAll(".src-panel").forEach(p => p.classList.remove("active"));
      const panelId = src === "file" ? "src-file"
                    : src === "db"   ? "src-db"
                    : src === "api"  ? "src-api"
                    :                  "src-gs";
      $(panelId)?.classList.add("active");
    });
  });

  // DB engine → puerto automático
  $("db-engine")?.addEventListener("change", e => {
    const port = DB_PORTS[e.target.value] || "5432";
    $("db-port").value = port;
  });

  // File upload
  const zone  = $("drop-zone");
  const input = $("file-input");
  zone.addEventListener("dragover",  e => { e.preventDefault(); zone.classList.add("drag-over"); });
  zone.addEventListener("dragleave", ()  => zone.classList.remove("drag-over"));
  zone.addEventListener("drop", e => {
    e.preventDefault();
    zone.classList.remove("drag-over");
    pickFile(e.dataTransfer.files[0]);
  });
  zone.addEventListener("click", () => input.click());
  input.addEventListener("change", () => pickFile(input.files[0]));
  $("btn-detect")?.addEventListener("click", detectColumns);

  // Non-file → skip detect, go to step 2
  const goToMapping = () => {
    S.columns = [];
    S.mapping  = {};
    setError("");
    renderStep2();
    setStep(2);
  };
  $("btn-db-config")?.addEventListener("click", goToMapping);
  $("btn-api-config")?.addEventListener("click", goToMapping);
  $("btn-gs-config")?.addEventListener("click",  goToMapping);
}

function pickFile(file) {
  if (!file) return;
  const ext = file.name.split(".").pop().toLowerCase();
  if (!["csv","xls","xlsx"].includes(ext)) {
    setError("Solo se aceptan archivos CSV o Excel (.xls/.xlsx).");
    return;
  }
  S.file = file;
  setError("");
  _renderFileFeedback(file);
}

function _renderFileFeedback(file) {
  const zone = $("drop-zone");
  zone.parentNode.querySelector(".file-feedback")?.remove();
  zone.classList.add("has-file");

  const sizeStr = file.size < 1024 * 1024
    ? `${(file.size / 1024).toFixed(1)} KB`
    : `${(file.size / 1024 / 1024).toFixed(1)} MB`;

  const fb = el("div");
  fb.className = "file-feedback";
  fb.innerHTML = `
    <span class="file-check">✓</span>
    <div class="file-info">
      <span class="file-name-text">${escHtml(file.name)}</span>
      <span class="file-size-text">${escHtml(sizeStr)}</span>
    </div>
    <button class="btn-file-remove" type="button" title="Quitar archivo">✕</button>`;
  zone.parentNode.insertBefore(fb, zone.nextSibling);

  fb.querySelector(".btn-file-remove").addEventListener("click", e => {
    e.stopPropagation();
    S.file = null;
    fb.remove();
    zone.classList.remove("has-file");
    $("file-input").value = "";
    setError("");
  });
}

async function detectColumns() {
  if (!S.file) { setError("Seleccioná un archivo primero."); return; }
  const btn = $("btn-detect");
  btn.disabled = true;
  btn.textContent = "Analizando…";
  btn.classList.add("is-loading");
  setError("");
  try {
    const fd = new FormData();
    fd.append("file", S.file);
    if (S.activeSheet) fd.append("sheet", S.activeSheet);
    const res = await fetch(`${API_BASE}/wizard/detect`, {
      method: "POST",
      body: fd,
      credentials: "include",  // SEC-04: Enviar cookie httpOnly automáticamente
    });
    if (!res.ok) {
      const d = await res.json().catch(() => ({}));
      throw new Error(d.detail || `Error ${res.status}`);
    }
    _applyDetectResult(await res.json());
    S.mapping = {};
    autoMap();
    renderStep2();
    setStep(2);
  } catch (e) {
    setError(e.message);
  } finally {
    btn.disabled = false;
    btn.textContent = "Analizar archivo →";
    btn.classList.remove("is-loading");
  }
}

async function reDetectSheet(sheetName) {
  if (!S.file) return;
  S.activeSheet = sheetName;
  try {
    const fd = new FormData();
    fd.append("file", S.file);
    fd.append("sheet", sheetName);
    const res = await fetch(`${API_BASE}/wizard/detect`, {
      method: "POST",
      body: fd,
      credentials: "include",  // SEC-04: Enviar cookie httpOnly automáticamente
    });
    if (!res.ok) return;
    _applyDetectResult(await res.json());
    S.mapping = {};
    autoMap();
    renderStep2();
  } catch { /* silent */ }
}

function _applyDetectResult(data) {
  S.columns     = data.columns        || [];
  S.preview     = data.preview        || [];
  S.totalRows   = data.total_rows     || 0;
  S.warnings    = data.warnings       || [];
  S.sheets      = data.sheets         || [];
  S.activeSheet = data.active_sheet   || S.sheets[0] || "";
  S.colTypes    = data.col_types      || {};
}

// ── Auto-mapeo heurístico ─────────────────────────────────────────────────────
function autoMap() {
  S.autoMapped.clear();
  const all = [...FIELDS[S.tabla].req, ...FIELDS[S.tabla].opt];
  const low = S.columns.map(c => c.toLowerCase());
  all.forEach(field => {
    const i = low.findIndex(c => c === field || c.includes(field) || field.includes(c));
    if (i !== -1) {
      S.mapping[field] = S.columns[i];
      S.autoMapped.add(field);
    }
  });
}

// ── PASO 2: Mapeo ─────────────────────────────────────────────────────────────
function renderStep2() {
  const container = $("mapping-table");
  container.innerHTML = "";
  const isFile = S.sourceType === "file";

  // Selector de tipo de tabla
  const tablaDiv = el("div");
  tablaDiv.className = "wz-field-row";
  tablaDiv.innerHTML = `
    <label>Tipo de datos a mapear</label>
    <select id="map-tabla-sel" class="wz-select">
      <option value="stock"    ${S.tabla==="stock"    ? "selected":""}>Stock (inventario actual)</option>
      <option value="entradas" ${S.tabla==="entradas" ? "selected":""}>Entradas (compras / recepciones)</option>
      <option value="salidas"  ${S.tabla==="salidas"  ? "selected":""}>Salidas (ventas / despachos)</option>
      <option value="lotes"    ${S.tabla==="lotes"    ? "selected":""}>Lotes (vencimiento)</option>
    </select>`;
  container.appendChild(tablaDiv);
  tablaDiv.querySelector("#map-tabla-sel").addEventListener("change", e => {
    S.tabla = e.target.value;
    S.mapping = {};
    if (isFile) autoMap();
    renderStep2();
  });

  // Selector de hoja (solo Excel con múltiples hojas)
  if (isFile && S.sheets.length > 1) {
    const sheetDiv = el("div");
    sheetDiv.className = "wz-field-row";
    sheetDiv.innerHTML = `
      <label>Hoja del archivo Excel</label>
      <select id="map-sheet-sel" class="wz-select">
        ${S.sheets.map(s =>
          `<option value="${escHtml(s)}"${S.activeSheet===s?" selected":""}>${escHtml(s)}</option>`
        ).join("")}
      </select>`;
    container.appendChild(sheetDiv);
    sheetDiv.querySelector("#map-sheet-sel").addEventListener("change", async e => {
      await reDetectSheet(e.target.value);
    });
  }

  // Advertencias
  const allWarnings = [...S.warnings];
  const serialCols  = Object.entries(S.colTypes).filter(([,t]) => t==="date_serial").map(([c]) => c);
  const commaCols   = Object.entries(S.colTypes).filter(([,t]) => t==="comma_decimal").map(([c]) => c);
  const hasTotalRows = Object.values(S.colTypes).includes("total_rows");
  if (serialCols.length)
    allWarnings.push(`Fechas como número serial en: ${serialCols.join(", ")} — puede que Excel no parsee la fecha.`);
  if (commaCols.length)
    allWarnings.push(`Decimales con coma en: ${commaCols.join(", ")} — el agente los convierte automáticamente.`);
  if (hasTotalRows)
    allWarnings.push("Posibles filas de TOTAL/SUBTOTAL detectadas — el agente las filtrará.");

  if (allWarnings.length) {
    const wb = el("div");
    wb.className = "wz-warnings";
    wb.innerHTML = allWarnings.map(w => `<p>⚠ ${escHtml(w)}</p>`).join("");
    container.appendChild(wb);
  }

  // Tabla de mapeo
  const { req, opt } = FIELDS[S.tabla];
  const table = el("table");
  table.className = "wz-map-table";
  table.innerHTML = isFile
    ? `<thead><tr><th>Campo DistriBot</th><th>Columna en tu archivo</th><th>Muestra</th></tr></thead>`
    : `<thead><tr><th>Campo DistriBot</th><th>Nombre en tu fuente de datos</th></tr></thead>`;
  const tbody = el("tbody");

  [...req.map(f => [f,true]), ...opt.map(f => [f,false])].forEach(([field, required]) => {
    const tr = el("tr");
    if (isFile) {
      const isAuto = S.autoMapped.has(field);
      tr.innerHTML = `
        <td>
          <span class="field-name">${escHtml(field)}</span>
          ${required ? '<span class="req-badge">*</span>' : ""}
        </td>
        <td>
          <select class="map-select" data-field="${escHtml(field)}">
            <option value="">${required ? "— seleccionar —" : "— ignorar —"}</option>
            ${S.columns.map(c =>
              `<option value="${escHtml(c)}"${S.mapping[field]===c?" selected":""}>${escHtml(c)}</option>`
            ).join("")}
          </select>
          ${isAuto ? '<span class="auto-chip">auto</span>' : ""}
        </td>
        <td class="sample-cell" data-field="${escHtml(field)}">—</td>`;
    } else {
      tr.innerHTML = `
        <td>
          <span class="field-name">${escHtml(field)}</span>
          ${required ? '<span class="req-badge">*</span>' : ""}
        </td>
        <td>
          <input type="text" class="map-input wz-input" data-field="${escHtml(field)}"
            placeholder="${escHtml(field)}" value="${escHtml(S.mapping[field]||"")}">
        </td>`;
    }
    tbody.appendChild(tr);
  });

  table.appendChild(tbody);
  container.appendChild(table);

  if (isFile) {
    renderPreview(container);
    container.querySelectorAll(".map-select").forEach(sel => {
      sel.addEventListener("change", () => {
        if (sel.value) S.mapping[sel.dataset.field] = sel.value;
        else delete S.mapping[sel.dataset.field];
        _updateSample(sel.dataset.field, sel.value);
        _updateRefWarning(container);
      });
      _updateSample(sel.dataset.field, sel.value);
    });
  } else {
    container.querySelectorAll(".map-input").forEach(inp => {
      inp.addEventListener("input", () => {
        if (inp.value.trim()) S.mapping[inp.dataset.field] = inp.value.trim();
        else delete S.mapping[inp.dataset.field];
      });
    });
  }

  _updateRefWarning(container);

  // Tablas ya configuradas
  const configured = Object.keys(S.tablas);
  if (configured.length) {
    const info = el("div");
    info.className = "wz-info-bar";
    info.innerHTML = `✓ Tablas ya guardadas: <strong>${configured.map(escHtml).join(", ")}</strong> — podés agregar más.`;
    container.appendChild(info);
  }
}

function _updateSample(field, col) {
  const cell = document.querySelector(`.sample-cell[data-field="${field}"]`);
  if (!cell) return;
  if (!col) { cell.textContent = "—"; return; }
  const samples = S.preview
    .map(row => row[col])
    .filter(v => v !== null && v !== undefined && String(v).trim() !== "")
    .slice(0, 2).map(v => String(v));
  cell.textContent = samples.length ? samples.join(", ") : "—";
}

function _updateRefWarning(container) {
  const needsRef = ["entradas","salidas"].includes(S.tabla);
  let refWarn = container.querySelector(".wz-ref-warn");
  if (needsRef && !S.mapping["referencia"]) {
    if (!refWarn) {
      refWarn = el("div");
      refWarn.className = "wz-warnings wz-ref-warn";
      refWarn.innerHTML = `<p>⚠ <strong>Sin referencia mapeada</strong> — cada re-sync puede duplicar registros. Mapeá el número de documento si está disponible.</p>`;
      container.prepend(refWarn);
    }
  } else {
    refWarn?.remove();
  }
}

function renderPreview(container) {
  if (!S.preview.length) return;
  const cols = S.columns.slice(0, 6);
  const extra = S.columns.length > 6;
  const div = el("div");
  div.className = "wz-preview";
  div.innerHTML = `
    <h3>Vista previa — ${Math.min(S.preview.length,5)} filas de ${S.totalRows}</h3>
    <div class="preview-scroll">
      <table>
        <thead><tr>
          ${cols.map(c => `<th>${escHtml(c)}</th>`).join("")}
          ${extra ? "<th>…</th>" : ""}
        </tr></thead>
        <tbody>${S.preview.slice(0,5).map(row =>
          `<tr>${cols.map(c => `<td>${escHtml(String(row[c]??""))}</td>`).join("")}${extra?"<td>…</td>":""}</tr>`
        ).join("")}</tbody>
      </table>
    </div>`;
  container.appendChild(div);
}

function validateMapping() {
  // Limpiar errores previos
  document.querySelectorAll(".map-select.is-error, .wz-input.is-error").forEach(el =>
    el.classList.remove("is-error")
  );

  const missing = FIELDS[S.tabla].req.filter(f => !S.mapping[f]);
  if (missing.length) {
    // Marcar inline los campos faltantes
    missing.forEach(f => {
      document.querySelector(`.map-select[data-field="${f}"], .map-input[data-field="${f}"]`)
        ?.classList.add("is-error");
    });
    setError(`Campos obligatorios sin mapear: ${missing.join(", ")}`);
    return false;
  }
  setError("");
  return true;
}

// Guarda la tabla actual en S.tablas
function commitCurrentTable() {
  const mapping = Object.fromEntries(
    Object.entries(S.mapping).filter(([,col]) => col).map(([field,col]) => [col,field])
  );
  const entry = { modo: MODO[S.tabla], mapping };
  if (S.sourceType === "file" && S.activeSheet) entry.hoja = S.activeSheet;
  if (S.sourceType === "db") {
    const query = ($("db-query-hint")?.value || "").trim();
    if (query) entry.query = query;
  }
  S.tablas[S.tabla] = entry;
}

// ── PASO 3: Config ────────────────────────────────────────────────────────────
function renderStep3() {
  renderConnectorFields();
  renderTablasSummary();
  refreshPreview();

  // Deshabilitado hasta que validateStep3 pase
  const dlBtn = $("btn-download");
  if (dlBtn) dlBtn.disabled = true;

  // Toggle de preview colapsable en móvil
  const wrap = document.querySelector(".wz-config-preview-wrap");
  if (wrap && !wrap.querySelector(".preview-toggle")) {
    const toggle = el("button");
    toggle.className = "preview-toggle";
    toggle.type = "button";
    toggle.textContent = "Ocultar";
    toggle.addEventListener("click", () => {
      wrap.classList.toggle("is-collapsed");
      toggle.textContent = wrap.classList.contains("is-collapsed") ? "Mostrar" : "Ocultar";
    });
    wrap.querySelector(".preview-label")?.appendChild(toggle);
  }
}

function renderConnectorFields() {
  const container = $("connector-fields");
  if (!container) return;

  if (S.sourceType === "file") {
    container.innerHTML = `
      <div class="wz-field-row">
        <label for="cfg-path">Ruta del archivo en la PC cliente</label>
        <input id="cfg-path" type="text" class="wz-input" placeholder="C:\\datos\\archivo.xlsx">
      </div>`;
  } else if (S.sourceType === "db") {
    const engine = $("db-engine")?.value || "postgres";
    const host   = $("db-host")?.value   || "localhost";
    const db     = $("db-name")?.value   || "—";
    container.innerHTML = `
      <div class="wz-info-bar">
        Conectando a <strong>${escHtml(engine)}</strong> en <strong>${escHtml(host)}</strong> / base <strong>${escHtml(db)}</strong>
      </div>
      <div class="wz-field-row">
        <label>Consulta SQL por tabla (opcional — si no se especifica se usa la tabla completa)</label>
        <p class="wz-hint" style="margin:0">Podés editar el mapping directamente en el JSON generado.</p>
      </div>`;
  } else if (S.sourceType === "api") {
    const apiUrl = $("api-base-url")?.value || "—";
    container.innerHTML = `
      <div class="wz-info-bar">
        Conectando a API: <strong>${escHtml(apiUrl.slice(0,60))}${apiUrl.length>60?"…":""}</strong>
      </div>`;
  } else if (S.sourceType === "googlesheets") {
    const gsUrl = $("gs-url")?.value || "—";
    container.innerHTML = `
      <div class="wz-info-bar">
        Google Sheets: <strong>${escHtml(gsUrl.slice(0,60))}${gsUrl.length>60?"…":""}</strong>
      </div>`;
  }
}

function renderTablasSummary() {
  const container = $("tablas-summary");
  if (!container) return;
  const keys = Object.keys(S.tablas);
  if (!keys.length) { container.innerHTML = ""; return; }
  container.innerHTML = `
    <div class="wz-configured-tables">
      <h4>Tablas configuradas</h4>
      ${keys.map(k => {
        const t = S.tablas[k];
        return `<div class="wz-table-chip">
          <strong>${escHtml(k)}</strong>
          ${t.hoja ? `<span>hoja: ${escHtml(t.hoja)}</span>` : ""}
          <span>${Object.keys(t.mapping).length} columnas</span>
          <span>${t.modo}</span>
          <button class="btn-remove-tabla" data-tabla="${escHtml(k)}">✕</button>
        </div>`;
      }).join("")}
    </div>`;
  container.querySelectorAll(".btn-remove-tabla").forEach(btn => {
    btn.addEventListener("click", () => {
      delete S.tablas[btn.dataset.tabla];
      renderTablasSummary();
      refreshPreview();
    });
  });
}

function refreshPreview() {
  const pre = $("config-preview");
  if (pre) pre.textContent = JSON.stringify(buildConfig(), null, 2);
}

function buildConfig() {
  const tid  = ($("cfg-tenant")?.value   || "mi_empresa").trim();
  const key  = ($("cfg-apikey")?.value   || "TU_API_KEY").trim();
  const url  = ($("cfg-url")?.value      || "https://distribot.onrender.com").trim().replace(/\/$/, "");
  const sede = parseInt($("cfg-sede")?.value)     || 1;
  const intv = parseInt($("cfg-interval")?.value) || 5;
  const base = { tenant_id: tid, api_key: key, api_url: url, sede_id: sede, interval_minutes: intv };

  if (S.sourceType === "file") {
    const rawPath = ($("cfg-path")?.value || "C:/datos/archivo.xlsx").trim();
    const path = rawPath.replace(/\\/g, "/");
    const ext  = S.file?.name.split(".").pop().toLowerCase() ?? "csv";
    const tipo = ["xls","xlsx"].includes(ext) ? "excel" : "csv";
    const connector = tipo === "excel"
      ? { type: "excel", path }
      : { type: "csv", path, separator: ",", encoding: "utf-8" };
    return { ...base, connector, tablas: S.tablas };
  }

  if (S.sourceType === "db") {
    const engine = $("db-engine")?.value || "postgres";
    const host   = ($("db-host")?.value  || "localhost").trim();
    const port   = parseInt($("db-port")?.value) || +DB_PORTS[engine];
    const db     = ($("db-name")?.value  || "mi_base").trim();
    const user   = ($("db-user")?.value  || "usuario").trim();
    const pass   = ($("db-pass")?.value  || "").trim();
    return {
      ...base,
      connector: { type: engine, host, port, database: db, user, password: pass, ssl: false },
      tablas: S.tablas,
    };
  }

  if (S.sourceType === "api") {
    const apiUrl   = ($("api-base-url")?.value   || "https://api.ejemplo.com").trim().replace(/\/$/, "");
    const authType = $("api-auth-type")?.value   || "bearer";
    const token    = ($("api-token")?.value      || "").trim();
    return {
      ...base,
      connector: {
        type: "api",
        base_url: apiUrl,
        auth: authType === "none" ? { type: "none" } : { type: authType, token },
      },
      tablas: S.tablas,
    };
  }

  if (S.sourceType === "googlesheets") {
    const gsUrl  = ($("gs-url")?.value  || "").trim();
    const gsCred = ($("gs-cred")?.value || "credentials.json").trim();
    const spreadsheetId = _extractGSheetsId(gsUrl) || gsUrl;
    return {
      ...base,
      connector: { type: "google_sheets", spreadsheet_id: spreadsheetId, credentials_file: gsCred },
      tablas: S.tablas,
    };
  }

  return base;
}

function _extractGSheetsId(url) {
  const m = url.match(/\/spreadsheets\/d\/([a-zA-Z0-9_-]+)/);
  return m ? m[1] : null;
}

// ── Validación Paso 3 ─────────────────────────────────────────────────────────
function validateStep3() {
  const errs = [];
  const key  = ($("cfg-apikey")?.value  || "").trim();
  const tid  = ($("cfg-tenant")?.value  || "").trim();
  const sede = ($("cfg-sede")?.value    || "").trim();
  const intv = ($("cfg-interval")?.value|| "").trim();

  if (key.length < 20)
    errs.push("API Key muy corta — debe tener al menos 20 caracteres.");
  if (!tid || /\s/.test(tid))
    errs.push("Tenant ID no puede estar vacío ni contener espacios.");
  if (!/^\d+$/.test(sede) || parseInt(sede) < 1)
    errs.push("Sede ID debe ser un número entero positivo.");
  if (!/^\d+$/.test(intv) || parseInt(intv) < 1 || parseInt(intv) > 1440)
    errs.push("Intervalo debe estar entre 1 y 1440 minutos.");

  if (S.sourceType === "file") {
    const serverUrl = ($("cfg-url")?.value  || "").trim();
    const path      = ($("cfg-path")?.value || "").trim();
    if (!serverUrl.match(/^https?:\/\/.+/)) errs.push("URL del servidor inválida (debe comenzar con https://).");
    if (!path) errs.push("La ruta del archivo en la PC del cliente es obligatoria.");
  } else if (S.sourceType === "db") {
    if (!$("db-host")?.value?.trim()) errs.push("Host de la base de datos es obligatorio.");
    if (!$("db-name")?.value?.trim()) errs.push("Nombre de la base de datos es obligatorio.");
    if (!$("db-user")?.value?.trim()) errs.push("Usuario de la base de datos es obligatorio.");
  } else if (S.sourceType === "api") {
    const apiUrl = $("api-base-url")?.value?.trim() || "";
    if (!apiUrl.match(/^https?:\/\/.+/)) errs.push("URL de la API inválida (debe comenzar con https://).");
  } else if (S.sourceType === "googlesheets") {
    if (!$("gs-url")?.value?.trim())  errs.push("URL de Google Sheets es obligatoria.");
    if (!$("gs-cred")?.value?.trim()) errs.push("Ruta del archivo de credenciales es obligatoria.");
  }

  const errDiv = $("wz-error-3");
  if (errDiv) {
    errDiv.textContent = errs[0] || "";
    errDiv.style.display = errs.length ? "block" : "none";
  }

  const dlBtn = $("btn-download");
  if (dlBtn) dlBtn.disabled = errs.length > 0;

  return errs.length === 0;
}

function downloadConfig() {
  const blob = new Blob([JSON.stringify(buildConfig(), null, 2)], { type: "application/json" });
  const a = el("a");
  a.href = URL.createObjectURL(blob);
  a.download = "config.json";
  a.click();
  URL.revokeObjectURL(a.href);
}

// ── Init ──────────────────────────────────────────────────────────────────────
function initWizard() {
  initStep1();

  // Paso 2 → Paso 3
  $("btn-next-2").addEventListener("click", () => {
    if (!validateMapping()) return;
    commitCurrentTable();
    renderStep3();
    setStep(3);
  });

  // Paso 2 ← Paso 1
  $("btn-back-2").addEventListener("click", () => {
    setError("");
    setStep(1);
  });

  // Paso 3 ← Paso 2 (volver a editar)
  $("btn-back-3").addEventListener("click", () => setStep(2));

  // Agregar otra tabla → volver a Paso 2 con mapeo limpio
  $("btn-add-tabla").addEventListener("click", () => {
    S.mapping = {};
    renderStep2();
    setStep(2);
  });

  // Descargar
  $("btn-download").addEventListener("click", () => {
    if (validateStep3()) downloadConfig();
  });

  // Live preview en paso 3 (event delegation sobre el form)
  $("wz-config-form")?.addEventListener("input", () => {
    validateStep3();
    refreshPreview();
  });
}

initWizard();
