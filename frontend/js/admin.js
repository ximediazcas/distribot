// DistriBot — Admin JS

// ─── Helpers ───────────────────────────────────────────────────────────────
function escapeHtml(str) {
  if (typeof str !== "string") return String(str ?? "");
  return str.replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;");
}

// ─── Helpers UI ───────────────────────────────────────────────────────────────
/** Campo de contraseña con toggle ver/ocultar */
function _pwField(id, label = "Contraseña", placeholder = "mínimo 8 caracteres") {
  const tid = `${id}_toggle`;
  return `
    <div class="field">
      <label>${label}</label>
      <div style="position:relative;display:flex;align-items:center">
        <input type="password" id="${id}" placeholder="${placeholder}"
               style="flex:1;padding-right:56px" />
        <button type="button" id="${tid}"
                onclick="(function(){var i=document.getElementById('${id}');var b=document.getElementById('${tid}');i.type=i.type==='password'?'text':'password';b.textContent=i.type==='password'?'Ver':'Ocultar';})()"
                style="position:absolute;right:8px;background:none;border:1px solid var(--border);border-radius:4px;cursor:pointer;color:var(--text-muted);font-size:11px;padding:2px 6px;white-space:nowrap">
          Ver
        </button>
      </div>
    </div>`;
}

// ─── Estado ───────────────────────────────────────────────────────────────────
// SEC-04: Token admin ahora en httpOnly cookie (no en localStorage)
let _token       = "";  // No usado, pero dejarlo por compatibilidad
let _selectedId  = "";
let _tenants     = [];
let _modalAction = null;

// ─── Bootstrap ────────────────────────────────────────────────────────────────
// SEC-04: Verificar si hay sesión admin (intentando cargar tenants)
checkAdminAuth();

// ─── Auth ─────────────────────────────────────────────────────────────────────
document.getElementById("btn-adm-login").addEventListener("click", doLogin);
document.getElementById("adm-pass").addEventListener("keydown", e => {
  if (e.key === "Enter") doLogin();
});

// SEC-04: Verificar si hay sesión admin activa
async function checkAdminAuth() {
  try {
    await apiGet("/admin/tenants");
    showDashboard();
  } catch (e) {
    // No hay sesión, mostrar login
  }
}

async function doLogin() {
  const u = document.getElementById("adm-user").value.trim();
  const p = document.getElementById("adm-pass").value;
  const errEl = document.getElementById("login-error");
  errEl.style.display = "none";
  const btn = document.getElementById("btn-adm-login");
  btn.disabled = true;
  btn.textContent = "Ingresando...";

  try {
    // SEC-04: credentials: 'include' para recibir la cookie httpOnly
    const resp = await fetch("/admin/login", {
      method:      "POST",
      headers:     { "Content-Type": "application/json" },
      credentials: "include",
      body:        JSON.stringify({ username: u, password: p }),
    });
    const data = await resp.json();
    if (!resp.ok) {
      throw new Error(data.detail || "Credenciales incorrectas");
    }
    // La cookie se establece automáticamente, no necesitamos guardar nada
    _token = "";  // No usado
    showDashboard();
  } catch (e) {
    errEl.textContent = e.message || "Credenciales incorrectas";
    errEl.style.display = "block";
  } finally {
    btn.disabled = false;
    btn.textContent = "Ingresar";
  }
}

document.getElementById("btn-logout").addEventListener("click", async () => {
  try {
    // POST a /admin/logout para limpiar la cookie
    await fetch("/admin/logout", {
      method:      "POST",
      credentials: "include",
    });
  } catch (e) {
    console.error("Error al logout:", e);
  }
  _token = "";
  document.getElementById("dashboard-screen").style.display = "none";
  document.getElementById("login-screen").style.display = "flex";
});

function showDashboard() {
  document.getElementById("login-screen").style.display = "none";
  document.getElementById("dashboard-screen").style.display = "block";
  loadTenants();
}

// ─── Tenants ──────────────────────────────────────────────────────────────────
async function loadTenants() {
  const grid = document.getElementById("tenant-grid");
  grid.innerHTML = `<div style="color:var(--text-muted);font-size:12px;padding:16px"><span class="spinner"></span>Cargando...</div>`;

  try {
    _tenants = await apiGet("/admin/tenants");
    renderTenantGrid();
  } catch (e) {
    if (e.status === 401) { doLogout(); return; }
    grid.innerHTML = `<div style="color:var(--red);font-size:12px;padding:16px">Error: ${escapeHtml(e.message)}</div>`;
  }
}

