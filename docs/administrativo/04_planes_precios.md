# PLANES Y PRECIOS — DISTRIBOT

*Documento interno de referencia — última actualización: julio 2026 (reempaquetado pre-lanzamiento)*
*Precios actualizados con análisis de costos operativos y marketing*

> **TODOS LOS PRECIOS DE ESTE DOCUMENTO INCLUYEN IGV 18%.**
> El ingreso neto que entra a la empresa es `precio ÷ 1.18`. Todos los márgenes de este
> documento se calculan sobre ese ingreso neto, no sobre el precio de lista.

> **SUNAT viene de fábrica en los 4 planes.** Ya no existe el ADD-ON "SUNAT S/ 100/mes".
> Cada plan trae una cuota de CPE (comprobantes de pago electrónicos) incluida; el
> excedente se cobra a S/ 0.50 por comprobante.

> **Nuevo julio 2026 — DESPEGUE 12 (S/ 3,300/año, S/ 275/mes parejos).** Contrato anual
> prepagado que combina 3 meses con límites de STARTER + 9 meses con límites de COMERCIAL.
> Elimina el salto de +123% del mes 4 y **reemplaza la fila contradictoria de "Starter anual
> S/ 143"**, que no era comercializable porque STARTER dura 3 meses.

---

## RESUMEN DE LA GRILLA

| Plan | Mensual (c/IGV) | Anual (por mes, c/IGV) | CPE SUNAT incluidos | Consultas IA/mes |
|---|---|---|---|---|
| Starter *(máx. 3 meses)* | S/ 179 | — *(ver Despegue 12)* | 100 | 200 |
| **Despegue 12** *(anual, 12 meses)* | — | **S/ 275** | 100 → 500 | 200 → 600 |
| Comercial | S/ 399 | S/ 319 | 500 | 600 |
| Professional ⭐ | S/ 699 | S/ 559 | 2,000 | 2,000 |
| Empresarial | S/ 1,299 | S/ 1,039 | Ilimitado | 5,000 |

> **DESPEGUE 12 no es un quinto nivel de producto**: es la modalidad de contratación anual de
> la ruta de entrada. Combina los dos tramos —3 meses con límites de STARTER + 9 meses con
> límites de COMERCIAL— en un solo precio parejo. Tiene sección propia más abajo.

---

## PLANES DISPONIBLES

### 🟢 PLAN STARTER — S/ 179/mes · MÁXIMO 3 MESES
**Ideal para:** Distribuidoras pequeñas que inician en digitalización. 1 sede, 2 usuarios.

> ⏱ **Plan de entrada con vigencia limitada a 3 meses.** Al cumplirse el tercer mes el
> cliente pasa a COMERCIAL (S/ 399/mes). No es un plan permanente y no se renueva como
> STARTER. Se avisa al cliente en la firma del contrato y en el mes 2.

| Característica | Detalle |
|---|---|
| Vigencia máxima | **3 meses**, luego upgrade a COMERCIAL |
| Sedes / almacenes | 1 |
| Usuarios | 2 |
| Agentes IA | 1: AgenteLogístico (consultas inventario) |
| Consultas IA / mes | 200 (Haiku) |
| Stock + Entradas + Salidas | ✅ en tiempo real |
| **Facturación electrónica SUNAT** | **✅ incluida — 100 CPE/mes** |
| Alertas | ✅ Stock bajo (básicas) |
| Reportes | ✅ Básicos (diario + mensual, sin filtros) |
| Carga histórica | ✅ Excel/CSV |
| Audit log | ✅ 7 días |
| Soporte | Email 48h hábiles · uptime 95% ([SLA](../../frontend/legal/sla.html)) |
| Panel gerencia | — |
| Agentes Comercial/Financiero/Analítico | — |

**Precio c/IGV:** S/ 179 · **Ingreso neto:** S/ 152  
**Costo base (LCOGS):** S/ 106  
**Margen bruto:** S/ 46 (**30%**) — entry-point, sólo se justifica por el upsell a COMERCIAL

> 💡 **STARTER no se vende en modalidad anual.** Un contrato de 12 meses sobre un plan que dura
> 3 no existe. Al cliente que quiere asegurar precio por un año se le ofrece **DESPEGUE 12**,
> que ya trae los dos tramos incluidos. Ver sección siguiente.

---

### 🔵 PLAN COMERCIAL — S/ 399/mes
**Ideal para:** Distribuidoras activas con múltiples sedes y equipo de ventas.

