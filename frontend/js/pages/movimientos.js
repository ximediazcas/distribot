/* ── Módulo Movimientos: Orquesta entradas y salidas ────────────────────── */
export { renderEntradasTable, showModalEntrada } from "./entradas.js";
export { renderSalidasTable, showModalSalida } from "./salidas.js";

/**
 * Inicializa los filtros de búsqueda para entradas y salidas.
 * @param {(params: object) => void} onFetchEntradas
 * @param {(params: object) => void} onFetchSalidas
 */
export function initMovimientosFilters(onFetchEntradas, onFetchSalidas) {
  ["entradaSearch", "entradaDesde", "entradaHasta"].forEach(id => {
    document.getElementById(id).addEventListener("input", () => {
      const p = {};
      const s = document.getElementById("entradaSearch").value;
      const d = document.getElementById("entradaDesde").value;
      const h = document.getElementById("entradaHasta").value;
      if (s) p.producto    = s;
      if (d) p.fecha_desde = d;
      if (h) p.fecha_hasta = h;
      onFetchEntradas(p);
    });
  });

  ["salidaSearch", "salidaDesde", "salidaHasta"].forEach(id => {
    document.getElementById(id).addEventListener("input", () => {
      const p = {};
      const s = document.getElementById("salidaSearch").value;
      const d = document.getElementById("salidaDesde").value;
      const h = document.getElementById("salidaHasta").value;
      if (s) p.producto    = s;
      if (d) p.fecha_desde = d;
      if (h) p.fecha_hasta = h;
      onFetchSalidas(p);
    });
  });
}