function renderTenantGrid() {
  const grid = document.getElementById("tenant-grid");
  if (!_tenants.length) {
    grid.innerHTML = `<div style="color:var(--text-muted);font-size:12px;padding:16px">Sin tenants. Crea uno.</div>`;
    return;
  }
  grid.innerHTML = _tenants.map(t => {
    const syncAgo   = t.last_sync ? timeAgo(t.last_sync) : null;
    const dotClass  = !syncAgo ? "dot-red" : syncAgo.minutes < 30 ? "dot-green" : syncAgo.minutes < 120 ? "dot-yellow" : "dot-red";
    const syncLabel = !syncAgo ? "Sin sync" : `Hace ${syncAgo.label}`;
    const selected  = t.id === _selectedId ? " selected" : "";
    return `
    <div class="tenant-card${selected}" onclick="selectTenant('${t.id}')">
      <div class="tenant-card-header">
        <div><div class="tenant-name">${escapeHtml(t.nombre)}</div><div class="tenant-id">${t.id}</div></div>
        <div>
          <span class="badge ${t.activo ? "badge-green" : "badge-red"}">${t.activo ? "activo" : "inactivo"}</span>
          <span class="badge badge-yellow" style="margin-left:4px">${t.plan}</span>
        </div>
      </div>
      <div class="tenant-stats">
        <span class="tenant-stat"><strong>${t.users_count}</strong> usuarios</span>
        <span class="tenant-stat"><strong>${t.keys_count}</strong> keys</span>
        <span class="tenant-stat"><span class="sync-dot ${dotClass}"></span>${syncLabel}</span>
      </div>
    </div>`;
  }).join("");
}

async function selectTenant(id) {
  _selectedId = id;
  renderTenantGrid();
  const detail = document.getElementById("tenant-detail");
  detail.style.display = "block";
  document.getElementById("detail-nombre").textContent = "Cargando...";
  document.getElementById("detail-id").textContent = id;

  try {
    const t = await apiGet(`/admin/tenants/${id}`);
    renderTenantDetail(t);
  } catch (e) {
    document.getElementById("detail-nombre").textContent = "Error al cargar";
  }
}