| Característica | Detalle |
|---|---|
| Sedes / almacenes | 2 |
| Usuarios | 5 (logística + ventas) |
| Agentes IA | 2: AgenteLogístico + AgenteComercial |
| Consultas IA / mes | 600 (Haiku) |
| Stock + Entradas + Salidas | ✅ |
| Pedidos de venta | ✅ |
| **Facturación electrónica SUNAT** | **✅ incluida — 500 CPE/mes** |
| Alertas | ✅ Stock bajo, movimientos sospechosos |
| Reportes | ✅ Avanzados (Excel) con filtros por sede |
| Carga histórica | ✅ Excel/CSV |
| Audit log | ✅ 30 días |
| Soporte | Email 24h hábiles · uptime 95% ([SLA](../../frontend/legal/sla.html)) |
| Panel gerencia | — |
| Agentes Financiero/Analítico | — |
| Google Sheets sync | — (pedir en ADD-ON) |

**Precio c/IGV:** S/ 399 · **Ingreso neto:** S/ 338  
**Costo base (LCOGS):** S/ 144  
**Margen bruto:** S/ 194 (**57%**) — sweet spot para conversión y destino natural del upgrade de STARTER

---

### 🚀 DESPEGUE 12 — S/ 275/mes · CONTRATO ANUAL PREPAGADO

**Ideal para:** La distribuidora chica que empieza hoy pero sabe que en tres meses va a estar
manejando dos locales y un equipo de ventas. Es la ruta STARTER → COMERCIAL contratada de una
sola vez, a precio parejo y sin sobresalto en el mes 4.

**El problema que resuelve.** La ruta mensual de entrada pasa de S/ 179 a S/ 399 al cuarto mes:
un salto de **+123%** de un mes al siguiente. Aunque el cliente reciba el doble de sedes, más
del doble de usuarios, un agente IA extra y 5× los comprobantes SUNAT, el salto en la boleta se
lee como un aumento de precio y provoca bajas en el mes 4. DESPEGUE 12 elimina el salto: el
cliente paga **S/ 275 todos los meses del año**, iguales, y los límites suben solos.

| Tramo | Meses | Límites vigentes | Equivale a |
|---|---|---|---|
| **Tramo 1 — arranque** | 1, 2, 3 | 1 sede · 2 usuarios · 1 agente (Logístico) · 200 consultas IA · 100 CPE SUNAT | STARTER |
| **Tramo 2 — operación** | 4 a 12 | 2 sedes · 5 usuarios · 2 agentes (Logístico + Comercial) · 600 consultas IA · 500 CPE SUNAT | COMERCIAL |

El paso del tramo 1 al tramo 2 es **automático y sin cargo**: ya está pagado. El cliente no
firma nada de nuevo, no recibe una boleta distinta y no negocia otra vez.

**Precio y ahorro:**

| Concepto | Importe c/IGV |
|---|---|
| Ruta mensual equivalente (3 × S/ 179 + 9 × S/ 399) | S/ 4,128 |
| **DESPEGUE 12 — pago único adelantado** | **S/ 3,300** |
| **Ahorro para el cliente** | **S/ 828 (20%)** |
| Cómo se le presenta al cliente | **S/ 275/mes parejos, los 12 meses** |

*Construcción de la tarifa: los mismos 20% de descuento anual de la grilla aplicados a cada
tramo — 3 × S/ 143 (Starter anual) + 9 × S/ 319 (Comercial anual) = S/ 3,300.*

| Economía del plan | Importe |
|---|---|
| Ingreso neto (S/ 3,300 ÷ 1.18) | S/ 2,797 |
| LCOGS ponderado 12 meses (3 × S/ 106 + 9 × S/ 144) | S/ 1,614 |
| **Margen bruto anual** | **S/ 1,183 (42%)** |

**Margen bruto: 42%** — entre el 30% de STARTER y el 57% de COMERCIAL, exactamente donde debe
estar. No es un descuento que se come el margen: es el margen ponderado de la ruta que el
cliente iba a recorrer igual, con 12 meses de caja cobrados por adelantado.

> El LCOGS de S/ 1,614 mantiene la comisión de pasarela prorrateada mes a mes (S/ 144 en los
> 12 meses). Cobrada una sola vez sobre S/ 3,300 son S/ 116 — S/ 28 menos, margen real
> ≈ S/ 1,211 (43%). Se publica **S/ 1,183 (42%)** por ser la cifra conservadora.

**Condiciones específicas:**

- Pago **100% adelantado** al firmar. No admite fraccionamiento (es lo que financia el descuento).
- Vigencia 12 meses desde la fecha de alta. Al vencer, continúa en COMERCIAL mensual (S/ 399) o
  renueva anual (S/ 319/mes) a elección del cliente.
