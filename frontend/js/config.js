/* ── Constantes globales de la aplicación ─────────────────────────────────── */
// En builds Vite, usar variables de entorno (VITE_*). En vanilla sin build,
// import.meta.env es undefined — los ?? proporcionan los defaults de producción.

export const API_BASE = import.meta.env?.VITE_API_BASE ?? "/api";

// "Plan Pro" no existe en el catálogo: los planes son Starter, Comercial,
// Professional y Empresarial. El mensaje queda genérico para no volver a
// quedarse obsoleto cada vez que se reempaqueta la grilla.
export const UPGRADE_URL =
  import.meta.env?.VITE_UPGRADE_URL ??
  "https://wa.me/51999999999?text=Hola%2C%20quiero%20mejorar%20mi%20plan%20de%20DistriBot";
