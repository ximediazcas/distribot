/* ── Renderers: Páginas de Negocio ─────────────────────────────────────────
   Re-exporta desde business/ (cada módulo tiene su propio dominio).
──────────────────────────────────────────────────────────────────────────── */

export { renderPaginaPedidos }                              from "./business/pedidos.js";
export { renderPaginaClientes }                             from "./business/clientes.js";
export { renderPaginaFacturas }                             from "./business/facturas.js";
export { renderPaginaPagos }                                from "./business/pagos.js";
export { renderPaginaOrdenesCompra }                        from "./business/ordenes-compra.js";
export { renderPaginaProveedores }                          from "./business/proveedores.js";
export { renderPaginaProductosDisponibles, renderPaginaStock } from "./business/productos.js";