function renderTenantDetail(t) {
  document.getElementById("detail-nombre").textContent = t.nombre;
  document.getElementById("detail-id").textContent     = t.id;

  const btn = document.getElementById("btn-toggle-tenant");
  btn.textContent = t.activo ? "Desactivar" : "Activar";
  btn.onclick = () => doToggleTenant(t.id, t.activo);

  // Sync KPIs
  const kpis = document.getElementById("sync-kpis");
  kpis.innerHTML = [
    { label: "Stock",     val: t.sync.stock },
    { label: "Entradas",  val: t.sync.entradas },
    { label: "Salidas",   val: t.sync.salidas },
    { label: "Productos", val: t.sync.n_productos, isNum: true },
  ].map(k => {
    let val, dotClass = "";
    if (k.isNum) {
      val = k.val ?? 0;
    } else {
      const ago = k.val ? timeAgo(k.val) : null;
      val = ago ? `Hace ${ago.label}` : "Sin sync";
      dotClass = !ago ? "dot-red" : ago.minutes < 30 ? "dot-green" : ago.minutes < 120 ? "dot-yellow" : "dot-red";
    }
    return `<div class="sync-kpi">
      <div class="sync-kpi-label">${k.label}</div>
      <div class="sync-kpi-value">${dotClass ? `<span class="sync-dot ${dotClass}"></span>` : ""}${val}</div>
    </div>`;
  }).join("");

  // Usuarios
  const tbody = document.getElementById("users-tbody");
  tbody.innerHTML = t.users.length
    ? t.users.map(u => `
      <tr>
        <td>${escapeHtml(u.username)}</td>
        <td>${escapeHtml(u.nombre || "—")}</td>
        <td>${u.last_login ? formatTs(u.last_login) : "nunca"}</td>
        <td><span class="badge ${u.activo ? "badge-green" : "badge-red"}">${u.activo ? "activo" : "inactivo"}</span></td>
        <td style="display:flex;gap:6px">
          <button class="btn btn-sm btn-ghost" onclick="doToggleUser(${u.id}, '${t.id}')">${u.activo ? "Desactivar" : "Activar"}</button>
          <button class="btn btn-sm btn-ghost" onclick="doResetPassword(${u.id}, '${t.id}', '${u.username}')">Reset pwd</button>
        </td>
      </tr>`).join("")
    : `<tr><td colspan="5" style="color:var(--text-muted);text-align:center;padding:16px">Sin usuarios</td></tr>`;

  // API Keys
  const kbody = document.getElementById("keys-tbody");
  kbody.innerHTML = t.api_keys.length
    ? t.api_keys.map(k => {
        const ago      = k.last_used ? timeAgo(k.last_used) : null;
        const dotClass = !ago ? "dot-red" : ago.minutes < 30 ? "dot-green" : ago.minutes < 120 ? "dot-yellow" : "dot-red";
        const lastUsed = ago
          ? `<span class="sync-dot ${dotClass}"></span>Hace ${ago.label}`
          : `<span class="sync-dot dot-red"></span>Nunca`;
        return `
        <tr>
          <td>${escapeHtml(k.descripcion || "—")}</td>
          <td>${formatTs(k.created_at)}</td>
          <td>${lastUsed}</td>
          <td><span class="badge ${k.activa ? "badge-green" : "badge-red"}">${k.activa ? "activa" : "inactiva"}</span></td>
          <td>${k.activa ? `<button class="btn btn-sm btn-danger" onclick="doDeactivateKey(${k.id}, '${t.id}')">Revocar</button>` : ""}</td>
        </tr>`;
      }).join("")
    : `<tr><td colspan="5" style="color:var(--text-muted);text-align:center;padding:16px">Sin API keys</td></tr>`;

  document.getElementById("btn-new-user").onclick  = () => openNewUserModal(t.id);
  document.getElementById("btn-new-key").onclick   = () => openNewKeyModal(t.id);
  document.getElementById("btn-new-sede").onclick  = () => openNewSedeModal(t.id);
  document.getElementById("btn-new-proveedor").onclick = () => openNewProveedorModal(t.id);

  // Webhook URL
  const webhookInput  = document.getElementById('webhook-url-input');
  const webhookStatus = document.getElementById('webhook-status');
  if (webhookInput) {
    webhookInput.value = t.webhook_url || '';
    webhookStatus.textContent = '';
  }

  // Plan del tenant
  const planSelect  = document.getElementById('plan-select');
  const planStatus  = document.getElementById('plan-status');
  if (planSelect) {
    planSelect.value = t.plan || 'starter';
    planStatus.textContent = '';
  }

  // Referencia pública en la landing
  const ref         = t.referencia || {};
  const refPermite  = document.getElementById('ref-permite');
  const refPor      = document.getElementById('ref-por');
  const refCiudad   = document.getElementById('ref-ciudad');
  const refStatus   = document.getElementById('ref-status');
  if (refPermite) {
    refPermite.checked   = !!ref.permite;
    refPor.value         = ref.consentida_por || '';
    refCiudad.value      = ref.ciudad || '';
    // textContent, no innerHTML: consentida_por es texto libre que escribe el admin.
    refStatus.textContent = ref.consentida_at
      ? `Autorizada el ${formatTs(ref.consentida_at)}`
      : '';
    refStatus.style.color = 'var(--ink-mute)';
  }

  // Email de alertas por tenant
  const alertEmailInput  = document.getElementById('alert-email-input');
  const alertEmailStatus = document.getElementById('alert-email-status');
  if (alertEmailInput) {
    alertEmailInput.value = t.alert_email || '';
    alertEmailStatus.textContent = '';
  }

  // Estado del agente (heartbeat)
  loadAgentStatus(t.id);
  loadSedes(t.id);
  loadProveedores(t.id);
  loadCostosIA(t.id);
}