- Baja anticipada: no hay devolución del saldo, sí crédito por los meses no consumidos aplicable
  a cualquier plan durante 12 meses. Ver cláusula 8 del contrato.
- Los ADD-ONS se contratan y facturan aparte, mensualmente.
- La migración de datos (S/ 300) sigue siendo un cargo único independiente.

**Por qué existe y no se improvisa un descuento a mano:** al vendedor le quita la conversación
incómoda del mes 4, al cliente le quita la sensación de aumento, y a la caja le adelanta 12
meses de ingreso en el momento en que más falta hace (meses 1–6). Ver
`08_modelo_financiero_proyeccion.md` §5.2 — es la palanca #2 de cierre de brecha de caja.

---

### 🟡 PLAN PROFESSIONAL — S/ 699/mes ⭐ MÁS POPULAR
**Ideal para:** Distribuidoras medianas en crecimiento formal. Visión 360° con 4 agentes completos + SUNAT + panel gerencia.

| Característica | Detalle |
|---|---|
| Sedes / almacenes | 5 |
| Usuarios | 12 (todos los roles) |
| Agentes IA | 4 COMPLETOS: Logístico, Comercial, Financiero, Analítico |
| Consultas IA / mes | 2,000 (Haiku) |
| Upgrade a Sonnet | ✅ ADD-ON: +S/ 150/mes |
| Stock + Entradas + Salidas | ✅ |
| Pedidos + Facturas + Pagos | ✅ |
| Órdenes de compra | ✅ |
| Transferencias entre sedes | ✅ |
| **Facturación electrónica SUNAT** | **✅ incluida — 2,000 CPE/mes** (excedente S/ 0.50 c/u) |
| Reportes | ✅ Avanzados (Excel, CSV, PDF) con filtros sede + categoría |
| Panel gerencia | ✅ KPIs, tendencias 3m, margen, top productos |
| Audit log | ✅ 90 días |
| Soporte | Email prioritario 12h hábiles · uptime 97% ([SLA](../../frontend/legal/sla.html)) |
| Google Sheets sync | ✅ |
| API personalizado | — (pedir en ADD-ON para EMPRESARIAL) |

> **Cambio julio 2026:** PROFESSIONAL ya **no ofrece SUNAT "ilimitada"**. Pasa a 2,000 CPE
> incluidos. Cada CPE tiene costo variable con el PSE/OSE, y la promesa de ilimitado dejaba
> el margen abierto a un cliente de alto volumen sin aviso previo.

**Precio c/IGV:** S/ 699 · **Ingreso neto:** S/ 592  
**Costo base (LCOGS):** S/ 296 (incluye PSE/OSE SUNAT S/ 30)  
**Margen bruto:** S/ 296 (**50%**) — donde está la ganancia real

---

### 🟠 PLAN EMPRESARIAL — S/ 1,299/mes
**Ideal para:** Cadenas grandes y multi-empresa. Solución completa + SUNAT + API.

| Característica | Detalle |
|---|---|
| Sedes / almacenes | Ilimitadas |
| Usuarios | Ilimitados |
| Agentes IA | 5: Logístico, Comercial, Financiero, Analítico + Orquestador Admin |
| Consultas IA / mes | **5,000** (Sonnet por default) · excedente en bloques de +500 a S/ 29 |
| Todos los módulos | ✅ Inventario, pedidos, facturas, pagos, OC, reportes |
| **Facturación electrónica SUNAT** | **✅ incluida — CPE ilimitados** |
| API REST | ✅ Webhooks + integraciones custom |
| Multi-empresa | ✅ Multi-tenant aislado por empresa |
| Reportes | ✅ Todos + comparativa multi-período |
| Panel gerencia | ✅ Dashboards custom, histórico ilimitado |
| Audit log | ✅ Historial completo sin límite |
| Sincronización | ✅ Excel, CSV, API |
| Google Sheets sync | ✅ |
| Contpaqi/SAP sync | ✅ |
| Onboarding | ✅ 2 sesiones asistidas |
| Soporte | WhatsApp + email 4h, L–D 9:00–21:00 · uptime 99% ([SLA](../../frontend/legal/sla.html)) |
| Personalización agentes | ✅ System prompts custom |

> **Cambio julio 2026:** EMPRESARIAL ya **no ofrece consultas IA ILIMITADAS**. Pasa a 5,000
> consultas/mes con excedente por bloque. Sólo el costo de tokens de esas 5,000 consultas
> ya son S/ 257 de los S/ 684 de LCOGS; un cliente intensivo destruía el margen sin aviso.

