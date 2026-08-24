/* ── Cards KPI del topbar ─────────────────────────────────────────────────── */
import { DATA } from "../state.js";

export function showLoadingKPIs() {
  ["kpiStock", "kpiEntradas", "kpiSalidas", "kpiAlertas"].forEach(id => {
    document.getElementById(id).textContent = "…";
  });
}

export function renderKPIs() {
  const { stock_total, entradas_hoy, salidas_hoy, alertas_stock } = DATA.resumen;
  document.getElementById("kpiStock").textContent    = stock_total?.toLocaleString()    ?? "—";
  document.getElementById("kpiEntradas").textContent = entradas_hoy?.toLocaleString()   ?? "—";
  document.getElementById("kpiSalidas").textContent  = salidas_hoy?.toLocaleString()    ?? "—";
  document.getElementById("kpiAlertas").textContent  = alertas_stock?.toLocaleString()  ?? "—";
}