async function loadAgentStatus(tenantId) {
  try {
    const s = await apiGet(`/admin/tenants/${tenantId}/agent-status`);
    const kpis = document.getElementById("sync-kpis");
    const existing = document.getElementById("sync-kpi-agent");
    if (existing) existing.remove();
    const dotClass = s.agent_online ? "dot-green" : "dot-red";
    const label    = s.agent_online
      ? `ONLINE · ${s.last_heartbeat_ago}`
      : s.last_heartbeat_ago ? `OFFLINE · ${s.last_heartbeat_ago}` : "Sin conexión";
    const host = s.agent_hostname ? ` — ${s.agent_hostname}` : "";
    const err  = s.agent_last_error
      ? `<div style="font-size:10px;color:var(--red);margin-top:3px">${escapeHtml(s.agent_last_error)}</div>` : "";
    const kpi = document.createElement("div");
    kpi.className = "sync-kpi"; kpi.id = "sync-kpi-agent";
    kpi.innerHTML = `
      <div class="sync-kpi-label">Agente${host}</div>
      <div class="sync-kpi-value"><span class="sync-dot ${dotClass}"></span>${label}</div>
      ${err}`;
    kpis.prepend(kpi);
  } catch (_) {}
}

// ─── Acciones ─────────────────────────────────────────────────────────────────
async function doToggleTenant(id, activo) {
  try {
    await apiPatch(`/admin/tenants/${id}/toggle`, {});
    toast(`Tenant ${activo ? "desactivado" : "activado"}`);
    await loadTenants();
    selectTenant(id);
  } catch (e) { toast(e.message, true); }
}

async function doToggleUser(userId, tenantId) {
  try {
    await apiPatch(`/admin/tenants/${tenantId}/users/${userId}/toggle`, {});
    toast("Usuario actualizado");
    selectTenant(tenantId);
  } catch (e) { toast(e.message, true); }
}

async function doResetPassword(userId, tenantId, username) {
  openModal(`Resetear contraseña — ${escapeHtml(username)}`,
    _pwField("m-newpass", "Nueva contraseña") +
    _pwField("m-newpass2", "Confirmar contraseña", "repite la contraseña"), async () => {
    const p1 = document.getElementById("m-newpass").value;
    const p2 = document.getElementById("m-newpass2").value;
    if (!p1 || p1.length < 8) throw new Error("Mínimo 8 caracteres");
    if (p1 !== p2) throw new Error("Las contraseñas no coinciden");
    await apiPatch(`/admin/tenants/${tenantId}/users/${userId}/reset-password`, { new_password: p1 });
    toast(`Contraseña de ${username} actualizada`);
    closeModal();
  });
}

async function doDeactivateKey(keyId, tenantId) {
  try {
    await apiPatch(`/admin/tenants/${tenantId}/keys/${keyId}/deactivate`, {});
    toast("API key revocada");
    selectTenant(tenantId);
  } catch (e) { toast(e.message, true); }
}

// ─── Modales ──────────────────────────────────────────────────────────────────
document.getElementById("btn-new-tenant").addEventListener("click", () => {
  openModal("Nuevo cliente", `
    <div class="field"><label>ID (sin espacios, ej: distribuidora_lima)</label><input id="m-tid" placeholder="distribuidora_lima" /></div>
    <div class="field"><label>Nombre del negocio</label><input id="m-tnombre" placeholder="Distribuciones Lima SAC" /></div>
    <div class="field"><label>Plan</label>
      <select id="m-plan"><option value="starter">Starter</option><option value="comercial">Comercial</option><option value="professional">Professional</option><option value="empresarial">Empresarial</option></select>
    </div>
    <div style="border-top:1px solid var(--border);margin:16px 0 12px;"></div>
    <div style="font-size:10px;color:var(--text-muted);text-transform:uppercase;letter-spacing:1px;margin-bottom:10px">Usuario inicial del chatbot</div>
    <div class="field"><label>Username</label><input id="m-uname" placeholder="admin_lima" /></div>
    ${_pwField("m-upass")}
    <div style="border-top:1px solid var(--border);margin:16px 0 12px;"></div>
    <div style="font-size:10px;color:var(--text-muted);text-transform:uppercase;letter-spacing:1px;margin-bottom:10px">API Key del agente PC</div>
    <div class="field"><label>Descripción</label><input id="m-kdesc" placeholder="PC principal" /></div>
  `, async () => {
    const id       = document.getElementById("m-tid").value.trim();
    const nombre   = document.getElementById("m-tnombre").value.trim();
    const plan     = document.getElementById("m-plan").value;
    const username = document.getElementById("m-uname").value.trim();
    const password = document.getElementById("m-upass").value;
    const kdesc    = document.getElementById("m-kdesc").value.trim() || "PC principal";
    if (!id || !nombre) throw new Error("ID y nombre son obligatorios");

    // 1. Crear tenant
    await apiPost("/admin/tenants", { id, nombre, plan });

    // 2. Crear usuario si se proporcionó
    if (username && password) {
      await apiPost(`/admin/tenants/${id}/users`, { username, password, nombre });
    }

    // 3. Crear API key y mostrarla
    const keyRes = await apiPost(`/admin/tenants/${id}/keys`, { descripcion: kdesc });
    document.getElementById("key-reveal-value").textContent = keyRes.key;
    document.getElementById("key-reveal").style.display = "block";
    document.getElementById("modal-cancel").textContent = "Cerrar";
    document.getElementById("modal-cancel").onclick = () => { closeModal(); loadTenants(); };
    document.getElementById("modal-confirm").style.display = "none";
    toast("Cliente creado — copia la API key ahora");
    return false;
  });
});