**Precio c/IGV:** S/ 1,299 · **Ingreso neto:** S/ 1,101  
**Costo base (LCOGS):** S/ 684 (incluye PSE/OSE SUNAT S/ 30)  
**Margen bruto:** S/ 417 (**38%**) — premium, volumen bajo esperado

---

## MIGRACIÓN DE DATOS (Opcional, pago único)

| Servicio | Precio | Incluye | Aplica a |
|---|---|---|---|
| **Migración de datos** | **S/ 300** (pago único) | Configuración del sistema, limpieza y carga histórica completa desde Excel, CSV o sistema anterior, 1 hora de capacitación y 7 días de soporte | Todos los planes |

Es el único servicio de pago único del catálogo. Internamente se ejecuta con el
agente de sincronización Windows (`agent/`), que **no se vende ni se menciona
como producto**: es la herramienta con la que el equipo hace la carga.

---

## DESCUENTO ANUAL — 20%

*Todos los importes incluyen IGV.*

| Plan | Ruta mensual 12 meses | Precio anual (por mes) | Total anual | Ahorro en 12 meses |
|---|---|---|---|---|
| **Despegue 12** *(3m Starter + 9m Comercial)* | S/ 4,128 | **S/ 275** | **S/ 3,300** | **S/ 828** |
| Comercial | S/ 4,788 | S/ 319 | S/ 3,828 | S/ 960 |
| Professional | S/ 8,388 | S/ 559 | S/ 6,708 | S/ 1,680 |
| Empresarial | S/ 15,588 | S/ 1,039 | S/ 12,468 | S/ 3,120 |

> ✅ **Resuelto (julio 2026) — se elimina la fila "Starter anual S/ 143".** Era contradictoria:
> STARTER dura máximo 3 meses, así que un contrato anual de STARTER no existe como producto. Su
> lugar lo ocupa **DESPEGUE 12**, que aplica el mismo 20% a cada tramo de la ruta real del
> cliente (3 × S/ 143 + 9 × S/ 319 = S/ 3,300). La tarifa de S/ 143 sobrevive únicamente como
> insumo de ese cálculo, no como precio publicable.

---

## ADD-ONS (Complementos por plan)

*SUNAT ya no es ADD-ON: viene incluida en los 4 planes.*

| Servicio | Precio | Límites | Descripción |
|---|---|---|---|
| +500 consultas IA/mes | S/ 29/mes | — | Extensión para clientes que agotan cuota. Aplica también al excedente de EMPRESARIAL sobre 5,000 |
| +1 sede adicional | S/ 39/mes | — | Para expansión a nueva ubicación |
| +5 usuarios | S/ 25/mes | — | Extensión de licencias usuario |
| Upgrade a Sonnet IA | S/ 150/mes | — | Mejor calidad de respuestas (Professional only) |
| Capacitación extra (1h) | S/ 80 | Una sesión | Remota o presencial |
| Google Sheets sync | S/ 50/mes | — | Para Starter/Comercial |
| Comprobante SUNAT extra | S/ 0.50 c/u | Sobre la cuota del plan | Starter >100, Comercial >500, Professional >2,000. Empresarial: ilimitado |

---

## CUOTAS INCLUIDAS POR PLAN (referencia rápida de límites)

| Límite | Starter | Comercial | Professional | Empresarial |
|---|---|---|---|---|
| Sedes | 1 | 2 | 5 | Ilimitadas |
| Usuarios | 2 | 5 | 12 | Ilimitados |
| Consultas IA / mes | 200 | 600 | 2,000 | 5,000 |
| CPE SUNAT / mes | 100 | 500 | 2,000 | Ilimitado |
| Agentes IA | 1 | 2 | 4 | 5 |

> **DESPEGUE 12** no tiene columna propia: usa la de **Starter en los meses 1–3** y la de
> **Comercial en los meses 4–12**. El cambio de límites se aplica en el sistema el primer día
> del mes 4 (ver `05_checklist_alta_cliente.md`).

---

## CONDICIONES GENERALES

- **Período de prueba:** 14 días en cualquier plan · Sin tarjeta de crédito requerida
- **Vigencia de STARTER:** máximo **3 meses**. Al cierre del tercer mes el servicio continúa
  en plan COMERCIAL (S/ 399/mes). Se notifica al cliente al contratar y en el mes 2.
  *Excepción: el cliente con DESPEGUE 12 ya tiene los 9 meses de COMERCIAL pagados; para él el
  mes 4 no cambia el importe, sólo suben los límites.*
- **Pago:** Mensual, adelantado (transferencia bancaria, Yape/Plin, depósito).
  Los planes anuales y DESPEGUE 12 se cobran **100% por adelantado** al firmar
