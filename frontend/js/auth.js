/* ── Autenticación, token JWT y guard de sesión ───────────────────────────── */

// Token se almacena en httpOnly cookie (no accessible desde JS por seguridad)
// Estos datos públicos se guardan en localStorage
export const _tenant      = localStorage.getItem("distribot_tenant");
export const _username    = localStorage.getItem("distribot_username");
export const _tenantNombre =
  localStorage.getItem("distribot_tenant_nombre") || _tenant;
export const TENANT_ID = _tenant;

// Referencia al fetch nativo antes de interceptarlo
const _rawFetch = window.fetch.bind(window);
export { _rawFetch };

// SEC-04 fix: token está en httpOnly cookie, no en localStorage
// Mantener en memory solo para decode rápido si es necesario
let _tokenCache = null;

export function getToken() {
  // El token no es accesible desde JS (está en httpOnly cookie)
  // Retornar null para indicar que se debe usar cookie automática
  return null;
}

export function getHeaders() {
  return {
    "Content-Type":  "application/json",
    "x-tenant-id":   localStorage.getItem("distribot_tenant"),
    // NO enviar Authorization header — la cookie httpOnly se envía automáticamente
  };
}

export async function logout() {
  try {
    // POST a /logout para limpiar la cookie en el servidor
    await _rawFetch("/auth/logout", {
      method: "POST",
      credentials: "include",
    });
  } catch (e) {
    console.error("Error al logout:", e);
  }

  // Limpiar datos públicos del localStorage
  localStorage.removeItem("distribot_tenant");
  localStorage.removeItem("distribot_username");
  localStorage.removeItem("distribot_tenant_nombre");
  localStorage.removeItem("distribot_panel_url");

  window.location.href = "/login";
}

// ── apiFetch: versión explícita para tests y nuevos módulos ──────────────────
// Preferir esta función sobre fetch() directo en código nuevo.
export async function apiFetch(url, options = {}) {
  const urlStr = url.toString();
  if (urlStr.startsWith("/api") || urlStr.startsWith("/auth")) {
    options = { ...options, credentials: "include" };
  }
  const res = await _rawFetch(url, options);
  if (urlStr.startsWith("/api")) {
    if (res.status === 401) {
      logout();
    } else if (res.status === 403) {
      const clone = res.clone();
      try {
        const body = await clone.json();
        if (body?.detail?.includes?.("suspendida")) {
          alert("Tu cuenta ha sido suspendida. Contacta con soporte.");
          logout();
        }
      } catch { /* body no parseable */ }
    }
  }
  return res;
}

// ── Interceptor global 401 / 403 (mantener para backward compat) ─────────────
window.fetch = apiFetch;

// ── Utilidades JWT ────────────────────────────────────────────────────────
export function decodeJwtPayload(token) {
  if (!token) return {};
  try {
    const b64 = token.split(".")[1].replace(/-/g, "+").replace(/_/g, "/");
    return JSON.parse(atob(b64));
  } catch { return {}; }
}

export function getPlan() {
  // SEC-04: Plan se obtiene del token guardado en memory durante login
  // Si no está disponible (página recargada), llamar al backend.
  // Ante la duda cae al plan de entrada: el backend valida igual, así que lo
  // peor que pasa es esconder una feature que sí estaba contratada.
  try {
    return _tokenCache?.plan || "starter";
  } catch { return "starter"; }
}

export function applyRoleUI(token) {
  // SEC-04: Aplicar UI basada en el rol del usuario
  const payload = decodeJwtPayload(token);
  const isAdmin = payload.rol === "admin";
  document.querySelectorAll(".admin-only").forEach(el => {
    el.style.display = isAdmin ? "" : "none";
  });
}

// Guardar token decodificado en memory después del login (sin localStorage)
export function _setTokenCache(token) {
  _tokenCache = decodeJwtPayload(token);
}

// ── Auto-refresh del token ────────────────────────────────────────────────
// SEC-04: El token ahora está en una httpOnly cookie (no accessible desde JS)
// El servidor maneja la renovación de la cookie automáticamente.
export async function scheduleTokenRefresh() {
  // No-op: el servidor maneja la renovación de la cookie automáticamente
  // via max_age en set_cookie()
}

// ── Guard: redirige a login si no hay sesión ──────────────────────────────
export function guardAuth() {
  // SEC-04: Token está en httpOnly cookie (no accessible desde JS)
  // Solo verificar que hay datos públicos de sesión en localStorage
  if (!localStorage.getItem("distribot_tenant")) {
    window.location.href = "/login";
  }
}