function openNewUserModal(tenantId) {
  openModal("Nuevo usuario", `
    <div class="field"><label>Username</label><input id="m-uname" placeholder="jhony_dist" /></div>
    ${_pwField("m-upass")}
    <div class="field"><label>Nombre visible</label><input id="m-unombre" placeholder="Jhony Mamani" /></div>
  `, async () => {
    const username = document.getElementById("m-uname").value.trim();
    const password = document.getElementById("m-upass").value;
    const nombre   = document.getElementById("m-unombre").value.trim();
    if (!username || !password) throw new Error("Usuario y contraseña requeridos");
    await apiPost(`/admin/tenants/${tenantId}/users`, { username, password, nombre });
    toast("Usuario creado");
    closeModal();
    selectTenant(tenantId);
  });
}

function openNewKeyModal(tenantId) {
  openModal("Nueva API key", `
    <div class="field"><label>Descripción</label><input id="m-kdesc" placeholder="PC principal" /></div>
  `, async () => {
    const descripcion = document.getElementById("m-kdesc").value.trim();
    const res = await apiPost(`/admin/tenants/${tenantId}/keys`, { descripcion });
    document.getElementById("key-reveal-value").textContent = res.key;
    document.getElementById("key-reveal").style.display = "block";
    document.getElementById("modal-confirm").style.display = "none";
    document.getElementById("modal-cancel").textContent = "Cerrar";
    document.getElementById("modal-cancel").onclick = () => { closeModal(); selectTenant(tenantId); };
    toast("API key generada — cópiala ahora");
    return false;
  });
}

function openModal(title, bodyHtml, confirmFn) {
  document.getElementById("modal-title").textContent  = title;
  document.getElementById("modal-body").innerHTML     = bodyHtml;
  document.getElementById("key-reveal").style.display = "none";
  document.getElementById("modal-confirm").style.display = "inline-flex";
  document.getElementById("modal-cancel").textContent    = "Cancelar";
  document.getElementById("modal-cancel").onclick        = closeModal;
  document.getElementById("modal").style.display = "flex";
  _modalAction = confirmFn;
  document.getElementById("modal-confirm").onclick = async () => {
    try {
      const res = await _modalAction();
      if (res !== false) closeModal();
    } catch (e) { toast(e.message, true); }
  };
}

function closeModal() {
  document.getElementById("modal").style.display = "none";
  _modalAction = null;
}

// Cerrar modal solo si mousedown Y mouseup ocurrieron sobre el backdrop
// (evita cierre accidental al arrastrar texto dentro de un input)
let _backdropDown = false;
document.getElementById("modal").addEventListener("mousedown", e => {
  _backdropDown = e.target === document.getElementById("modal");
});
document.getElementById("modal").addEventListener("mouseup", e => {
  if (_backdropDown && e.target === document.getElementById("modal")) closeModal();
  _backdropDown = false;
});

