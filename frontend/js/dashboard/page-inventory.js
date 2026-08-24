/* ── Renderers: Inventario ──────────────────────────────────────────────────
   Re-exporta desde inventory/ (cada módulo tiene su propio dominio).
──────────────────────────────────────────────────────────────────────────── */

export { renderInventarioStock }         from "./inventory/stock.js";
export { renderMovimientos }             from "./inventory/movimientos.js";
export { renderInventarioEntradas }      from "./inventory/entradas.js";
export { renderInventarioSalidas }       from "./inventory/salidas.js";
export { renderInventarioTransferencias } from "./inventory/transferencias.js";
export { renderInventarioLotes }         from "./inventory/lotes.js";
export { renderInventarioReportes }      from "./inventory/reportes.js";
export { renderInventarioHistorial }     from "./inventory/historial.js";
