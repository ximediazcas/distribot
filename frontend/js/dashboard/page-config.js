/* ── Renderer: Configuración de Usuarios ────────────────────────────────────
   Solo accesible para rol admin. Gestión de usuarios: crear, activar/desactivar,
   cambiar rol y restablecer contraseña.
──────────────────────────────────────────────────────────────────────────── */

import { getToken, getHeaders } from "../auth.js";
import {
  showLoading, showError,
  table, extractError, escHtml,
} from "./shared.js";
import { createModal } from "./shared/modal.js";

export async function renderPaginaConfig(area) {
  const _ROLES = ["admin","ventas","finanzas","logistica","gerencia","operador"];
  const _ROL_COLORS = { admin:"var(--yellow)", ventas:"var(--blue)", finanzas:"var(--green)", logistica:"#f97316", gerencia:"#a855f7", operador:"var(--text-dim)" };

  const _fetch = async () => {
    const res = await fetch("/api/panels/config/users", { headers: getHeaders() });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    return (await res.json()).data;
  };

  const _render = async () => {
    showLoading(area, "Configuración");
    let d;
    try { d = await _fetch(); }
    catch(e) { showError(area, e.message); return; }

    const atLimit  = d.limit !== null && d.active_count >= d.limit;
    const limitTxt = d.limit !== null ? `${d.active_count} / ${d.limit}` : d.active_count;

    area.innerHTML = `
      <div class="page-inner-header">
        <span class="page-inner-title">Configuración — Usuarios</span>
        <div style="display:flex;gap:8px;align-items:center">
          <span style="font-size:11px;color:var(--text-muted)">
            Usuarios: ${limitTxt} · Plan: <strong>${escHtml(d.plan)}</strong>
          </span>
          <button id="cfg-btn-new" class="btn btn-primary btn-sm"
            ${atLimit ? "disabled title=\"Límite del plan alcanzado. Actualiza tu plan para agregar más.\"" : ""}>
            + Nuevo Usuario
          </button>
        </div>
      </div>
      ${atLimit ? `<div style="margin:0 20px;padding:8px 12px;background:var(--yellow-dim);border:1px solid var(--yellow);border-radius:8px;font-size:12px;color:var(--yellow)">⚠ Has alcanzado el límite de ${d.limit} usuarios del plan <strong>${escHtml(d.plan)}</strong>.</div>` : ""}
      <div style="padding:20px">
        <div id="cfg-table-wrap"></div>
      </div>`;

    const myPayload = _decodeJwt();
    const myId = myPayload?.user_id ?? myPayload?.sub;

    const rows = d.items.map(u => ({
      ...u,
      nombre_el: `<span style="font-weight:600">${escHtml(u.nombre)}</span><br><span class="mono" style="font-size:10px;color:var(--text-muted)">${escHtml(u.username)}</span>`,
      rol_el:    `<span style="color:${_ROL_COLORS[u.rol]||"var(--text-dim)"};font-size:11px;font-weight:700">${escHtml(u.rol)}</span>`,
      estado_el: u.activo
        ? `<span class="badge badge-green">Activo</span>`
        : `<span class="badge badge-red">Inactivo</span>`,
      acciones:  u.id == myId
        ? `<span style="font-size:10px;color:var(--text-muted)">(tú)</span>`
        : `<div style="display:flex;gap:5px">
            <button data-id="${u.id}" data-action="role" data-rol="${escHtml(u.rol)}" class="btn btn-sm btn-ghost">Rol</button>
            <button data-id="${u.id}" data-action="toggle" class="btn btn-sm ${u.activo ? "btn-danger" : "btn-ghost"}">${u.activo ? "Desactivar" : "Activar"}</button>
            <button data-id="${u.id}" data-action="reset-pw" class="btn btn-sm btn-ghost">Contraseña</button>
          </div>`,
    }));

    area.querySelector("#cfg-table-wrap").innerHTML = table([
      // raw: true — las celdas ya vienen con escHtml() aplicado sobre los datos de usuario
      { key: "nombre_el", label: "Usuario", raw: true },
      { key: "rol_el",    label: "Rol",     raw: true },
      { key: "estado_el", label: "Estado",  raw: true },
      { key: "acciones",  label: "",        raw: true },
    ], rows, "Sin usuarios registrados");

    area.querySelector("#cfg-btn-new")?.addEventListener("click", () => _cfgModalNew(_render));
    area.querySelector("#cfg-table-wrap").addEventListener("click", async e => {
      const btn = e.target.closest("[data-action]");
      if (!btn) return;
      const id  = parseInt(btn.dataset.id);
      const act = btn.dataset.action;
      if (act === "toggle")   { await _cfgToggle(id, _render); }
      if (act === "role")     { _cfgModalRole(id, btn.dataset.rol, _render); }
      if (act === "reset-pw") { _cfgModalResetPw(id, _render); }
    });
  };

  const _cfgModalNew = (onDone) => {
    const m = createModal(`
      <div style="max-width:400px">
        <h3 style="margin:0 0 16px;font-size:14px">Nuevo Usuario</h3>
        <div style="display:flex;flex-direction:column;gap:10px">
          <label style="font-size:12px;color:var(--text-muted)">Nombre completo
            <input id="cfg-n-nombre" type="text" placeholder="Juan García"
              style="width:100%;margin-top:4px;padding:7px;box-sizing:border-box;background:var(--surface2);border:1px solid var(--border);border-radius:6px;color:var(--text);font-size:12px">
          </label>
          <label style="font-size:12px;color:var(--text-muted)">Username *
            <input id="cfg-n-user" type="text" placeholder="jgarcia"
              style="width:100%;margin-top:4px;padding:7px;box-sizing:border-box;background:var(--surface2);border:1px solid var(--border);border-radius:6px;color:var(--text);font-size:12px">
          </label>
          <label style="font-size:12px;color:var(--text-muted)">Contraseña * (mín. 8 caracteres)
            <input id="cfg-n-pw" type="password" placeholder="••••••••"
              style="width:100%;margin-top:4px;padding:7px;box-sizing:border-box;background:var(--surface2);border:1px solid var(--border);border-radius:6px;color:var(--text);font-size:12px">
          </label>
          <label style="font-size:12px;color:var(--text-muted)">Rol
            <select id="cfg-n-rol" style="width:100%;margin-top:4px;padding:7px;box-sizing:border-box;background:var(--surface2);border:1px solid var(--border);border-radius:6px;color:var(--text);font-size:12px">
              ${_ROLES.map(r => `<option value="${r}">${r}</option>`).join("")}
            </select>
          </label>
        </div>
        <div id="cfg-n-err" style="color:var(--red);font-size:11px;margin-top:8px;display:none"></div>
        <div style="display:flex;gap:8px;justify-content:flex-end;margin-top:16px">
          <button id="cfg-n-cancel" class="btn btn-sm btn-ghost" type="button">Cancelar</button>
          <button id="cfg-n-save"   class="btn btn-sm btn-primary" type="button">Crear</button>
        </div>
      </div>`, { onClose: () => {} });
    m.querySelector("#cfg-n-cancel").addEventListener("click", () => m.remove());
    m.querySelector("#cfg-n-save").addEventListener("click", async () => {
      const errEl = m.querySelector("#cfg-n-err");
      errEl.style.display = "none";
      const username = m.querySelector("#cfg-n-user").value.trim();
      const password = m.querySelector("#cfg-n-pw").value;
      const nombre   = m.querySelector("#cfg-n-nombre").value.trim();
      const rol      = m.querySelector("#cfg-n-rol").value;
      if (!username || !password) { errEl.textContent = "Username y contraseña son obligatorios."; errEl.style.display = ""; return; }
      if (password.length < 8)    { errEl.textContent = "Contraseña mínimo 8 caracteres."; errEl.style.display = ""; return; }
      const btn = m.querySelector("#cfg-n-save");
      btn.disabled = true; btn.textContent = "Creando…";
      const res = await fetch("/api/panels/config/users", {
        method: "POST", headers: getHeaders(),
        body: JSON.stringify({ username, password, nombre, rol }),
      });
      const body = await res.json();
      if (!res.ok) { errEl.textContent = extractError(body); errEl.style.display = ""; btn.disabled = false; btn.textContent = "Crear"; return; }
      m.remove();
      onDone();
    });
  };

  const _cfgModalRole = (userId, currentRol, onDone) => {
    const m = createModal(`
      <div style="max-width:320px">
        <h3 style="margin:0 0 16px;font-size:14px">Cambiar Rol</h3>
        <select id="cfg-r-rol" style="width:100%;padding:8px;background:var(--surface2);border:1px solid var(--border);border-radius:6px;color:var(--text);font-size:13px">
          ${_ROLES.map(r => `<option value="${r}" ${r === currentRol ? "selected" : ""}>${r}</option>`).join("")}
        </select>
        <div id="cfg-r-err" style="color:var(--red);font-size:11px;margin-top:8px;display:none"></div>
        <div style="display:flex;gap:8px;justify-content:flex-end;margin-top:16px">
          <button id="cfg-r-cancel" class="btn btn-sm btn-ghost" type="button">Cancelar</button>
          <button id="cfg-r-save"   class="btn btn-sm btn-primary" type="button">Guardar</button>
        </div>
      </div>`, { onClose: () => {} });
    m.querySelector("#cfg-r-cancel").addEventListener("click", () => m.remove());
    m.querySelector("#cfg-r-save").addEventListener("click", async () => {
      const errEl = m.querySelector("#cfg-r-err");
      const rol   = m.querySelector("#cfg-r-rol").value;
      const btn   = m.querySelector("#cfg-r-save");
      btn.disabled = true; btn.textContent = "Guardando…";
      const res = await fetch(`/api/panels/config/users/${userId}/role`, {
        method: "PATCH", headers: getHeaders(),
        body: JSON.stringify({ rol }),
      });
      const body = await res.json();
      if (!res.ok) { errEl.textContent = extractError(body); errEl.style.display = ""; btn.disabled = false; btn.textContent = "Guardar"; return; }
      m.remove(); onDone();
    });
  };

  const _cfgToggle = async (userId, onDone) => {
    const res = await fetch(`/api/panels/config/users/${userId}/toggle`, { method: "PATCH", headers: getHeaders() });
    const body = await res.json();
    if (!res.ok) { alert(extractError(body)); return; }
    onDone();
  };

  const _cfgModalResetPw = (userId, onDone) => {
    const m = createModal(`
      <div style="max-width:320px">
        <h3 style="margin:0 0 16px;font-size:14px">Restablecer Contraseña</h3>
        <input id="cfg-pw-new" type="password" placeholder="Nueva contraseña (mín. 8 caracteres)"
          style="width:100%;padding:8px;background:var(--surface2);border:1px solid var(--border);border-radius:6px;color:var(--text);font-size:12px;box-sizing:border-box">
        <div id="cfg-pw-err" style="color:var(--red);font-size:11px;margin-top:8px;display:none"></div>
        <div style="display:flex;gap:8px;justify-content:flex-end;margin-top:16px">
          <button id="cfg-pw-cancel" class="btn btn-sm btn-ghost" type="button">Cancelar</button>
          <button id="cfg-pw-save"   class="btn btn-sm btn-primary" type="button">Guardar</button>
        </div>
      </div>`, { onClose: () => {} });
    m.querySelector("#cfg-pw-cancel").addEventListener("click", () => m.remove());
    m.querySelector("#cfg-pw-save").addEventListener("click", async () => {
      const errEl = m.querySelector("#cfg-pw-err");
      const pw    = m.querySelector("#cfg-pw-new").value;
      if (pw.length < 8) { errEl.textContent = "Mínimo 8 caracteres."; errEl.style.display = ""; return; }
      const btn = m.querySelector("#cfg-pw-save");
      btn.disabled = true; btn.textContent = "Guardando…";
      const res = await fetch(`/api/panels/config/users/${userId}/reset-password`, {
        method: "PATCH", headers: getHeaders(),
        body: JSON.stringify({ new_password: pw }),
      });
      const body = await res.json();
      if (!res.ok) { errEl.textContent = extractError(body); errEl.style.display = ""; btn.disabled = false; btn.textContent = "Guardar"; return; }
      m.remove(); onDone();
    });
  };

  // Decodifica el JWT para marcar la fila del usuario propio
  function _decodeJwt() {
    try {
      const token = getToken();
      if (!token) return null;
      return JSON.parse(atob(token.split(".")[1]));
    } catch { return null; }
  }

  await _render();
}