// ─── Sedes ────────────────────────────────────────────────────────────────────
async function loadSedes(tenantId) {
  const tbody = document.getElementById("sedes-tbody");
  try {
    const sedes = await apiGet(`/admin/tenants/${tenantId}/sedes`);
    tbody.innerHTML = sedes.length
      ? sedes.map(s => `
        <tr>
          <td>${s.nombre}</td>
          <td>${s.direccion || "—"}</td>
          <td>${formatTs(s.created_at)}</td>
          <td><span class="badge ${s.activo ? "badge-green" : "badge-red"}">${s.activo ? "activa" : "inactiva"}</span></td>
          <td><button class="btn btn-sm btn-ghost" onclick="doToggleSede(${s.id},'${tenantId}')">${s.activo ? "Desactivar" : "Activar"}</button></td>
        </tr>`).join("")
      : `<tr><td colspan="5" style="color:var(--text-muted);text-align:center;padding:16px">Sin sedes</td></tr>`;
  } catch (e) {
    tbody.innerHTML = `<tr><td colspan="5" style="color:var(--red);padding:16px">${escapeHtml(e.message)}</td></tr>`;
  }
}

async function doToggleSede(sedeId, tenantId) {
  try {
    await apiPatch(`/admin/tenants/${tenantId}/sedes/${sedeId}/toggle`, {});
    toast("Sede actualizada");
    loadSedes(tenantId);
  } catch (e) { toast(e.message, true); }
}

function openNewSedeModal(tenantId) {
  openModal("Nueva sede", `
    <div class="field"><label>Nombre</label><input id="m-snombre" placeholder="Almacén Norte" /></div>
    <div class="field"><label>Dirección (opcional)</label><input id="m-sdir" placeholder="Av. Los Olivos 123" /></div>
  `, async () => {
    const nombre    = document.getElementById("m-snombre").value.trim();
    const direccion = document.getElementById("m-sdir").value.trim();
    if (!nombre) throw new Error("El nombre es obligatorio");
    await apiPost(`/admin/tenants/${tenantId}/sedes`, { nombre, direccion });
    toast("Sede creada");
    closeModal();
    loadSedes(tenantId);
  });
}

// ─── Proveedores ───────────────────────────────────────────────────────────────
async function loadProveedores(tenantId) {
  const tbody = document.getElementById("proveedores-tbody");
  try {
    const provs = await apiGet(`/admin/tenants/${tenantId}/proveedores`);
    tbody.innerHTML = provs.length
      ? provs.map(p => `
        <tr>
          <td>${p.nombre}</td>
          <td>${p.ruc || "—"}</td>
          <td>${p.contacto || "—"}</td>
          <td>${p.telefono || "—"}</td>
          <td><span class="badge ${p.activo ? "badge-green" : "badge-red"}">${p.activo ? "activo" : "inactivo"}</span></td>
          <td><button class="btn btn-sm btn-ghost" onclick="doToggleProveedor(${p.id},'${tenantId}')">${p.activo ? "Desactivar" : "Activar"}</button></td>
        </tr>`).join("")
      : `<tr><td colspan="6" style="color:var(--text-muted);text-align:center;padding:16px">Sin proveedores</td></tr>`;
  } catch (e) {
    tbody.innerHTML = `<tr><td colspan="6" style="color:var(--red);padding:16px">${escapeHtml(e.message)}</td></tr>`;
  }
}

async function doToggleProveedor(provId, tenantId) {
  try {
    await apiPatch(`/admin/tenants/${tenantId}/proveedores/${provId}/toggle`, {});
    toast("Proveedor actualizado");
    loadProveedores(tenantId);
  } catch (e) { toast(e.message, true); }
}

function openNewProveedorModal(tenantId) {
  openModal("Nuevo proveedor", `
    <div class="field"><label>Nombre</label><input id="m-pnombre" placeholder="Distribuciones ABC" /></div>
    <div class="field"><label>RUC</label><input id="m-pruc" placeholder="20123456789" /></div>
    <div class="field"><label>Contacto</label><input id="m-pcontacto" placeholder="Juan Pérez" /></div>
    <div class="field"><label>Teléfono</label><input id="m-ptel" placeholder="999 999 999" /></div>
    <div class="field"><label>Email</label><input type="email" id="m-pemail" placeholder="ventas@proveedor.com" /></div>
  `, async () => {
    const nombre   = document.getElementById("m-pnombre").value.trim();
    const ruc      = document.getElementById("m-pruc").value.trim();
    const contacto = document.getElementById("m-pcontacto").value.trim();
    const telefono = document.getElementById("m-ptel").value.trim();
    const email    = document.getElementById("m-pemail").value.trim();
    if (!nombre) throw new Error("El nombre es obligatorio");
    await apiPost(`/admin/tenants/${tenantId}/proveedores`, { nombre, ruc, contacto, telefono, email });
    toast("Proveedor creado");
    closeModal();
    loadProveedores(tenantId);
  });
}

