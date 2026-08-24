/* ── Endpoints de movimientos (entradas / salidas) ────────────────────────── */
import { apiGet, apiPost, buildQS } from "./client.js";

// ── GETs ──────────────────────────────────────────────────────────────────

export async function fetchEntradas(sedeId, params = {}) {
  if (sedeId != null) params.sede_id = sedeId;
  const qs  = buildQS(params);
  const res = await apiGet(`/movimientos/entradas${qs}`);
  return res.json();
}

export async function fetchSalidas(sedeId, params = {}) {
  if (sedeId != null) params.sede_id = sedeId;
  const qs  = buildQS(params);
  const res = await apiGet(`/movimientos/salidas${qs}`);
  return res.json();
}

// ── POSTs ─────────────────────────────────────────────────────────────────

export async function crearEntrada(body) {
  const res = await apiPost(`/movimientos/entradas`, body);
  return res.json();
}

export async function crearSalida(body) {
  const res = await apiPost(`/movimientos/salidas`, body);
  return res.json();
}

// ── Dropdowns ─────────────────────────────────────────────────────────────

export async function fetchProductos() {
  const res = await apiGet(`/productos`);
  return res.json();
}

export async function fetchProveedores() {
  const res = await apiGet(`/proveedores`);
  return res.json();
}

export async function fetchSedes() {
  const res = await apiGet(`/sedes`);
  return res.json();
}

// ── Transferencias ────────────────────────────────────────────────────────

export async function crearTransferencia(body) {
  const res = await apiPost(`/movimientos/transferencias`, body);
  return res.json();
}
