/* ── Cliente HTTP base con headers de autenticación ───────────────────────── */
import { getHeaders } from "../auth.js";
import { API_BASE }   from "../config.js";

export function buildQS(params = {}) {
  const clean = Object.fromEntries(
    Object.entries(params).filter(([, v]) => v != null && v !== "")
  );
  const s = new URLSearchParams(clean).toString();
  return s ? `?${s}` : "";
}

export async function apiGet(path) {
  return fetch(`${API_BASE}${path}`, { headers: getHeaders() });
}

export async function apiPost(path, body) {
  return fetch(`${API_BASE}${path}`, {
    method:  "POST",
    headers: getHeaders(),
    body:    JSON.stringify(body),
  });
}

export async function apiPatch(path, body) {
  return fetch(`${API_BASE}${path}`, {
    method:  "PATCH",
    headers: getHeaders(),
    body:    JSON.stringify(body),
  });
}

export async function apiPut(path, body) {
  return fetch(`${API_BASE}${path}`, {
    method:  "PUT",
    headers: getHeaders(),
    body:    JSON.stringify(body),
  });
}

export async function apiDelete(path) {
  return fetch(`${API_BASE}${path}`, {
    method:  "DELETE",
    headers: getHeaders(),
  });
}