// ─── Costos IA ────────────────────────────────────────────────────────────────
async function loadCostosIA(tenantId) {
  const kpisEl = document.getElementById("costos-kpis");
  const tbody  = document.getElementById("costos-tbody");
  try {
    const d = await apiGet(`/admin/tenants/${tenantId}/costos-ia`);
    kpisEl.innerHTML = `
      <div class="sync-kpi"><div class="sync-kpi-label">Mensajes totales</div><div class="sync-kpi-value">${d.total_messages.toLocaleString()}</div></div>
      <div class="sync-kpi"><div class="sync-kpi-label">Tokens entrada</div><div class="sync-kpi-value">${d.tokens_in_total.toLocaleString()}</div></div>
      <div class="sync-kpi"><div class="sync-kpi-label">Tokens salida</div><div class="sync-kpi-value">${d.tokens_out_total.toLocaleString()}</div></div>
      <div class="sync-kpi"><div class="sync-kpi-label">Tokens totales</div><div class="sync-kpi-value">${(d.tokens_in_total + d.tokens_out_total).toLocaleString()}</div></div>
    `;
    tbody.innerHTML = d.by_month.length
      ? d.by_month.map(r => `
        <tr>
          <td>${r.mes}</td>
          <td>${r.messages.toLocaleString()}</td>
          <td>${r.tokens_in.toLocaleString()}</td>
          <td>${r.tokens_out.toLocaleString()}</td>
          <td>${(r.tokens_in + r.tokens_out).toLocaleString()}</td>
        </tr>`).join("")
      : `<tr><td colspan="5" style="color:var(--text-muted);text-align:center;padding:16px">Sin mensajes registrados</td></tr>`;
  } catch (e) {
    if (kpisEl) kpisEl.innerHTML = "";
    if (tbody)  tbody.innerHTML  = `<tr><td colspan="5" style="color:var(--red);padding:16px">${escapeHtml(e.message)}</td></tr>`;
  }
}

// ─── Plan del tenant ──────────────────────────────────────────────────────────
async function savePlan() {
  const plan     = document.getElementById('plan-select').value;
  const statusEl = document.getElementById('plan-status');
  if (!_selectedId) {
    statusEl.textContent = 'Selecciona un tenant primero';
    statusEl.style.color = '#e74c3c';
    return;
  }
  try {
    await apiPatch(`/admin/tenants/${_selectedId}`, { plan });
    statusEl.textContent = `✓ Plan actualizado a "${plan}"`;
    statusEl.style.color = 'var(--ok)';
  } catch (e) {
    statusEl.textContent = `Error: ${e.message}`;
    statusEl.style.color = '#e74c3c';
  }
}

// ─── Referencia pública en la landing ─────────────────────────────────────────
async function saveReferencia() {
  const permite  = document.getElementById('ref-permite').checked;
  const por      = document.getElementById('ref-por').value.trim();
  const ciudad   = document.getElementById('ref-ciudad').value.trim();
  const statusEl = document.getElementById('ref-status');
  if (!_selectedId) {
    statusEl.textContent = 'Selecciona un tenant primero';
    statusEl.style.color = '#e74c3c';
    return;
  }
  // El backend rechaza igual; esto solo evita el viaje de ida y vuelta.
  if (permite && !por) {
    statusEl.textContent = 'Indica quién autorizó la referencia y dónde consta';
    statusEl.style.color = '#e74c3c';
    return;
  }
  try {
    await apiPatch(`/admin/tenants/${_selectedId}`, {
      permite_referencia: permite,
      referencia_consentida_por: por,
      ciudad,
    });
    statusEl.textContent = permite
      ? '✓ Referencia autorizada y registrada en el audit log'
      : '✓ Referencia revocada';
    statusEl.style.color = 'var(--ok)';
  } catch (e) {
    statusEl.textContent = `Error: ${e.message}`;
    statusEl.style.color = '#e74c3c';
  }
}

