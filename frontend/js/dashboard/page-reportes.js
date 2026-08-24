/* ── Renderer: Reportes por Rol ─────────────────────────────────────────────
   Re-exporta desde reportes/ y expone el dispatcher renderReportesAgente.
──────────────────────────────────────────────────────────────────────────── */

import { getPanelConfig } from "./shared.js";
export { renderReportesVentas }                              from "./reportes/ventas.js";
export { renderReportesFinanzas }                            from "./reportes/finanzas.js";
export {
  renderReportesVentasPeriodo,
  renderReportesCostosMargenes,
  renderReportesComparativa,
} from "./reportes/gerencia.js";

// ── Dispatcher: elige renderer según rol del panel ────────────────────────
export async function renderReportesAgente(area) {
  switch (getPanelConfig()?.panel_type) {
    case "ventas":   return (await import("./reportes/ventas.js")).renderReportesVentas(area);
    case "finanzas": return (await import("./reportes/finanzas.js")).renderReportesFinanzas(area);
    case "gerencia": return (await import("./reportes/gerencia.js")).renderReportesVentasPeriodo(area);
    default:         // admin / fallback → inventario
      return (await import("./page-inventory.js")).renderInventarioReportes(area);
  }
}
