/* ── Endpoints del chatbot ────────────────────────────────────────────────── */
import { apiPost, apiGet } from "./client.js";

export async function sendMessage(messages) {
  let res;
  try {
    res = await apiPost("/chat", { messages });
  } catch {
    throw new Error("Sin conexión con el servidor. Verifica tu internet e intenta de nuevo.");
  }
  let data;
  try {
    data = await res.json();
  } catch {
    // El servidor devolvió HTML (error 502/503 de Render u otro proxy)
    throw new Error(`El servicio está iniciando (código ${res.status}). Espera unos segundos e intenta de nuevo.`);
  }
  if (!res.ok) {
    throw new Error(data?.detail || "Error del servicio de IA.");
  }
  return data;
}

export async function fetchHistory(limit) {
  const res = await apiGet(`/chat/history?limit=${limit}`);
  return res.json();
}
