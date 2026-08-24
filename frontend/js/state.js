/* ── Estado centralizado de la aplicación ─────────────────────────────────── */

export const DATA = { resumen: {}, stock: [], entradas: [], salidas: [], sedes: [], transferencias: null, lotes: [] };

let _sedeId = null;
export function getSedeId() { return _sedeId; }
export function setSedeId(id) { _sedeId = id; }