// ─── Webhook Alertas Stock ────────────────────────────────────────────────────
async function saveWebhookUrl() {
  const url      = document.getElementById('webhook-url-input').value.trim();
  const statusEl = document.getElementById('webhook-status');
  if (!_selectedId) {
    statusEl.textContent = 'Selecciona un tenant primero';
    statusEl.style.color = '#e74c3c';
    return;
  }
  try {
    await apiPatch(`/admin/tenants/${_selectedId}`, { webhook_url: url });
    statusEl.textContent = '✓ URL guardada';
    statusEl.style.color = 'var(--ok)';
  } catch (e) {
    statusEl.textContent = `Error: ${e.message}`;
    statusEl.style.color = '#e74c3c';
  }
}

async function clearWebhookUrl() {
  document.getElementById('webhook-url-input').value = '';
  await saveWebhookUrl();
}

// ─── Email Alertas Stock ──────────────────────────────────────────────────────
async function saveAlertEmail() {
  const email    = document.getElementById('alert-email-input').value.trim();
  const statusEl = document.getElementById('alert-email-status');
  if (!_selectedId) {
    statusEl.textContent = 'Selecciona un tenant primero';
    statusEl.style.color = '#e74c3c';
    return;
  }
  try {
    await apiPatch(`/admin/tenants/${_selectedId}`, { alert_email: email });
    statusEl.textContent = '✓ Email guardado';
    statusEl.style.color = 'var(--ok)';
  } catch (e) {
    statusEl.textContent = `Error: ${e.message}`;
    statusEl.style.color = '#e74c3c';
  }
}

async function clearAlertEmail() {
  document.getElementById('alert-email-input').value = '';
  await saveAlertEmail();
}

// ─── API helpers ──────────────────────────────────────────────────────────────
// SEC-04: Usar credentials: 'include' para enviar la cookie httpOnly automáticamente
async function apiGet(path) {
  const resp = await fetch(path, { credentials: "include" });
  const data = await resp.json();
  if (!resp.ok) { const err = new Error(data.detail || "Error"); err.status = resp.status; throw err; }
  return data;
}

async function apiPost(path, body, auth = true) {
  const headers = { "Content-Type": "application/json" };
  // SEC-04: No enviar Authorization header — cookie se envía automáticamente
  const resp = await fetch(path, {
    method:      "POST",
    headers,
    credentials: "include",
    body:        JSON.stringify(body),
  });
  const data = await resp.json();
  if (!resp.ok) { const err = new Error(data.detail || "Error"); err.status = resp.status; throw err; }
  return data;
}

async function apiPatch(path, body) {
  const resp = await fetch(path, {
    method:      "PATCH",
    headers:     { "Content-Type": "application/json" },
    credentials: "include",
    body:        JSON.stringify(body),
  });
  const data = await resp.json();
  if (!resp.ok) { const err = new Error(data.detail || "Error"); err.status = resp.status; throw err; }
  return data;
}

// ─── Utils ────────────────────────────────────────────────────────────────────
function timeAgo(isoStr) {
  const mins = Math.floor((Date.now() - new Date(isoStr).getTime()) / 60000);
  if (mins < 1)    return { minutes: 0,    label: "ahora" };
  if (mins < 60)   return { minutes: mins, label: `${mins}m` };
  if (mins < 1440) return { minutes: mins, label: `${Math.floor(mins / 60)}h ${mins % 60}m` };
  return { minutes: mins, label: `${Math.floor(mins / 1440)}d` };
}

function formatTs(isoStr) {
  if (!isoStr) return "—";
  const d = new Date(isoStr.endsWith("Z") ? isoStr : isoStr + "Z");
  const TZ = { timeZone: "America/Lima" };
  return `${d.toLocaleDateString("es-PE", TZ)} ${d.toLocaleTimeString("es-PE", { hour: "2-digit", minute: "2-digit", ...TZ })}`;
}

let _toastTimer;
function toast(msg, isError = false) {
  const el = document.getElementById("toast");
  el.textContent = msg;
  el.style.color = isError ? "var(--red)" : "var(--green)";
  el.classList.add("show");
  clearTimeout(_toastTimer);
  _toastTimer = setTimeout(() => el.classList.remove("show"), 3000);
}
