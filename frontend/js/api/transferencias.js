import { apiGet, apiPost, buildQS } from "./client.js";

export async function fetchTransferencias(sedeId, params = {}) {
  if (sedeId != null) params.sede_id = sedeId;
  const res = await apiGet(`/transferencias${buildQS(params)}`);
  return res.json();
}

export async function crearTransferencia(body) {
  const res = await apiPost("/transferencias", body);
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || `Error ${res.status}`);
  }
  return res.json();
}
