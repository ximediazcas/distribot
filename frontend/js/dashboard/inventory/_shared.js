/* ── Helpers compartidos por módulos de inventory/ ─────────────────────────── */

/**
 * Genera una barra de filtros compacta para páginas de inventario.
 * Distinta de filterBar() en shared.js — usa clases inv-filter-* específicas.
 * @param {Array<{type:"search"|"date"|"select", id:string, placeholder?:string, label?:string, value?:string, options?:(string|{id:*,nombre:string})[]}>} filters
 */
export function invFilterBar(filters) {
  const inputs = filters.map(f => {
    if (f.type === "search")
      return `<input type="search" class="inv-filter-input" id="${f.id}" placeholder="${f.placeholder || "Buscar…"}">`;
    if (f.type === "date")
      return `<label class="inv-filter-label">${f.label || "Fecha"}: <input type="date" class="inv-filter-input inv-filter-date" id="${f.id}"${f.value ? ` value="${f.value}"` : ""}></label>`;
    if (f.type === "select") {
      const optionsHtml = (f.options || []).map(o => {
        if (typeof o === "object" && o.id !== undefined)
          return `<option value="${o.id}">${o.nombre}</option>`;
        return `<option value="${o}">${o}</option>`;
      }).join("");
      return `<select class="inv-filter-input inv-filter-select" id="${f.id}"><option value="">— ${f.label || "Todos"} —</option>${optionsHtml}</select>`;
    }
    return "";
  }).join("");
  return `<div class="inv-filter-bar">${inputs}</div>`;
}
