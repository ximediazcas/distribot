// DistriBot — Login JS

let _pendingUser = "";
let _pendingPass = "";
let _passVisible = false;

// ── Password toggle ─────────────────────────────────────────────────────────
document.getElementById("btn-toggle-pass").addEventListener("click", () => {
  _passVisible = !_passVisible;
  document.getElementById("password").type = _passVisible ? "text" : "password";
  document.getElementById("eye-open").style.display   = _passVisible ? "none"  : "block";
  document.getElementById("eye-closed").style.display = _passVisible ? "block" : "none";
});

// ── Login flow ──────────────────────────────────────────────────────────────
async function login() {
  const username = document.getElementById("username").value.trim();
  const password = document.getElementById("password").value;
  const btn      = document.getElementById("btn-login");

  if (!username || !password) { showError("Completa todos los campos"); return; }

  hideAll();
  btn.disabled = true;
  btn.innerHTML = '<span class="spinner"></span>Ingresando...';

  try {
    const data = await postLogin(username, password, null);

    if (data.requires_tenant) {
      _pendingUser = username;
      _pendingPass = password;
      renderEmpresas(data.tenants);
      return;
    }

    saveAndRedirect(data);

  } catch (e) {
    if (e && e.status === 403) {
      showWarning(e.message);
    } else {
      showError(e.message || "No se pudo conectar al servidor");
    }
  } finally {
    btn.disabled = false;
    btn.innerHTML = "Ingresar";
  }
}

async function loginConTenant(tenantId) {
  const errEl = document.getElementById("error-empresa");
  errEl.classList.remove("show");

  try {
    const data = await postLogin(_pendingUser, _pendingPass, tenantId);
    saveAndRedirect(data);
  } catch (e) {
    errEl.textContent = e.message || "Error al ingresar";
    errEl.classList.add("show");
  }
}

async function postLogin(username, password, tenant_id) {
  const body = { username, password };
  if (tenant_id) body.tenant_id = tenant_id;

  const resp = await fetch("/auth/login", {
    method:      "POST",
    headers:     { "Content-Type": "application/json" },
    credentials: "include",  // SEC-04: Recibir y enviar cookies httpOnly
    body:        JSON.stringify(body),
  });

  const data = await resp.json();
  if (!resp.ok) {
    const err = new Error(data.detail || "Credenciales incorrectas");
    err.status = resp.status;
    throw err;
  }
  return data;
}

function _decodeJwtPayload(token) {
  try {
    const b64 = token.split(".")[1].replace(/-/g, "+").replace(/_/g, "/");
    return JSON.parse(atob(b64));
  } catch { return {}; }
}

function _panelUrl(rol) {
  return `/dashboard/${rol || "operador"}`;
}

function saveAndRedirect(data) {
  // SEC-04: Token está en httpOnly cookie, no en localStorage
  // Guardar solo datos públicos en localStorage
  localStorage.setItem("distribot_tenant",        data.tenant_id);
  localStorage.setItem("distribot_username",      data.username);
  localStorage.setItem("distribot_tenant_nombre", data.tenant_nombre || data.tenant_id);

  localStorage.setItem("distribot_panel_url", _panelUrl(data.rol || "operador"));

  _showBienvenida(data.username || data.tenant_nombre || data.tenant_id);
}

function _showBienvenida(nombre) {
  document.getElementById("step-credenciales").style.display = "none";
  document.getElementById("step-empresa").style.display      = "none";
  document.getElementById("bienvenida-nombre").textContent   = nombre;
  document.getElementById("step-bienvenida").style.display   = "block";
}

function renderEmpresas(tenants) {
  const list = document.getElementById("empresa-list");
  list.innerHTML = "";  // limpiar sin riesgo — no hay datos de usuario aquí

  tenants.forEach(t => {
    const initials = t.nombre.split(/\s+/).slice(0, 2).map(w => w[0] || "").join("").toUpperCase() || "?";

    const btn     = document.createElement("button");
    const avatar  = document.createElement("div");
    const name    = document.createElement("span");
    const arrow   = document.createElement("span");

    btn.className    = "btn-empresa";
    avatar.className = "btn-empresa-avatar";
    name.className   = "btn-empresa-name";
    arrow.className  = "btn-empresa-arrow";

    // textContent escapa automáticamente — ningún valor del servidor puede inyectar HTML/JS
    avatar.textContent = initials;
    name.textContent   = t.nombre;
    arrow.textContent  = "›";

    // El tenant_id queda en closure, nunca como atributo onclick
    btn.addEventListener("click", () => loginConTenant(t.id));

    btn.append(avatar, name, arrow);
    list.appendChild(btn);
  });

  document.getElementById("step-credenciales").style.display = "none";
  document.getElementById("step-empresa").style.display = "block";
}

// ── Error / Warning helpers ─────────────────────────────────────────────────
function showError(msg) {
  const el = document.getElementById("error-msg");
  el.textContent = msg;
  el.classList.add("show");
}

function showWarning(msg) {
  const el = document.getElementById("warning-msg");
  el.textContent = msg;
  el.classList.add("show");
}

function hideAll() {
  document.getElementById("error-msg").classList.remove("show");
  document.getElementById("warning-msg").classList.remove("show");
}

// ── Event listeners ─────────────────────────────────────────────────────────
document.getElementById("btn-login").addEventListener("click", login);

// Enter en contraseña → login
document.getElementById("password").addEventListener("keydown", e => {
  if (e.key === "Enter") login();
});

// Enter en usuario → saltar a contraseña
document.getElementById("username").addEventListener("keydown", e => {
  if (e.key === "Enter") document.getElementById("password").focus();
});

document.getElementById("btn-back").addEventListener("click", () => {
  document.getElementById("step-empresa").style.display = "none";
  document.getElementById("step-credenciales").style.display = "block";
  _pendingUser = "";
  _pendingPass = "";
});

document.getElementById("btn-ir-panel").addEventListener("click", () => {
  window.location.href = localStorage.getItem("distribot_panel_url") || "/dashboard/operador";
});

document.getElementById("btn-ir-wizard").addEventListener("click", () => {
  window.location.href = "/wizard";
});
