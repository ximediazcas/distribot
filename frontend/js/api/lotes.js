import { apiGet, apiPost, apiPatch, buildQS } from "./client.js";

export async function fetchLotes(sedeId, params = {}) {
  if (sedeId != null) params.sede_id = sedeId;
  const qs = buildQS(params);
  const res = await apiGet(`/lotes${qs}`);
  return res.json();
}

export async function fetchVencimientos(dias = 30, sedeId = null) {
  const params = { dias };
  if (sedeId != null) params.sede_id = sedeId;
  const qs = buildQS(params);
  const res = await apiGet(`/lotes/vencimientos${qs}`);
  return res.json();
}

export async function crearLote(body) {
  const res = await apiPost("/lotes", body);
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || `Error ${res.status}`);
  }
  return res.json();
}

export async function actualizarLote(id, body) {
  const res = await apiPatch(`/lotes/${id}`, body);
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || `Error ${res.status}`);
  }
  return res.json();
}
