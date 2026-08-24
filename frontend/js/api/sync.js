/* ── Endpoint de sincronización del agente ────────────────────────────────── */
import { apiGet } from "./client.js";

export async function fetchAgentStatus() {
  const res = await apiGet("/sync/status");
  if (!res.ok) throw new Error("Sync status no disponible");
  return res.json();
}
