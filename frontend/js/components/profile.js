/* ── Panel lateral de perfil de usuario ──────────────────────────────────── */
import { getHeaders, logout, _rawFetch, _username, _tenantNombre } from "../auth.js";
import { escapeHtml } from "../utils/string-utils.js";

export function renderUserInfo() {
  const header = document.getElementById("topbar");
  if (header) {
    const el      = document.createElement("button");
    el.className  = "topbar-user-btn";
    el.onclick    = openProfile;
    el.innerHTML  =
      `<span>${escapeHtml(_username)}</span><span class="topbar-user-caret">▾</span>`;
    header.appendChild(el);
  }
  const nameEl = document.getElementById("sidebarTenantName");
  const idEl   = document.getElementById("sidebarTenantId");
  if (nameEl) nameEl.textContent = _tenantNombre;
  if (idEl)   idEl.textContent   = _username;
}

export function initProfile() {
  document.getElementById("profileOverlay").addEventListener("click", closeProfile);
  document.getElementById("profileClose").addEventListener("click", closeProfile);
  document.getElementById("prof-btn-save").addEventListener("click", changePassword);
  document.getElementById("prof-btn-logout").addEventListener("click", logout);
}

export function openProfile() {
  document.getElementById("profile-panel").classList.add("open");
  _loadProfileInfo();
}

export function closeProfile() {
  document.getElementById("profile-panel").classList.remove("open");
  ["prof-pass-actual", "prof-pass-nueva", "prof-pass-confirm"].forEach(id => {
    document.getElementById(id).value = "";
  });
  const msg = document.getElementById("prof-msg");
  msg.textContent = "";
  msg.className   = "error-box";
}

async function _loadProfileInfo() {
  document.getElementById("prof-username").textContent = _username;
  document.getElementById("prof-empresa").textContent  = _tenantNombre;
  document.getElementById("prof-nombre").textContent   = "—";
  document.getElementById("prof-last-login").textContent = "—";

  try {
    const res = await _rawFetch("/auth/me", { headers: getHeaders() });
    if (!res.ok) return;
    const d = await res.json();
    document.getElementById("prof-nombre").textContent = d.nombre || "—";
    document.getElementById("prof-empresa").textContent =
      d.tenant_nombre || _tenantNombre;
    if (d.last_login) {
      document.getElementById("prof-last-login").textContent =
        new Date(d.last_login).toLocaleString("es-PE", {
          dateStyle: "short",
          timeStyle: "short",
        });
    }
  } catch { /* silent — datos de localStorage son suficientes */ }
}

async function changePassword() {
  const actual  = document.getElementById("prof-pass-actual").value;
  const nueva   = document.getElementById("prof-pass-nueva").value;
  const confirm = document.getElementById("prof-pass-confirm").value;
  const msg     = document.getElementById("prof-msg");
  const btn     = document.getElementById("prof-btn-save");

  msg.textContent = "";
  msg.className   = "error-box";

  if (!actual || !nueva || !confirm) {
    msg.textContent = "Completa todos los campos";
    msg.classList.add("show");
    return;
  }
  if (nueva !== confirm) {
    msg.textContent = "Las contraseñas no coinciden";
    msg.classList.add("show");
    return;
  }

  btn.disabled    = true;
  btn.textContent = "Guardando...";
  try {
    const res = await _rawFetch("/auth/change-password", {
      method:  "POST",
      headers: getHeaders(),
      body:    JSON.stringify({
        current_password: actual,
        new_password:     nueva,
        confirm_password: confirm,
      }),
    });
    const data = await res.json();
    if (!res.ok) {
      msg.textContent = data.detail || "Error al cambiar contraseña";
      msg.classList.add("show");
    } else {
      msg.textContent   = "✓ Contraseña actualizada";
      msg.style.color   = "var(--green)";
      msg.classList.add("show");
      ["prof-pass-actual", "prof-pass-nueva", "prof-pass-confirm"].forEach(id => {
        document.getElementById(id).value = "";
      });
      setTimeout(() => { msg.classList.remove("show"); msg.style.color = ""; }, 3000);
    }
  } catch {
    msg.textContent = "Error de conexión";
    msg.classList.add("show");
  } finally {
    btn.disabled    = false;
    btn.textContent = "Guardar contraseña";
  }
}
