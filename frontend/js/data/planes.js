/**
 * Catálogo de planes de DistriBot — fuente única de verdad del frontend.
 *
 * Antes de este archivo el precio de un plan vivía en cuatro dialectos que
 * nadie comparaba: la grilla de la landing, la tabla de terminos.html, los
 * slugs del gating de features (`basico`/`pro`/`empresarial`) y el difunto
 * landing.js. Así se publicó S/ 349 en Términos para un plan que cuesta
 * S/ 699. El gating ya habla estos cuatro slugs, así que el puente
 * `slugTecnico` que traducía a los tres niveles viejos desapareció.
 *
 * Regla: cualquier precio o límite que se muestre al cliente sale de aquí.
 * La landing lo escribe en HTML estático (un landing que pinta sus precios
 * con JS se queda en blanco ante cualquier error y se indexa peor), y
 * `tests/frontend/landing-planes.test.js` verifica que ese HTML y este
 * módulo digan lo mismo. Si cambias un precio aquí y no allá, el CI falla.
 *
 * TODOS los precios están en Soles (S/) e INCLUYEN el IGV del 18%.
 */

/** Límite sin tope. Se compara con `===`, se imprime con `formatCantidad`. */
export const ILIMITADO = Infinity;

/**
 * Separador de miles fijo (1299 → "1,299").
 * No usa `toLocaleString`: el resultado depende del ICU disponible en el
 * runtime y este string tiene que ser idéntico al del HTML, siempre.
 */
export function formatNumero(n) {
  return String(n).replace(/\B(?=(\d{3})+(?!\d))/g, ',');
}

/** Monto en soles tal cual se imprime en la landing: "S/ 1,299". */
export function formatSoles(n) {
  return 'S/ ' + formatNumero(n);
}

/**
 * Cantidad de un límite. `ilimitadoLabel` lleva el género de la unidad
 * ("Ilimitadas" para sedes, "Ilimitados" para usuarios).
 */
export function formatCantidad(valor, ilimitadoLabel = 'Ilimitado') {
  return valor === ILIMITADO ? ilimitadoLabel : formatNumero(valor);
}

/** Retención del audit log: "30 días" / "Ilimitado". */
export function formatAuditLog(dias) {
  return dias === ILIMITADO ? 'Ilimitado' : `${formatNumero(dias)} días`;
}

/** Uptime comprometido: "95%" / "99%". */
export function formatUptime(pct) {
  return `${pct}%`;
}

/**
 * Los cuatro planes, en el orden en que se muestran al cliente.
 * `precioAnual` es el precio POR MES facturando 12 meses por adelantado;
 * `null` significa que el plan no se vende en modalidad anual.
 */
export const PLANES = {
  starter: {
    slug: 'starter',
    nombre: 'Starter',
    // Plan de entrada: no se puede permanecer en él más de 3 meses.
    duracionMaximaMeses: 3,
    precioMensual: 179,
    precioAnual: null, // quien quiere anual contrata DESPEGUE_12
    limites: {
      sedes: 1,
      usuarios: 2,
      agentesIa: 1,
      agentesNota: 'Logístico',
      consultasIaMes: 200,
      cpeSunatMes: 100,
      auditLogDias: 7,
      soporte: 'Email · 48h',
      uptimePct: 95,
    },
  },
  comercial: {
    slug: 'comercial',
    nombre: 'Comercial',
    duracionMaximaMeses: null,
    precioMensual: 399,
    precioAnual: 319,
    limites: {
      sedes: 2,
      usuarios: 5,
      agentesIa: 2,
      agentesNota: '+Comercial',
      consultasIaMes: 600,
      cpeSunatMes: 500,
      auditLogDias: 30,
      soporte: 'Email · 24h',
      uptimePct: 95,
    },
  },
  professional: {
    slug: 'professional',
    nombre: 'Professional',
    duracionMaximaMeses: null,
    precioMensual: 699,
    precioAnual: 559,
    // Plan ancla: es el que se destaca en la grilla y en la comparativa.
    destacado: true,
    limites: {
      sedes: 5,
      usuarios: 12,
      agentesIa: 4,
      agentesNota: 'todos',
      consultasIaMes: 2000,
      cpeSunatMes: 2000,
      auditLogDias: 90,
      soporte: 'Email prioritario · 12h',
      uptimePct: 97,
    },
  },
  empresarial: {
    slug: 'empresarial',
    nombre: 'Empresarial',
    duracionMaximaMeses: null,
    precioMensual: 1299,
    precioAnual: 1039,
    limites: {
      sedes: ILIMITADO,
      usuarios: ILIMITADO,
      agentesIa: 5,
      agentesNota: '+Orquestador',
      consultasIaMes: 5000,
      cpeSunatMes: ILIMITADO,
      auditLogDias: ILIMITADO,
      soporte: 'WhatsApp + email · 4h',
      uptimePct: 99,
    },
  },
};

/** Orden de presentación. La grilla y la tabla comparativa lo respetan. */
export const PLANES_ORDEN = ['starter', 'comercial', 'professional', 'empresarial'];

/** Plan ancla de la comparativa, derivado de la marca `destacado`. */
export const PLAN_ANCLA = PLANES_ORDEN.find((slug) => PLANES[slug].destacado);

/**
 * ¿El plan del tenant llega al nivel `minimo`?
 *
 * Es el único gating de features que hace falta: todas las capacidades del
 * catálogo crecen de forma monótona con el plan, así que "de Comercial hacia
 * arriba" basta y no hay que mantener una matriz de permisos. Un slug
 * desconocido devuelve `false` — ante la duda, no se abre la feature.
 *
 * `backend/services/admin_service.py` tiene la función gemela; el backend es
 * quien decide de verdad, esto solo evita pintar UI que el servidor rechazaría.
 */
