/* ── Endpoints de stock e inventario ──────────────────────────────────────── */
import { apiGet, buildQS } from "./client.js";

export async function fetchResumen(sedeId) {
  const qs  = buildQS(sedeId != null ? { sede_id: sedeId } : {});
  const res = await apiGet(`/stock/resumen${qs}`);
  return res.json();
}

export async function fetchStock(sedeId) {
  const qs  = buildQS(sedeId != null ? { sede_id: sedeId } : {});
  const res = await apiGet(`/stock${qs}`);
  return res.json();
}

export async function fetchSedes() {
  const res = await apiGet("/sedes");
  if (!res.ok) return [];
  return res.json();
}

export async function fetchPrecioHistorial(productoId) {
  const res = await apiGet(`/stock/${productoId}/precio-historial`);
  if (!res.ok) return [];
  return res.json();
}
