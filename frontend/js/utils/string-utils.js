/* ── Utilidades de escape para prevenir XSS ────────────────────────────────── */

/**
 * Escapa caracteres HTML especiales para prevenir inyección XSS.
 * Uso:
 * - Si renderizas texto puro en el DOM, usa `elem.textContent = valor` (preferido).
 * - Si necesitas interpolar strings en `innerHTML`, usa `escapeHtml(valor)`.
 * - Números, booleanos y valores enum controlados por el backend NO requieren escape.
 *
 * Importar desde: frontend/js/utils/string-utils.js
 * (utils.js reexporta como `escHtml` para compatibilidad)
 */
export function escapeHtml(str) {
  if (typeof str !== "string") return String(str ?? "");
  return str
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}