export function planAlMenos(slug, minimo) {
  const i = PLANES_ORDEN.indexOf(slug);
  return i !== -1 && i >= PLANES_ORDEN.indexOf(minimo);
}

/**
 * DESPEGUE 12 — NO es un quinto plan.
 *
 * Es la modalidad de contratación anual de la ruta de entrada: se prepagan
 * 12 meses y el cliente paga el MISMO monto todos los meses, aunque a partir
 * del mes 4 sus límites suben a los de Comercial. Por eso vive fuera de
 * `PLANES`: no tiene límites propios, los toma prestados de dos planes en el
 * tiempo.
 *
 * En la landing ocupa el lugar de Starter cuando se activa el modo anual —
 * Starter no tiene precio anual porque un plan que dura 3 meses no puede
 * tener contrato de 12.
 */
export const DESPEGUE_12 = {
  slug: 'despegue-12',
  nombre: 'Despegue 12',
  tipo: 'modalidad-anual',
  precioAnioTotal: 3300,
  /** Lo que el cliente ve cada mes. El argumento de venta es este número. */
  precioMensualParejo: 275,
  mesesPrepagados: 12,
  /** El cambio de tramo es automático y no genera cargo adicional. */
  cambioTramoAutomatico: true,
  cambioTramoConCargo: false,
  tramos: [
    { desde: 1, hasta: 3, plan: 'starter' },
    { desde: 4, hasta: 12, plan: 'comercial' },
  ],
};

/** Meses que cubre un tramo. */
function mesesDeTramo(tramo) {
  return tramo.hasta - tramo.desde + 1;
}

/**
 * Qué plan rige en un mes dado del Despegue 12 (1..12).
 * Devuelve `null` fuera de rango: a los 12 meses el contrato termina.
 */
export function planDelMes(mes) {
  const tramo = DESPEGUE_12.tramos.find((t) => mes >= t.desde && mes <= t.hasta);
  return tramo ? PLANES[tramo.plan] : null;
}

/**
 * Lo que costaría el mismo año recorriendo la ruta mes a mes
 * (3 × Starter + 9 × Comercial = S/ 4,128).
 * Se calcula, no se escribe: si mañana Comercial sube de precio, el ahorro
 * publicado se mueve solo en lugar de quedar mintiendo.
 */
export function costoRutaMensualEquivalente() {
  return DESPEGUE_12.tramos.reduce(
    (total, tramo) => total + mesesDeTramo(tramo) * PLANES[tramo.plan].precioMensual,
    0,
  );
}

/** Ahorro en soles frente a la ruta mes a mes (S/ 828). */
export function ahorroDespegue12() {
  return costoRutaMensualEquivalente() - DESPEGUE_12.precioAnioTotal;
}

/** Ahorro redondeado a entero, para el "20%" de la landing. */
export function ahorroDespegue12Pct() {
  return Math.round((ahorroDespegue12() / costoRutaMensualEquivalente()) * 100);
}

/**
 * Filas de la tabla comparativa de la landing, en orden.
 *
 * Cada fila sabe imprimir su celda para cualquier plan. La tabla del HTML
 * está escrita a mano (es contenido estático, indexable), y el test compara
 * celda por celda contra estas funciones usando el atributo `data-fila`.
 * Agregar una fila aquí obliga a agregarla en el HTML, y viceversa.
 */
export const FILAS_COMPARATIVA = [
  {
    id: 'precio-mensual',
    etiqueta: 'Precio mensual',
    valor: (plan) => formatSoles(plan.precioMensual),
  },
  {
    id: 'precio-anual',
    etiqueta: 'Precio anual (por mes)',
    // Starter no se vende anual: su casilla apunta a Despegue 12.
    valor: (plan) =>
      plan.precioAnual === null
        ? `${DESPEGUE_12.nombre} · ${formatSoles(DESPEGUE_12.precioMensualParejo)}`
        : formatSoles(plan.precioAnual),
  },
  {
    id: 'sedes',
    etiqueta: 'Sedes / almacenes',
    valor: (plan) => formatCantidad(plan.limites.sedes, 'Ilimitadas'),
  },
  {
    id: 'usuarios',
    etiqueta: 'Usuarios',
    valor: (plan) => formatCantidad(plan.limites.usuarios, 'Ilimitados'),
  },
  {
    id: 'agentes-ia',
    etiqueta: 'Agentes IA',
    valor: (plan) => `${plan.limites.agentesIa} (${plan.limites.agentesNota})`,
  },
  {
    id: 'consultas-ia',
    etiqueta: 'Consultas IA / mes',
    valor: (plan) => formatCantidad(plan.limites.consultasIaMes),
  },
  {
    id: 'cpe-sunat',
    etiqueta: 'Comprobantes SUNAT / mes',
    valor: (plan) => formatCantidad(plan.limites.cpeSunatMes),
  },
  {
    id: 'audit-log',
    etiqueta: 'Audit log',
    valor: (plan) => formatAuditLog(plan.limites.auditLogDias),
  },
  {
    id: 'soporte',
    etiqueta: 'Soporte',
    valor: (plan) => plan.limites.soporte,
  },
  {
    id: 'uptime',
    etiqueta: 'Uptime comprometido',
    valor: (plan) => formatUptime(plan.limites.uptimePct),
  },
];