- **Comprobante:** Boleta o Factura electrónica a solicitud
- **Precios:** **todos los precios publicados INCLUYEN IGV 18%.** No se agregan impuestos sobre
  el precio de lista
- **Reembolsos:** No aplican pasados los días de prueba
- **Cancelación:** 15 días de aviso, sin penalidades
- **Descuentos especiales:** Hasta 30% para emprendedores pequeños (contactar)
- **Referidos:** 1 mes gratis para ambos (cliente nuevo + quien refiera)

---

## NOTAS SOBRE COSTOS

**Estructura de costos (LCOGS = costo directo por cliente/mes):**

| Plan | Precio c/IGV | Ingreso neto | LCOGS | Margen bruto | % sobre neto |
|---|---|---|---|---|---|
| Starter | S/ 179 | S/ 152 | S/ 106 | S/ 46 | 30% |
| Comercial | S/ 399 | S/ 338 | S/ 144 | S/ 194 | 57% |
| Professional | S/ 699 | S/ 592 | S/ 296 | S/ 296 | 50% |
| Empresarial | S/ 1,299 | S/ 1,101 | S/ 684 | S/ 417 | 38% |

**Despegue 12 (ciclo completo de 12 meses, no mensual):**

| Concepto | Precio c/IGV | Ingreso neto | LCOGS | Margen bruto | % sobre neto |
|---|---|---|---|---|---|
| Despegue 12 (3m Starter + 9m Comercial) | S/ 3,300 | S/ 2,797 | S/ 1,614 | S/ 1,183 | **42%** |

**Análisis de sostenibilidad:**
- El costo del PSE/OSE SUNAT (S/ 30/mes) ahora lo cargan los **cuatro** planes, no sólo
  Professional y Empresarial. Es el precio de traer SUNAT de fábrica.
- Margen bruto mínimo: **30% (Starter)** · Margen bruto máximo: **57% (Comercial)**
- **Despegue 12 queda en 42%**, el ponderado exacto de los dos tramos. No hay dilución de margen
  al dar el 20% de descuento: el descuento se paga con los 12 meses de caja adelantada y con la
  vida del cliente garantizada por contrato, no con el margen unitario.
- Break-even operativo: **~16–17 clientes con ARPU de S/ 554 c/IGV** con el tramo de costos
  fijos de 11–25 clientes (S/ 3,800/mes). Ver `08_modelo_financiero_proyeccion.md` §4.2.

**Por qué SUNAT entra al precio base:**
Todos los competidores peruanos la traen incluida — Bsale desde S/ 189, Alegra desde S/ 105,
iGEA desde S/ 80, Nubefact S/ 70. Venderla aparte dejaba a STARTER en S/ 249 efectivos por
100 comprobantes contra los 1,000 de Bsale a S/ 189. Era una comparación imposible de ganar.

**Estrategia comercial:**
- **Starter:** puerta de entrada de 3 meses, no fuente de ingresos. Su contribución bruta total
  es de S/ 138 (3 × S/ 46) contra un CAC blended de S/ 600. **No se vende por outbound:**
  sólo por referidos (CAC S/ 150–300) o inbound. Ver §2.4 del modelo financiero.
- **Despegue 12:** la oferta por defecto para todo prospecto pequeño que califique para STARTER
  y tenga caja para pagar el año. Convierte una cohorte de 3 meses con salto de precio del +123%
  en el mes 4 —y la baja que ese salto provoca— en 12 meses contratados y cobrados. Margen 42%,
  LTV S/ 1,183 garantizado por contrato (contra los S/ 138 de un Starter suelto).
- **Comercial:** motor de volumen y destino del upgrade automático de Starter. Mejor margen
  bruto de la grilla (57%).
- **Professional:** plan estrella. Mejor combinación de margen absoluto (S/ 296) y retención
  (churn 3%). Los 2,000 CPE incluidos son costo de cambio real.
- **Empresarial:** premium, bajo volumen. Margen bruto más bajo (38%) por el peso de tokens IA
  y soporte; por eso las 5,000 consultas son un tope y no un ilimitado.

---

*Precios en Soles peruanos (S/). **Todos incluyen IGV 18%.***  
*Válido desde Julio 2026. Sujeto a cambios con 30 días de anticipación.*  
*Documento interno — Distribuir solo entre stakeholders autorizados.*  
*Este documento es la **fuente de verdad de precios**. `01_contrato_servicio.md` y*  
*`08_modelo_financiero_proyeccion.md` deben sincronizarse contra él.*
