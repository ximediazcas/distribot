# DistriBot — Modelo de Proyección Financiera y Plan de Inversión

**Versión:** 2.0 | **Fecha:** Julio 2026 | **Tipo de cambio:** $1 USD = S/ 3.80

> **Base de precios v2 (pre-lanzamiento, julio 2026).** Grilla: Starter S/ 179 (máx. 3 meses) ·
> Comercial S/ 399 · Professional S/ 699 · Empresarial S/ 1,299. SUNAT incluida en los 4 planes.
> Fuente de verdad: [`04_planes_precios.md`](04_planes_precios.md).
>
> **Actualización julio 2026 — DESPEGUE 12.** Se incorpora el contrato anual prepagado de
> S/ 3,300 (S/ 275/mes parejos) que combina 3 meses con límites de STARTER + 9 con límites de
> COMERCIAL. Afecta §2.1 (margen de ciclo 42%), §2.3 (LTV S/ 1,183 garantizado), §2.4 (canales),
> **§5.2.1 (nueva — palanca de caja cuantificada)**, §7 y §8. **No modifica ninguna celda de
> EBITDA de §3**: el ingreso prepagado se devenga 1/12 por mes.

> ⚠️ **Convención de IGV — corrige el supuesto de la v1.** Los precios de lista **incluyen IGV
> 18%**. El IGV no es ingreso de la empresa: se recauda y se traslada a SUNAT. Por eso **todo
> el unit economics, márgenes, LTV y EBITDA de este documento se calculan sobre el ingreso
> NETO = precio ÷ 1.18**. Donde una tabla muestra importes con IGV, la columna lo dice
> explícitamente.
>
> | Plan | Precio c/IGV | Ingreso neto |
> |---|---|---|
> | STARTER | S/ 179 | S/ 152 |
> | **DESPEGUE 12** *(ciclo de 12 meses)* | **S/ 3,300** | **S/ 2,797** |
> | COMERCIAL | S/ 399 | S/ 338 |
> | PROFESSIONAL | S/ 699 | S/ 592 |
> | EMPRESARIAL | S/ 1,299 | S/ 1,101 |

---

## 1. Estructura de Inversión Inicial

### 1.1 Capital Requerido para el Lanzamiento

| Categoría | Ítem | Costo Único | Mensual | Total 3 meses |
|---|---|---|---|---|
| **Infraestructura Cloud** | Supabase Pro | — | S/ 95 | S/ 285 |
| | Render.com Pro | — | S/ 95 | S/ 285 |
| | Dominio .com.pe + SSL | S/ 57 | S/ 5 | S/ 72 |
| | Email transaccional (Resend) | — | S/ 19 | S/ 57 |
| **Subtotal Infra** | | | | **S/ 699** |
| **APIs de IA** | Anthropic Claude (créditos iniciales) | S/ 190 | ~S/ 95 | S/ 475 |
| | Groq fallback | S/ 0 | S/ 0 | S/ 0 |
| **Subtotal IA** | | | | **S/ 475** |
| **Integraciones** | PSE/OSE SUNAT (Nubefact u otro) | S/ 0–150 | ~S/ 38 | S/ 207 |
| **Personal y Operación** | Salario fundador (mínimo) | — | S/ 1,800 | S/ 5,400 |
| | Soporte freelance parcial (10h/mes) | — | S/ 400 | S/ 1,200 |
| | Marketing digital básico | — | S/ 300 | S/ 900 |
| | Herramientas (GitHub, Figma, etc.) | — | S/ 141 | S/ 423 |
| **Subtotal Personal** | | | | **S/ 7,923** |
| **Contingencia (15%)** | | | | **S/ 1,396** |
| | | | | |
| **TOTAL INVERSIÓN INICIAL** | | | | **S/ 10,700** |

> Si el fundador no requiere salario en los primeros meses, la reserva mínima viable cae a **S/ 3,500** (solo infra + contingencia).

---

### 1.2 Costos Fijos Mensuales por Tramo de Escala

| Clientes activos | Infra + IA | Personal | Marketing/Herram. | **Total Fijos** |
|---|---|---|---|---|
| 1–10 | S/ 399 | S/ 2,200 | S/ 346 | **S/ 2,945** |
| 11–25 | S/ 550 | S/ 2,900 | S/ 350 | **S/ 3,800** |
| 26–40 | S/ 850 | S/ 3,900 | S/ 450 | **S/ 5,200** |
| 41–80 | S/ 1,200 | S/ 5,800 | S/ 500 | **S/ 7,500** |

---

## 2. Unit Economics

### 2.1 LCOGS — Costo Directo por Usuario Activo al Mes

| Concepto | STARTER | COMERCIAL | PROFESSIONAL | EMPRESARIAL |
|---|---|---|---|---|
| Tokens IA (Haiku/Sonnet según plan) | S/ 3 | S/ 9 | S/ 103 | S/ 257 |
| Infra share (Supabase + Render) | S/ 19 | S/ 19 | S/ 25 | S/ 40 |
| Soporte (tiempo asignado) | S/ 25 | S/ 35 | S/ 70 | S/ 200 |
| **PSE/OSE SUNAT** | **S/ 30** | **S/ 30** | S/ 30 | S/ 30 |
| Almacenamiento + email | S/ 8 | S/ 13 | S/ 23 | S/ 45 |
| Comisión pasarela pago (3.5% s/ precio c/IGV) | S/ 6 | S/ 14 | S/ 24 | S/ 45 |
| Overhead asignado | S/ 15 | S/ 24 | S/ 21 | S/ 67 |
| **LCOGS total** | **S/ 106** | **S/ 144** | **S/ 296** | **S/ 684** |
| Precio de lista (c/IGV) | S/ 179 | S/ 399 | S/ 699 | S/ 1,299 |
| **Ingreso neto (÷ 1.18)** | **S/ 152** | **S/ 338** | **S/ 592** | **S/ 1,101** |
| **Margen bruto unitario** | **S/ 46 (30%)** | **S/ 194 (57%)** | **S/ 296 (50%)** | **S/ 417 (38%)** |

#### DESPEGUE 12 — unit economics del ciclo completo *(nuevo, julio 2026)*

DESPEGUE 12 es el contrato anual prepagado que sustituye la ruta mensual STARTER → COMERCIAL:
**3 meses con límites de STARTER + 9 meses con límites de COMERCIAL por S/ 3,300 c/IGV**
(S/ 275/mes parejos). No es un plan nuevo con costos nuevos: es la misma ruta, con el LCOGS de
cada tramo ya conocido. Por eso su economía se modela por ciclo de 12 meses, no por mes.

| Concepto | Cálculo | Importe |
|---|---|---|
| Precio de lista c/IGV | 3 × S/ 143 + 9 × S/ 319 | **S/ 3,300** |
| Ruta mensual equivalente c/IGV | 3 × S/ 179 + 9 × S/ 399 | S/ 4,128 |
| Descuento entregado al cliente | 4,128 − 3,300 | S/ 828 (**20%**) |
| **Ingreso neto** | 3,300 ÷ 1.18 | **S/ 2,797** |
| **LCOGS ponderado 12 meses** | 3 × S/ 106 + 9 × S/ 144 | **S/ 1,614** |
| **Margen bruto del ciclo** | 2,797 − 1,614 | **S/ 1,183 (42%)** |
| Margen bruto medio por mes | 1,183 ÷ 12 | S/ 99/mes |

**El 42% cae exactamente entre el 30% de STARTER y el 57% de COMERCIAL** — es el ponderado de
los dos tramos, no un margen degradado. El 20% de descuento no sale del margen unitario: se paga
con los 12 meses de caja cobrados por adelantado y con la vida del cliente asegurada por
contrato. Contra la ruta mensual el negocio deja de facturar S/ 828 c/IGV (S/ 701 netos) a lo
largo del año, y a cambio cobra los 12 meses en el mes 1 y elimina el riesgo de baja en el mes 4.

> **Nota de precisión sobre el LCOGS.** Los S/ 1,614 mantienen la comisión de pasarela
> prorrateada mes a mes (3 × S/ 6 + 9 × S/ 14 = S/ 144). Cobrada una sola vez sobre S/ 3,300 son
> **S/ 116**: S/ 28 menos, lo que llevaría el margen a S/ 1,211 (43%). **Se usa S/ 1,183 (42%)
> en todo el documento por ser la cifra conservadora.** La diferencia es inmaterial a esta
> escala, pero conviene tenerla anotada: el cobro anual también abarata marginalmente el COGS.

**Dos cambios respecto de la v1 del modelo, ambos a la baja:**

1. **PSE/OSE SUNAT ahora lo cargan los cuatro planes** (antes sólo PROFESSIONAL y EMPRESARIAL).
   Es la consecuencia directa de meter la facturación electrónica al precio base. Sube el LCOGS
   de STARTER de S/ 76 → S/ 106 y el de COMERCIAL de S/ 114 → S/ 144.
2. **Los márgenes se calculan sobre ingreso neto, no sobre precio de lista.** Eso solo ya
   recorta ~15% de margen relativo en todos los planes. Los márgenes de la v1
   (49% / 69% / 58% / 47%) estaban inflados por contar el IGV como ingreso.

> **Consumo de tokens IA.** STARTER/COMERCIAL usan Claude Haiku (200–600 consultas/mes a
> ~$0.004/consulta ≈ S/ 0.015). PROFESSIONAL/EMPRESARIAL usan Sonnet a ~$0.0135/consulta
> ≈ S/ 0.051: 2,000 consultas → S/ 103 y 5,000 consultas → S/ 257. *(La v1 de este documento
> citaba ~$0.027/consulta para Sonnet, cifra inconsistente con sus propias líneas de costo;
> corregida aquí al valor que sí reconcilia S/ 103 y S/ 257.)*

> **Por qué EMPRESARIAL dejó de ser "consultas ilimitadas".** Los S/ 257 de tokens del cuadro
> corresponden **exactamente al tope de 5,000 consultas/mes**. Con la promesa de ilimitado, un
> cliente que consulte 15,000 veces al mes cuesta S/ 771 sólo en tokens y convierte un margen
> de +S/ 417 en **-S/ 97**, sin ninguna señal de alerta previa. El tope es lo que hace el plan
> modelable. Mismo razonamiento para los 2,000 CPE de PROFESSIONAL: cada comprobante tiene
> costo variable con el PSE/OSE.

---

### 2.2 CAC — Costo de Adquisición de Cliente (sector distribución B2B Perú)

| Canal | CAC Estimado | Tasa de Conversión | Mejor uso |
|---|---|---|---|
| Outbound directo (visitas/llamadas) | S/ 800–1,200 | 15–25% | PROFESSIONAL + EMPRESARIAL |
| Referidos (programa 1 mes gratis) | S/ 150–300 | 40–60% | STARTER → upsell COMERCIAL |
| LinkedIn / marketing digital | S/ 400–700 | 3–8% | COMERCIAL + PROFESSIONAL |
| **CAC blended promedio Año 1** | **S/ 600** | | |
| **CAC blended proyectado Año 2** | **S/ 350–450** | | Referidos >30% del mix |

---

### 2.3 LTV — Lifetime Value por Plan

*MB/mes calculado sobre ingreso neto. STARTER ya no tiene vida gobernada por churn: tiene un
tope contractual de 3 meses.*

| Plan | Churn mensual | Vida promedio | MB/mes | **LTV Bruto** | CAC | **LTV:CAC** | Payback CAC |
|---|---|---|---|---|---|---|---|
| STARTER | n/a — tope 3 meses | **3 meses** | S/ 46 | **S/ 138** | S/ 600 | **0.23x** ❌ | Nunca (aislado) |
| **DESPEGUE 12** | **0% — prepagado** | **12 meses garantizados** | S/ 99 | **S/ 1,183** | S/ 600 | **1.97x** ⚠️ | **Inmediato (mes 1)** |
| COMERCIAL | 5% | 20 meses | S/ 194 | S/ 3,880 | S/ 600 | **6.5x** ✅ | 3.1 meses |
| PROFESSIONAL | 3% | 33 meses | S/ 296 | S/ 9,768 | S/ 600 | **16.3x** ✅ | 2.0 meses |
| EMPRESARIAL | 1.5% | 60 meses | S/ 417 | S/ 25,020 | S/ 800 | **31.3x** ✅ | 1.9 meses |

> Todos los ratios bajaron respecto de la v1 (eran 8.5x / 22.2x / 46.1x) por el paso a ingreso
> neto y el S/ 30 de PSE/OSE. Aun así, **COMERCIAL, PROFESSIONAL y EMPRESARIAL siguen muy por
> encima del umbral saludable de 3x** para SaaS B2B. El problema está exclusivamente en STARTER.

**LTV real del camino STARTER → COMERCIAL.** STARTER no debe evaluarse aislado: su función es
alimentar a COMERCIAL. Con una tasa de conversión `c` al vencer los 3 meses:

`LTV_ruta = 138 + c × (194 × 20) = 138 + c × 3,880`

| Conversión STARTER→COMERCIAL | LTV ruta | LTV:CAC (CAC S/ 600) | LTV:CAC (CAC referido S/ 225) |
|---|---|---|---|
| 30% | S/ 1,302 | 2.2x ⚠️ | 5.8x ✅ |
| 50% | S/ 2,078 | 3.5x ✅ | 9.2x ✅ |
| 70% | S/ 2,854 | 4.8x ✅ | 12.7x ✅ |

> La tasa de conversión real es **`[dato a validar]`** — no hay clientes todavía. Es la primera
> métrica que debe instrumentarse al lanzar, porque de ella depende que STARTER tenga sentido
> económico. **Por debajo del ~43% de conversión la ruta no alcanza el umbral de 3x** contra un
> CAC de S/ 600 (necesita LTV ≥ S/ 1,800). Para apenas recuperar el CAC nominal basta 12%.

**LTV del camino DESPEGUE 12 → COMERCIAL — la diferencia cualitativa.** Con la misma fórmula,
pero partiendo de S/ 1,183 en vez de S/ 138, y con `r` = tasa de renovación al mes 13:

`LTV_ruta = 1,183 + r × (194 × 20) = 1,183 + r × 3,880`

| Renovación al mes 13 | LTV ruta mensual (base S/ 138) | **LTV ruta Despegue 12 (base S/ 1,183)** | LTV:CAC (S/ 600) |
|---|---|---|---|
| 0% (no renueva) | S/ 138 | **S/ 1,183** | 1.97x |
| 30% | S/ 1,302 | **S/ 2,347** | 3.9x ✅ |
| 50% | S/ 2,078 | **S/ 3,123** | 5.2x ✅ |
| 70% | S/ 2,854 | **S/ 3,899** | 6.5x ✅ |

Tres consecuencias que no son de grado sino de naturaleza:

1. **El umbral de 3x deja de depender de una conversión que no controlamos.** La ruta mensual
   necesita **~43% de conversión** en el mes 4 para llegar a LTV ≥ S/ 1,800. DESPEGUE 12 lo
   necesita en **~16%** *(617 ÷ 3,880)*, porque ya trae S/ 1,183 puestos. La variable más
   sensible del modelo (§7) pierde casi todo su filo.
2. **Los 12 meses están garantizados por contrato prepagado, no proyectados por churn.** El
   LTV de STARTER y COMERCIAL es una esperanza estadística; el de DESPEGUE 12 es dinero ya
   cobrado. Es la única línea de esta tabla que no es un supuesto.
3. **El payback del CAC es inmediato.** Los S/ 2,797 de ingreso neto entran en el mes 1 y
   cubren de sobra un CAC blended de S/ 600 el mismo mes en que se incurre. COMERCIAL tarda
   3.1 meses y STARTER no lo recupera nunca.

> **El 1.97x aislado no es una alarma, es un piso.** A diferencia de STARTER —cuyo 0.23x es un
> agujero que sólo tapa la conversión— el 1.97x de DESPEGUE 12 se alcanza aunque el cliente se
> vaya el día 366, y basta un 16% de renovación para cruzar 3x. Aun así, **la regla de canal de
> §2.4 sigue vigente**: no se hace outbound a S/ 800–1,200 de CAC para vender un ciclo de
> S/ 1,183 de margen. DESPEGUE 12 se vende por inbound, referidos y como cierre de un prospecto
> que dudó ante el precio de COMERCIAL.

---

### 2.4 Restricción de canal de STARTER *(nuevo en v2)*

**STARTER, con 3 meses de vida y S/ 46 de margen bruto mensual, genera S/ 138 de contribución
bruta total. El CAC blended es S/ 600.** La venta pierde S/ 462 por cliente antes de considerar
el upsell.

Consecuencia operativa, no opinión:

| Canal | CAC | ¿Se puede vender STARTER por aquí? |
|---|---|---|
| Outbound directo (visitas / llamadas) | S/ 800–1,200 | ❌ **Prohibido.** Pierde S/ 662–1,062 por cliente |
| LinkedIn / marketing digital pagado | S/ 400–700 | ❌ **Prohibido.** Pierde S/ 262–562 por cliente |
| Referidos (1 mes gratis) | S/ 150–300 | ⚠️ Sólo con upsell. Aun así S/ 138 < S/ 150 |
| Inbound orgánico (SEO, contenido, boca a boca) | ~S/ 0–100 | ✅ Único canal donde STARTER se paga solo |

**Reglas de canal que se derivan:**

1. **El equipo de ventas no ofrece STARTER en outbound.** El plan de entrada en una visita
   comercial es COMERCIAL (S/ 399), que repaga el CAC en 3.1 meses.
2. **STARTER se ofrece sólo a leads inbound y referidos**, o como descuento de cierre para un
   prospecto que no cierra en COMERCIAL.
3. **Ni siquiera el CAC de referido (S/ 150–300) se cubre con los S/ 138** de contribución de
   los 3 meses. STARTER se justifica *únicamente* por la conversión a COMERCIAL. Si la
   conversión no se mide, no se puede saber si el plan destruye o crea valor.
4. **El tope de 3 meses es la protección.** En la v1 STARTER era permanente y con S/ 46/mes de
   margen bruto contra S/ 130–190 de costo fijo asignado, cada STARTER indefinido drenaba
   S/ 84–144/mes. El tope convierte una fuga permanente en una inversión acotada de S/ 462.

**Qué cambia con DESPEGUE 12** *(julio 2026)*. El mismo prospecto, contratado por 12 meses
prepagados, deja S/ 1,183 de contribución bruta en vez de S/ 138. Eso reabre dos canales:

| Canal | CAC | STARTER mensual (S/ 138) | **DESPEGUE 12 (S/ 1,183)** |
|---|---|---|---|
| Outbound directo | S/ 800–1,200 | ❌ Pierde S/ 662–1,062 | ⚠️ Marginal: −S/ 17 a +S/ 383. No es la prioridad del equipo |
| LinkedIn / digital pagado | S/ 400–700 | ❌ Pierde S/ 262–562 | ✅ **+S/ 483 a +S/ 783** por cliente |
| Referidos | S/ 150–300 | ⚠️ S/ 138 < S/ 150 | ✅ **+S/ 883 a +S/ 1,033** por cliente |
| Inbound orgánico | ~S/ 0–100 | ✅ | ✅ **+S/ 1,083 a +S/ 1,183** |

> **La regla 1 de §2.4 no se deroga: se matiza.** En una visita comercial el plan de entrada
> sigue siendo COMERCIAL. Lo que cambia es el plan B: ante un prospecto que no cierra en
> S/ 399/mes, el vendedor ya no tiene que ofrecer un STARTER que pierde plata — ofrece
> DESPEGUE 12, que cubre el CAC digital y de referido el mismo mes de la firma.

---

## 3. Modelado de Escenarios (Meses 1–12)

### Definición de Escenarios

| | **MÍNIMO** | **MEDIO** | **MÁXIMO** |
|---|---|---|---|
| Nuevos clientes/mes (prom.) | 0.7 | 1.6 | 3.2 |
| Clientes al Mes 12 | 8 | 20 | 40 |
| Mix dominante | 50% STARTER | 35% COMERCIAL | 35% PROFESSIONAL |
| Canal principal | Outbound frío | Outbound + referidos | Referidos + digital |
| Supuesto de tracción | Ventas propias sin red | Red mínima + demos | Producto-led + referidos |

---

> **Nota de modelado v2 — cohortes de STARTER.** Como STARTER dura máximo 3 meses, un cliente
> captado en el mes *m* aparece como **S** en los meses *m, m+1, m+2* y como **C** desde *m+3*.
> Los mixes de abajo aplican esa regla manteniendo el **mismo ritmo de captación** de la v1
> (mismos totales de clientes por mes), y asumen **100% de conversión a COMERCIAL** de quienes
> siguen activos al mes 3 — que es la política del plan, no una proyección de mercado. La tasa
> real es `[dato a validar]`; con una conversión menor los ingresos de estos escenarios bajan.

### 3.1 Escenario MÍNIMO — Progresión Mensual

*Nomenclatura: S=STARTER · C=COMERCIAL · P=PROFESSIONAL · E=EMPRESARIAL*

| Mes | Mix | Ingresos c/IGV | Ing. neto | COGS | M. Bruto | C. Fijos | **EBITDA** | **Acumulado** |
|-----|-----|------|------|------|------|------|------|------|
| 1 | 1S | S/ 179 | S/ 152 | S/ 106 | S/ 46 | S/ 2,945 | -S/ 2,899 | -S/ 2,899 |
| 2 | 2S | S/ 358 | S/ 303 | S/ 212 | S/ 91 | S/ 2,945 | -S/ 2,854 | -S/ 5,753 |
| 3 | 3S | S/ 537 | S/ 455 | S/ 318 | S/ 137 | S/ 2,945 | -S/ 2,808 | -S/ 8,561 |
| 4 | 2S+2C | S/ 1,156 | S/ 980 | S/ 500 | S/ 480 | S/ 2,945 | -S/ 2,465 | -S/ 11,026 |
| 5 | 1S+3C+1P | S/ 2,075 | S/ 1,758 | S/ 834 | S/ 924 | S/ 2,945 | -S/ 2,021 | -S/ 13,047 |
| 6 | 4C+1P | S/ 2,295 | S/ 1,945 | S/ 872 | S/ 1,073 | S/ 2,945 | -S/ 1,872 | -S/ 14,919 |
| 7 | 5C+1P | S/ 2,694 | S/ 2,283 | S/ 1,016 | S/ 1,267 | S/ 2,945 | -S/ 1,678 | -S/ 16,597 |
| 8 | 5C+1P | S/ 2,694 | S/ 2,283 | S/ 1,016 | S/ 1,267 | S/ 2,945 | -S/ 1,678 | -S/ 18,275 |
| 9 | 5C+2P | S/ 3,393 | S/ 2,875 | S/ 1,312 | S/ 1,563 | S/ 2,945 | -S/ 1,382 | -S/ 19,657 |
| 10 | 5C+2P | S/ 3,393 | S/ 2,875 | S/ 1,312 | S/ 1,563 | S/ 2,945 | -S/ 1,382 | -S/ 21,039 |
| 11 | 1S+5C+2P | S/ 3,572 | S/ 3,027 | S/ 1,418 | S/ 1,609 | S/ 2,945 | -S/ 1,336 | -S/ 22,375 |
| 12 | 1S+5C+1P+1E | S/ 4,172 | S/ 3,536 | S/ 1,806 | S/ 1,730 | S/ 2,945 | -S/ 1,215 | **-S/ 23,590** |

**ARPU mes 12:** S/ 522 c/IGV (S/ 442 neto) | **Break-even mensual: Mes 22–24** (empeora vs. v1:
era Mes 18–20) | Margen bruto anual: 52.3%

> Con 8 clientes el margen bruto mensual (S/ 1,730) cubre apenas el 59% de los costos fijos.
> El escenario MÍNIMO **no llega a break-even dentro del Año 1 ni del Año 2 sin subir el ritmo
> de captación**: necesita ~16 clientes con este mix.

---

### 3.2 Escenario MEDIO — Progresión Mensual

| Mes | Mix | Ingresos c/IGV | Ing. neto | COGS | M. Bruto | C. Fijos | **EBITDA** | **Acumulado** |
|-----|-----|------|------|------|------|------|------|------|
| 1 | 1S+1C | S/ 578 | S/ 490 | S/ 250 | S/ 240 | S/ 2,945 | -S/ 2,705 | -S/ 2,705 |
| 2 | 2S+2C | S/ 1,156 | S/ 980 | S/ 500 | S/ 480 | S/ 2,945 | -S/ 2,465 | -S/ 5,170 |
| 3 | 2S+3C+1P | S/ 2,254 | S/ 1,910 | S/ 940 | S/ 970 | S/ 2,945 | -S/ 1,975 | -S/ 7,145 |
| 4 | 2S+5C+1P | S/ 3,052 | S/ 2,586 | S/ 1,228 | S/ 1,358 | S/ 2,945 | -S/ 1,587 | -S/ 8,732 |
| 5 | 1S+6C+2P+1E | S/ 5,270 | S/ 4,466 | S/ 2,246 | S/ 2,220 | S/ 2,945 | -S/ 725 | -S/ 9,457 |
| 6 | 1S+7C+2P+1E | S/ 5,669 | S/ 4,804 | S/ 2,390 | S/ 2,414 | S/ 3,800 ↑ | -S/ 1,386 | -S/ 10,843 |
| 7 | 1S+8C+3P+1E | S/ 6,767 | S/ 5,735 | S/ 2,830 | S/ 2,905 | S/ 3,800 | -S/ 895 | -S/ 11,738 |
| 8 | 1S+8C+4P+1E | S/ 7,466 | S/ 6,327 | S/ 3,126 | S/ 3,201 | S/ 3,800 | -S/ 599 | **-S/ 12,337** ⚠️ |
| 9 | 1S+9C+4P+2E | S/ 9,164 | S/ 7,766 | S/ 3,954 | S/ 3,812 | S/ 3,800 | **+S/ 12** ✅ | -S/ 12,325 |
| 10 | 1S+10C+5P+2E | S/ 10,262 | S/ 8,697 | S/ 4,394 | S/ 4,303 | S/ 3,800 | +S/ 503 | -S/ 11,822 |
| 11 | 1S+11C+5P+2E | S/ 10,661 | S/ 9,035 | S/ 4,538 | S/ 4,497 | S/ 3,800 | +S/ 697 | -S/ 11,125 |
| 12 | 1S+11C+5P+3E | S/ 11,960 | S/ 10,136 | S/ 5,222 | S/ 4,914 | S/ 3,800 | +S/ 1,114 | **-S/ 10,011** |

**ARPU mes 12:** S/ 598 c/IGV (S/ 507 neto) | **Break-even mensual: Mes 9** ✅ (pero por sólo
S/ 12) | **Break-even acumulado: Mes 18–20** (v1 decía Mes 14–15) | Margen bruto anual: 49.8%

> La flecha ↑ en C. Fijos (Mes 6) indica el salto de escala al superar los 10 clientes activos.
> Adelanta un mes respecto de la v1 porque las cohortes de STARTER convierten a COMERCIAL antes.

> ⚠️ **CAMBIO DE CONCLUSIÓN — el déficit máximo acumulado es S/ 12,337 (Mes 8), por encima del
> capital disponible de S/ 10,700.** En la v1 el máximo era S/ 8,570 y el escenario MEDIO se
> declaraba autofinanciable. **Ya no lo es.** Detalle en §5.2 y §8.

---

### 3.3 Escenario MÁXIMO — Progresión Mensual

| Mes | Mix | Ingresos c/IGV | Ing. neto | COGS | M. Bruto | C. Fijos | **EBITDA** | **Acumulado** |
|-----|-----|------|------|------|------|------|------|------|
| 1 | 2S+2C+1P | S/ 1,855 | S/ 1,572 | S/ 796 | S/ 776 | S/ 2,945 | -S/ 2,169 | -S/ 2,169 |
| 2 | 2S+3C+2P+1E | S/ 4,252 | S/ 3,603 | S/ 1,920 | S/ 1,683 | S/ 2,945 | -S/ 1,262 | -S/ 3,431 |
| 3 | 3S+4C+3P+1E | S/ 5,529 | S/ 4,686 | S/ 2,466 | S/ 2,220 | S/ 3,800 ↑ | -S/ 1,580 | **-S/ 5,011** |
| 4 | 1S+7C+4P+2E | S/ 8,366 | S/ 7,090 | S/ 3,666 | S/ 3,424 | S/ 3,800 | -S/ 376 | -S/ 5,387 ⚠️ |
| 5 | 2S+8C+5P+2E | S/ 9,643 | S/ 8,172 | S/ 4,212 | S/ 3,960 | S/ 3,800 | **+S/ 160** ✅ | -S/ 5,227 |
| 6 | 1S+10C+6P+3E | S/ 12,260 | S/ 10,390 | S/ 5,374 | S/ 5,016 | S/ 3,800 | +S/ 1,216 | -S/ 4,011 |
| 7 | 2S+11C+7P+4E | S/ 14,836 | S/ 12,573 | S/ 6,604 | S/ 5,969 | S/ 3,800 | +S/ 2,169 | -S/ 1,842 |
| 8 | 1S+13C+9P+5E | S/ 18,152 | S/ 15,383 | S/ 8,062 | S/ 7,321 | S/ 5,200 ↑ | +S/ 2,121 | **+S/ 279** ✅ |
| 9 | 2S+14C+10P+5E | S/ 19,429 | S/ 16,465 | S/ 8,608 | S/ 7,857 | S/ 5,200 | +S/ 2,657 | +S/ 2,936 |
| 10 | 1S+16C+11P+6E | S/ 22,046 | S/ 18,683 | S/ 9,770 | S/ 8,913 | S/ 5,200 | +S/ 3,713 | +S/ 6,649 |
| 11 | 1S+17C+13P+7E | S/ 25,142 | S/ 21,307 | S/ 11,190 | S/ 10,117 | S/ 5,200 | +S/ 4,917 | +S/ 11,566 |
| 12 | 19C+14P+7E | S/ 26,460 | S/ 22,424 | S/ 11,668 | S/ 10,756 | S/ 5,200 | +S/ 5,556 | **+S/ 17,122** |

**ARPU mes 12:** S/ 662 c/IGV (S/ 561 neto) | **Break-even mensual: Mes 5** ✅ (v1: Mes 4) |
**Break-even acumulado: Mes 8** ✅ (v1: Mes 6) | Margen bruto anual: 47.8%

> Déficit máximo acumulado: S/ 5,387 (Mes 4). **Sigue siendo autofinanciable** con S/ 10,700,
> con holgura. Es el único de los tres escenarios que no cambia de conclusión.

---

## 4. Comparativo de los Tres Escenarios — Año 1

### 4.1 Resumen Financiero Anual

| Métrica | **MÍNIMO** | **MEDIO** | **MÁXIMO** |
|---|---|---|---|
| Clientes al cierre Mes 12 | 8 | 20 | 40 |
| **Ingresos anuales (c/IGV, facturado)** | **S/ 26,518** | **S/ 74,259** | **S/ 167,970** |
| **Ingresos anuales NETOS (÷ 1.18)** | **S/ 22,473** | **S/ 62,931** | **S/ 142,347** |
| IGV trasladado a SUNAT (no es ingreso) | S/ 4,045 | S/ 11,328 | S/ 25,623 |
| COGS anuales | S/ 10,722 | S/ 31,618 | S/ 74,336 |
| Margen bruto anual | S/ 11,751 | S/ 31,313 | S/ 68,011 |
| Margen bruto (% sobre neto) | 52.3% | 49.8% | 47.8% |
| Costos fijos anuales | S/ 35,340 | S/ 41,325 | S/ 50,890 |
| **EBITDA acumulado Año 1** | **-S/ 23,590** | **-S/ 10,011** | **+S/ 17,122** |
| Déficit máximo acumulado | S/ 23,590 (M12) | **S/ 12,337 (M8)** | S/ 5,387 (M4) |
| ARPU en Mes 12 (c/IGV) | S/ 522 | S/ 598 | S/ 662 |
| Break-even mensual | Mes 22–24 | **Mes 9** | **Mes 5** |
| Break-even acumulado | Mes 32+ | Mes 18–20 | **Mes 8** |
| **¿Cabe en S/ 10,700?** | ❌ No | ❌ **No (v1 decía que sí)** | ✅ Sí |

> **Comparación con la v1.** El margen bruto anual cae de ~56–58% a ~48–52% por dos motivos
> acumulativos: el paso a ingreso neto (–15% relativo) y el PSE/OSE SUNAT en los cuatro planes.
> Los ingresos nominales suben (precios más altos + más COMERCIAL por la conversión de STARTER),
> pero no lo suficiente para compensar. El EBITDA de MÁXIMO cae de +S/ 36,556 a +S/ 17,122.

### 4.2 ARPU Mínimo Necesario para Sostenibilidad *(corregido en v2)*

> 🔧 **Corrección de método.** La v1 de esta tabla igualaba **ingresos = costos fijos**, lo que
> ignora por completo el COGS y da un break-even artificialmente bajo. El break-even real exige
> **margen bruto = costos fijos**:
>
> ```
> ARPU_neto  = costos_fijos / (n_clientes × margen_bruto_%)
> ARPU_c/IGV = ARPU_neto × 1.18
> ```
>
> La v1 además usaba S/ 2,945 de costo fijo para todos los tramos, incluso para 11, 15 y 20
> clientes, donde el tramo correcto es S/ 3,800. Los dos errores empujaban en la misma
> dirección: subestimar cuánto hay que cobrar.

*Margen bruto blended de referencia: **50%**, consistente con un mix COMERCIAL/PROFESSIONAL
dominante (el mix del Mes 12 del escenario MEDIO da 48.5%).*

| N° Clientes | C. Fijos del tramo | **ARPU neto B/E** | **ARPU c/IGV B/E** | ¿Alcanzable con la grilla? |
|---|---|---|---|---|
| 6 | S/ 2,945 | S/ 982 | **S/ 1,158** | ❌ Sólo con 6 EMPRESARIAL |
| 8 | S/ 2,945 | S/ 736 | **S/ 869** | ❌ Exige mix mayoritario EMPRESARIAL |
| 10 | S/ 2,945 | S/ 589 | **S/ 695** | ⚠️ Todos PROFESSIONAL, justo al límite |
| 11 | S/ 3,800 | S/ 691 | **S/ 815** | ❌ Por encima de PROFESSIONAL (S/ 699) |
| 15 | S/ 3,800 | S/ 507 | **S/ 598** | ⚠️ Exige mix fuerte C+P, sin STARTER |
| 20 | S/ 3,800 | S/ 380 | **S/ 448** | ✅ Cualquier mix con mayoría COMERCIAL |
| 25 | S/ 3,800 | S/ 304 | **S/ 359** | ✅ Holgado |
| 30 | S/ 5,200 | S/ 347 | **S/ 409** | ✅ Holgado |
| 40 | S/ 5,200 | S/ 260 | **S/ 307** | ✅ Muy holgado |

> **Punto de inflexión real: 16–17 clientes con ARPU de S/ 554 c/IGV (S/ 470 neto).**
> Resolviendo `n × (554 / 1.18) × 0.50 = 3,800` da n = 16.2.
>
> **La v1 afirmaba "11 clientes con ARPU S/ 268". Ese número era falso por partida doble:**
> a 11 clientes el costo fijo es S/ 3,800 (no S/ 2,945) y el ARPU necesario es **S/ 815 c/IGV**,
> más caro que el plan PROFESSIONAL. Con 11 clientes el negocio sólo llega a break-even si
> casi todos son EMPRESARIAL. Planificar con S/ 268 llevaba a subestimar la necesidad de caja
> en más de 3x.

**Sensibilidad del punto de inflexión al mix** (costos fijos S/ 3,800, ARPU neto constante de
S/ 470; sólo varía el margen blended según el mix):

| Mix dominante | Margen blended | Clientes necesarios para B/E |
|---|---|---|
| Mayoría STARTER | 30% | **27 clientes** |
| Balanceado S+C+P | 45% | 18 clientes |
| **COMERCIAL/PROFESSIONAL (referencia)** | **50%** | **16–17 clientes** |
| Mayoría COMERCIAL | 57% | 14 clientes |

> Ésta es la justificación numérica del tope de 3 meses de STARTER: un portafolio con mayoría
> STARTER necesita **27 clientes** para el mismo break-even que uno con mayoría COMERCIAL
> alcanza con **14** — y eso *sobreestimando* a STARTER, porque la tabla mantiene el ARPU en
> S/ 470 cuando un STARTER real aporta S/ 152 netos. Con ARPU realista, un portafolio mayoría
> STARTER simplemente no llega nunca a break-even.

---

## 5. Métricas de Retorno

### 5.1 Break-even Point

| | **MÍNIMO** | **MEDIO** | **MÁXIMO** |
|---|---|---|---|
| Mes en que EBITDA mensual ≥ 0 | Mes 22–24 | **Mes 9** | **Mes 5** |
| N° de clientes en ese momento | ~16 | 16 | 17 |
| Revenue mensual c/IGV en break-even | ~S/ 8,900 | S/ 9,164 | S/ 9,643 |
| Mix en el break-even | 60% COMERCIAL | 56% COMERCIAL | 47% COMERCIAL |

> Los tres escenarios convergen al mismo punto de inflexión: **16–17 clientes y ~S/ 9,000/mes
> facturados**. Lo que cambia entre escenarios no es el umbral sino cuándo se alcanza, y cuánta
> caja se quema en el camino.

### 5.2 ROI a 6 y 12 Meses

Sobre inversión inicial de **S/ 10,700**:

| Período | **MÍNIMO** | **MEDIO** | **MÁXIMO** |
|---|---|---|---|
| EBITDA acumulado Mes 6 | -S/ 14,919 | -S/ 10,843 | -S/ 4,011 |
| **ROI 6 meses** | **-139%** | **-101%** | **-37%** |
| EBITDA acumulado Mes 12 | -S/ 23,590 | -S/ 10,011 | +S/ 17,122 |
| **ROI 12 meses** | **-220%** | **-94%** | **+160%** |
| Déficit máximo acumulado | S/ 23,590 (M12) | **S/ 12,337 (M8)** | S/ 5,387 (M4) |
| Capital adicional requerido | **S/ 12,890+** | **S/ 1,637+** ⚠️ | S/ 0 ✅ |

> ⚠️ **CAMBIO DE CONCLUSIÓN RESPECTO DE LA v1 — el Escenario MEDIO dejó de ser
> autofinanciable.** La v1 declaraba: *"El Escenario Medio es autosuficiente con S/ 10,700: su
> déficit máximo acumulado es S/ 8,570 (Mes 8), dentro del presupuesto disponible."*
> Con el unit economics corregido, **el déficit máximo del Escenario MEDIO es S/ 12,337 en el
> Mes 8: S/ 1,637 por encima del capital disponible.** Con cualquier margen de seguridad
> razonable, el requerimiento real es de **S/ 14,000–15,000**.
>
> El punto de quiebre está en los meses 6–8: el salto de costos fijos a S/ 3,800 llega en el
> Mes 6 (un mes antes que en la v1, porque las cohortes de STARTER convierten a COMERCIAL) y el
> EBITDA no cruza a positivo hasta el Mes 9. Son tres meses seguidos quemando caja con la
> estructura de costos ya escalada.
>
> El ROI negativo en MÍNIMO y MEDIO no equivale a fracaso comercial, sino a consumo de capital
> semilla mientras se construye la base de clientes. Pero en MEDIO ese consumo **ahora excede
> la caja disponible**, y eso sí es un riesgo de solvencia, no de rentabilidad.

**Tres formas de cerrar la brecha de S/ 1,637 sin capital adicional** (ordenadas por
disponibilidad — todas son palancas internas, ninguna requiere inversores):

| Palanca | Efecto sobre el déficit máximo |
|---|---|
| Diferir el salto de costos fijos del Mes 6 al Mes 8 (mantener soporte freelance parcial) | ~S/ 1,700 menos de quema |
| **Vender DESPEGUE 12 a los STARTER de los meses 1–6** (S/ 3,300 c/IGV prepagados) | **Adelanta caja, no cambia EBITDA. Cuantificado en §5.2.1** |
| Fundador sin salario en los meses 6–8 (S/ 1,800/mes) | ~S/ 5,400 menos de quema |

---

### 5.2.1 DESPEGUE 12 como palanca de caja *(nuevo, julio 2026)*

La palanca #2 de la tabla anterior —"cobrar planes anuales adelantados"— era hasta ahora un
**esfuerzo comercial excepcional**: convencer a un cliente de pagar S/ 3,828 de una vez es una
venta distinta, que no siempre se consigue y que no se puede planificar. Con DESPEGUE 12 pasa a
ser **el producto por defecto del segmento pequeño**, que es justamente el segmento que llega en
los meses 1–6. Deja de ser una excepción que se espera y pasa a ser una casilla del contrato.

#### ⚠️ Antes de los números: esto mueve CAJA, no EBITDA

Es el punto donde más fácil se confunde un lector, así que va explícito:

- El ingreso prepagado es **ingreso diferido**: contablemente se reconoce **1/12 por mes** durante
  los 12 meses del contrato. **Ninguna celda de EBITDA de las tablas §3.1–3.3 cambia.**
- Por lo tanto **el break-even mensual del Escenario MEDIO sigue siendo el Mes 9**, y el
  break-even acumulado sigue en el Mes 18–20. DESPEGUE 12 **no adelanta la rentabilidad ni un
  día**.
- Lo único que cambia —y es lo que hace falta— es **cuándo entra el dinero al banco**. El valle
  de caja de los meses 6–8 se rellena con dinero cobrado en los meses 1–6.
- Como el margen del ciclo (42%) queda entre el de STARTER (30%) y el de COMERCIAL (57%), el
  efecto sobre el EBITDA anual es de **segundo orden y ligeramente negativo**: el descuento de
  S/ 828 c/IGV (S/ 701 netos) por cliente se reconoce repartido en 12 meses.

> **Nota de convención necesaria.** Hasta ahora este documento usaba el **EBITDA acumulado** como
> proxy del saldo de caja y lo comparaba contra los S/ 10,700 de capital. Con contratos
> prepagados las dos curvas dejan de coincidir. De aquí en adelante: **"déficit máximo acumulado"
> = curva de EBITDA** (S/ 12,337 en el Mes 8, sin cambios) y **"valle de caja" = curva de
> tesorería**, que es la que hay que comparar contra el capital disponible. Los números de abajo
> operan sobre la segunda.

#### Cuánta caja adelanta un DESPEGUE 12 según el mes en que se firma

Un cliente que en la ruta mensual habría pagado mes a mes, contratado como DESPEGUE 12 en el mes
*m*, deja los S/ 3,300 completos en el mes *m*. Lo que interesa es cuánto más hay en caja **al
corte del Mes 8**, que es donde está el valle:

| Mes de la firma | Cobrado ruta mensual hasta M8 (c/IGV) | Cobrado con Despegue 12 | Diferencia c/IGV | **Caja neta adelantada (÷1.18)** |
|---|---|---|---|---|
| Mes 1 | 3S + 5C = S/ 2,532 | S/ 3,300 | S/ 768 | **S/ 651** |
| Mes 2 | 3S + 4C = S/ 2,133 | S/ 3,300 | S/ 1,167 | **S/ 989** |
| Mes 3 | 3S + 3C = S/ 1,734 | S/ 3,300 | S/ 1,566 | **S/ 1,327** |
| Mes 4 | 3S + 2C = S/ 1,335 | S/ 3,300 | S/ 1,965 | **S/ 1,665** |
| Mes 5 | 3S + 1C = S/ 936 | S/ 3,300 | S/ 2,364 | **S/ 2,003** |
| Mes 6 | 3S = S/ 537 | S/ 3,300 | S/ 2,763 | **S/ 2,342** |

*La columna neta descuenta el IGV, que se recauda pero se traslada a SUNAT y no queda en caja.
El COGS se devenga igual en los dos casos, así que se cancela: la diferencia es puramente de
timing de ingreso.*

**Cuanto más tarde se firma dentro de la ventana, más caja adelanta** — porque menos meses
habría cobrado igual la ruta mensual. Es contraintuitivo y es correcto.

> **Comparación con la palanca original.** Un COMERCIAL anual (S/ 3,828) firmado en el Mes 3
> adelanta S/ 1,434 c/IGV (S/ 1,215 netos) sobre su propio contrafactual de S/ 2,394. Un
> DESPEGUE 12 firmado el mismo mes adelanta **S/ 1,566 c/IGV (S/ 1,327 netos)** pese a tener un
> ticket menor: el contrafactual que sustituye (STARTER a S/ 179) es mucho más pobre. **El
> puente adelanta más caja que el plan anual grande, y se vende a un cliente que sí lo firma.**

#### Cuántos puentes cierran la brecha de S/ 1,637

| Puentes vendidos en meses 1–6 | Caja neta adelantada | Valle de caja resultante | ¿Cabe en S/ 10,700? |
|---|---|---|---|
| 0 (statu quo) | S/ 0 | S/ 12,337 | ❌ Faltan S/ 1,637 |
| 1, firmado en M1–M3 | S/ 651 – 1,327 | S/ 11,686 – 11,010 | ❌ Insuficiente |
| **1, firmado en M4 o después** | **S/ 1,665 – 2,342** | **S/ 10,672 – 9,995** | ✅ **Sí** (M4: por sólo S/ 28) |
| **2, en cualquier mes salvo ambos en M1** | **S/ 1,640 – 4,684** | **S/ 10,697 – 7,653** | ✅ **Sí** |
| **3, en cualquier mes** | **S/ 1,953 – 7,026** | **S/ 10,384 – 5,311** | ✅ **Sí, siempre** |

**Respuesta operativa: 2 DESPEGUE 12 vendidos en los meses 1–6.** Un solo puente alcanza si se
firma del Mes 4 en adelante, pero por S/ 28 de holgura: no es un plan, es una casualidad. **Tres
puentes cierran la brecha en cualquier calendario**, incluso en el peor caso de que los tres se
firmen en el Mes 1.

#### Qué pasa si los STARTER del Escenario MEDIO entran por el puente

No hace falta inventar clientes nuevos: los candidatos ya están en el mix del escenario. Con la
regla de cohortes (un STARTER captado en el mes *m* aparece como **S** en *m, m+1, m+2*), los
mixes de §3.2 implican estas **captaciones** de STARTER:

| Mes | Mix del escenario | STARTER captados ese mes |
|---|---|---|
| 1 | 1S+1C | **1** |
| 2 | 2S+2C | **1** |
| 3 | 2S+3C+1P | 0 |
| 4 | 2S+5C+1P | **1** |
| 5 | 1S+6C+2P+1E | 0 |
| 6 | 1S+7C+2P+1E | 0 |

**El Escenario MEDIO capta exactamente 3 clientes STARTER en la ventana de los meses 1–6**
(en los meses 1, 2 y 4). Ése es todo el universo disponible para la palanca sin cambiar el
supuesto de tracción:

| Adopción del puente | Clientes | Caja neta adelantada | **Valle de caja en el Mes 8** | Holgura sobre S/ 10,700 |
|---|---|---|---|---|
| 0% (statu quo) | — | S/ 0 | S/ 12,337 | **−S/ 1,637** ❌ |
| 33% (sólo el del M1) | M1 | S/ 651 | S/ 11,686 | −S/ 986 ❌ |
| 33% (sólo el del M4) | M4 | S/ 1,665 | S/ 10,672 | +S/ 28 ⚠️ |
| **67%** | M2 + M4 | S/ 2,654 | **S/ 9,683** | **+S/ 1,017** ✅ |
| **100%** | M1 + M2 + M4 | **S/ 3,305** | **S/ 9,032** | **+S/ 1,668** ✅ |

**Conclusión: con que 2 de los 3 STARTER del Escenario MEDIO entren por DESPEGUE 12 en vez de
por la ruta mensual, el caso base vuelve a caber en los S/ 10,700 con S/ 1,017 de colchón.** Con
los 3 —que es el resultado esperable si el puente es la oferta por defecto para ese segmento— el
colchón sube a **S/ 1,668** y el valle baja a **S/ 9,032**.

Es la única de las tres palancas de §5.2 que **no exige renunciar a nada**: no difiere la
contratación de soporte (que ya hace falta con 11 clientes) ni deja al fundador sin sueldo justo
en los meses de más trabajo. Se paga con S/ 828 de descuento por cliente, que se devengan
repartidos en 12 meses.

#### Los dos límites de esta palanca, dichos sin adorno

1. **Se agota con el tamaño de la cohorte.** Son 3 clientes en 6 meses. La palanca aporta
   S/ 3,305 como máximo y no escala más sin captar más clientes pequeños.
2. **El efecto se revierte al final del ciclo.** El puente adelanta caja mientras la ruta mensual
   todavía no ha cobrado; hacia el **Mes 10** la ruta mensual acumulada alcanza y supera los
   S/ 3,300 (537 + 7 × 399 = S/ 3,330), y a los 12 meses el puente queda S/ 828 c/IGV por debajo
   — el descuento entregado. **Pero para entonces el problema ya no existe:** desde el Mes 9 el
   EBITDA del Escenario MEDIO es positivo y el valle quedó atrás. La palanca sostiene la caja
   exactamente en la ventana de los meses 6–9, que es donde el modelo se rompe, y cobra el precio
   del descuento cuando ya hay margen para pagarlo.

> **Lo que esta palanca NO hace, por si quedara duda:** no mejora el EBITDA, no adelanta el
> break-even del Mes 9, no reduce los costos fijos ni cambia el requerimiento de 16–17 clientes
> de §4.2 y §5.1. **Resuelve un problema de tesorería, no de rentabilidad.** El requerimiento de
> capital "con margen de seguridad razonable" de S/ 14,000–15,000 sigue siendo la recomendación
> prudente; lo que DESPEGUE 12 hace es que **no sea indispensable**.

### 5.3 Proyección Año 2

*Recalculada sobre ingreso neto con la grilla v2. Los importes de ingresos son con IGV.*

| | **MÍNIMO** | **MEDIO** | **MÁXIMO** |
|---|---|---|---|
| Clientes proyectados Mes 24 | 12 | 35 | 60 |
| Mix de referencia Mes 24 | 8C+3P+1E | 1S+19C+10P+5E | 1S+28C+22P+9E |
| Ingresos mensuales Mes 24 (c/IGV) | ~S/ 6,600 | ~S/ 21,200 | ~S/ 38,400 |
| Margen bruto mensual Mes 24 | ~S/ 2,860 | ~S/ 8,780 | ~S/ 15,750 |
| Costos fijos del tramo | S/ 3,800 | S/ 5,200 | S/ 7,500 |
| **EBITDA mensual Mes 24** | **~-S/ 940** ❌ | ~+S/ 3,580 | ~+S/ 8,250 |
| **Ganancia neta acumulada Año 2** | **~-S/ 11,000** ❌ | **~+S/ 28,000** | **~+S/ 83,000** |

> **Cambio de conclusión en MÍNIMO:** la v1 proyectaba que el Año 2 cerraba levemente en
> positivo (~S/ 1,200). Con el modelo corregido, **MÍNIMO sigue perdiendo dinero en el Mes 24**
> con 12 clientes: necesita ~16 para cruzar. Es un escenario de fracaso, no de crecimiento lento.
>
> MEDIO y MÁXIMO también bajan fuerte respecto de la v1 (eran ~S/ 60,000 y ~S/ 150,000), pero
> mantienen el signo: ambos son negocios rentables en Año 2.

---

## 6. Margen de Beneficio Neto por Usuario

*Todas las contribuciones se calculan sobre el ingreso neto (precio ÷ 1.18).*

### 6.1 Contribución Neta a Escala de 20 Clientes

*Costo fijo asignado por cliente: S/ 3,800 / 20 = **S/ 190***

| Plan | Precio c/IGV | Ingreso neto | LCOGS | C. Fijos asig. | **Margen neto** | **% s/ neto** |
|---|---|---|---|---|---|---|
| STARTER | S/ 179 | S/ 152 | S/ 106 | S/ 190 | **-S/ 144** | -95% |
| **DESPEGUE 12** *(promedio de los 12 meses)* | S/ 275 | S/ 233 | S/ 135 | S/ 190 | **-S/ 92** | -39.5% |
| COMERCIAL | S/ 399 | S/ 338 | S/ 144 | S/ 190 | **+S/ 4** | +1.2% |
| PROFESSIONAL | S/ 699 | S/ 592 | S/ 296 | S/ 190 | **+S/ 106** | +17.9% |
| EMPRESARIAL | S/ 1,299 | S/ 1,101 | S/ 684 | S/ 190 | **+S/ 227** | +20.6% |

### 6.2 Contribución Neta a Escala de 40 Clientes

*Costo fijo asignado por cliente: S/ 5,200 / 40 = **S/ 130***

| Plan | Precio c/IGV | Ingreso neto | LCOGS | C. Fijos asig. | **Margen neto** | **% s/ neto** |
|---|---|---|---|---|---|---|
| STARTER | S/ 179 | S/ 152 | S/ 106 | S/ 130 | **-S/ 84** | -55% |
| **DESPEGUE 12** *(promedio de los 12 meses)* | S/ 275 | S/ 233 | S/ 135 | S/ 130 | **-S/ 32** | -13.7% |
| COMERCIAL | S/ 399 | S/ 338 | S/ 144 | S/ 130 | **+S/ 64** | +18.9% |
| PROFESSIONAL | S/ 699 | S/ 592 | S/ 296 | S/ 130 | **+S/ 166** | +28.0% |
| EMPRESARIAL | S/ 1,299 | S/ 1,101 | S/ 684 | S/ 130 | **+S/ 287** | +26.1% |

### 6.3 Insights Clave del Análisis

**1. STARTER es un lead magnet caro, no una fuente de ingresos.**
Pierde S/ 144/mes por cliente a escala de 20 y S/ 84/mes a escala de 40. Su contribución bruta
total en los 3 meses de vida es de **S/ 138**, contra un CAC blended de S/ 600. **No puede
venderse por outbound ni por publicidad pagada** (ver §2.4): sólo por referidos o inbound, y
aun así se justifica únicamente por la conversión a COMERCIAL. El tope de 3 meses acota la
pérdida a S/ 462 por cliente en vez de dejarla correr indefinidamente.

**1-bis. DESPEGUE 12 no vuelve rentable al cliente pequeño — lo vuelve financiable.**
Promediado sobre los 12 meses sigue en negativo a escala de 20 clientes (**−S/ 92/mes**), pero es
**S/ 52/mes menos malo que STARTER** y a 40 clientes casi cierra (−S/ 32 contra −S/ 84). La
diferencia real no está en el margen mensual sino en tres cosas que las tablas de arriba no
capturan: **(a)** los S/ 2,797 netos entran en el mes 1 y cubren el CAC de inmediato; **(b)** el
cliente está contratado 12 meses, no 3, así que el margen se cobra completo y no depende de una
conversión `[dato a validar]`; **(c)** los meses 4 a 12 rinden como COMERCIAL en límites y en
costo. **Sigue sin ser el plan que paga la operación** —eso lo hacen PROFESSIONAL y
EMPRESARIAL—, pero deja de ser una fuga y pasa a ser una fuente de caja anticipada. Ver §5.2.1.

**2. COMERCIAL es el motor de volumen — pero ya no es rentable a 20 clientes.**
🔻 **Cambio importante respecto de la v1.** Con el ingreso neto y el PSE/OSE SUNAT incluidos, a
escala de 20 clientes COMERCIAL aporta apenas **+S/ 4/mes de margen neto (1.2%)**, no el
+S/ 65 (17.6%) que decía la v1. Recién a 40 clientes llega a +S/ 64 (18.9%). En la práctica:
**COMERCIAL financia el crecimiento pero no lo paga; hasta pasar los ~25 clientes, la operación
la sostienen PROFESSIONAL y EMPRESARIAL.** Sigue siendo el mejor margen *bruto* de la grilla
(57%) y el destino natural del upgrade de STARTER, pero no puede ser el único plan del mix.

**3. PROFESSIONAL sigue siendo el plan estrella.**
+17.9% a +28.0% de margen neto, payback de CAC en 2.0 meses y LTV:CAC de 16.3x. Un cliente
PROFESSIONAL equivale en contribución neta a 26 clientes COMERCIAL a escala de 20, y a 2.6 a
escala de 40. La facturación electrónica SUNAT con 2,000 CPE incluidos crea un costo de cambio
alto — mover la facturación de proveedor es un trámite real ante SUNAT — que sostiene el churn
de 3%/mes.

**4. EMPRESARIAL aporta la mayor contribución absoluta con el peor margen porcentual.**
+S/ 227 a +S/ 287/mes de margen neto, pero sólo 38% de margen bruto: tokens IA (S/ 257) y
soporte (S/ 200) se comen el 67% del LCOGS. **El tope de 5,000 consultas/mes es lo que hace el
plan modelable.** Sin ese tope, un cliente intensivo pasa de +S/ 417 a margen negativo sin
ninguna señal previa. Cualquier negociación de "consultas ilimitadas" en un contrato
EMPRESARIAL debe escalarse antes de firmarse.

---

## 7. Análisis de Sensibilidad

| Variable | Impacto en break-even mensual | Acción recomendada |
|---|---|---|
| **Conversión STARTER→COMERCIAL cae a 30%** | +3–4 meses al break-even | Es la variable más sensible del modelo v2. Instrumentar la métrica desde el día 1. **Mitigación parcial: DESPEGUE 12 elimina la decisión del mes 4 para quien lo contrata** (§2.3, §5.2.1) |
| Baja en el mes 4 por el salto de precio de +123% (S/ 179 → S/ 399) | Reduce el mix COMERCIAL y alarga el break-even | ✅ Mitigado para el segmento pequeño con DESPEGUE 12: el precio es parejo los 12 meses y el cambio de tramo ya está pagado |
| Caja insuficiente en los meses 6–8 (caso base) | No afecta el break-even; **puede detener la operación** | **2 DESPEGUE 12 vendidos en los meses 1–6** (§5.2.1), o S/ 3,000–4,000 de capital adicional |
| Churn PROFESSIONAL sube de 3% → 6% | +4–5 meses al break-even | Priorizar onboarding y soporte PROFESSIONAL |
| CAC sube de S/ 600 → S/ 1,000 | +2–3 meses al break-even | Activar programa de referidos desde el Mes 1 |
| ARPU real cae 20% (exceso de STARTER) | +5 meses al break-even | ✅ Ya mitigado: STARTER tiene tope contractual de 3 meses |
| **Costo por CPE del PSE/OSE sube 50%** | +1 mes al break-even | Nuevo riesgo v2: ahora el PSE/OSE lo cargan los 4 planes. Negociar tarifa por volumen antes de los 20 clientes |
| Un cliente EMPRESARIAL triplica su uso de IA | Margen de ese cliente pasa a negativo | ✅ Ya mitigado: tope de 5,000 consultas/mes + excedente por bloque |
| Costos IA suben 50% (Sonnet más caro) | +1–2 meses al break-even | Mantener Haiku en STARTER/COMERCIAL |
| Sube tipo de cambio a $1 = S/ 4.20 | +1 mes al break-even (infra más cara) | Monitorear; hedgear con facturación en soles |

---

## 8. Conclusiones y Recomendaciones Financieras

### Viabilidad del negocio

- **Escenario Mínimo:** ❌ Requiere capital adicional (~S/ 12,900+) y **no cruza break-even ni
  en el Mes 24**. La v1 proyectaba que el Año 2 cerraba levemente positivo; corregido el modelo,
  el Año 2 pierde ~S/ 11,000. Con 8–12 clientes el negocio no existe: hacen falta ~16. Viable
  solo si el fundador no cobra salario durante 24 meses y el costo fijo baja a ~S/ 1,200/mes.
- **Escenario Medio:** ⚠️ **YA NO ES AUTOFINANCIABLE con S/ 10,700.** El déficit máximo
  acumulado es **S/ 12,337 en el Mes 8**, S/ 1,637 por encima del capital disponible. Requiere
  **S/ 14,000–15,000** con margen de seguridad, o aplicar una de las palancas de §5.2 (diferir
  el salto de costos fijos, prevender planes anuales, o suspender el salario del fundador en los
  meses 6–8). Rentable desde el Mes 9, recuperación del capital hacia el Mes 18–20.
  **Atenuante desde julio 2026 (§5.2.1):** con **2 de los 3 STARTER de los meses 1–6 contratados
  como DESPEGUE 12**, el valle de caja del Mes 8 baja de S/ 12,337 a **S/ 9,683** y el caso base
  vuelve a caber en los S/ 10,700 con S/ 1,017 de colchón. Con los 3, el valle es **S/ 9,032**.
  Es una solución de **tesorería**: el EBITDA y el break-even del Mes 9 no se mueven.
- **Escenario Máximo:** ✅ Break-even acumulado en Mes 8 y +S/ 17,122 de EBITDA en Año 1
  (la v1 decía Mes 6 y +S/ 36,556). Sigue siendo autofinanciable con holgura: déficit máximo
  S/ 5,387. Requiere captación agresiva (3+ clientes/mes).

> **La conclusión que más importa de esta revisión:** con la grilla v2 y el unit economics
> corregido, **el caso base (MEDIO) ya no cabe en el capital de S/ 10,700**. No es un problema
> de rentabilidad — MEDIO es rentable desde el Mes 9 y cierra el Año 2 con ~S/ 28,000 — sino de
> caja en los meses 6 a 8. Se resuelve con S/ 3,000–4,000 adicionales o con cualquiera de las
> tres palancas internas de §5.2, pero **hay que resolverlo antes de lanzar**, no en el Mes 7.
>
> **La forma más barata de resolverlo es comercial, no financiera:** convertir en DESPEGUE 12 a
> los clientes pequeños que de todos modos iban a entrar por STARTER. No cuesta capital, no
> difiere contrataciones necesarias, no toca el sueldo del fundador. Cuesta S/ 828 de descuento
> por cliente, devengados en 12 meses, y a cambio elimina el riesgo de baja del mes 4 en ese
> segmento. Ver §5.2.1.

### Palancas financieras prioritarias

| Palanca | Impacto | Urgencia |
|---|---|---|
| Captar PROFESSIONAL en vez de STARTER | **+S/ 250 neto/cliente/mes** (a 20 y a 40 clientes) | Alta |
| Cerrar la brecha de caja de los meses 6–8 (§5.2) | Evita quedarse sin capital en el caso base | **Crítica** |
| Medir la conversión STARTER→COMERCIAL | Variable más sensible del modelo; hoy es `[dato a validar]` | **Crítica** |
| Prohibir STARTER en outbound y en ads pagados | Evita S/ 262–1,062 de pérdida por cliente | Alta |
| Bajar CAC via referidos a S/ 300 | Duplica rentabilidad del upsell | Alta |
| Retener clientes PROFESSIONAL (churn <3%) | +S/ 4,800 LTV por cliente (33 vs 17 meses de vida) | Alta |
| Diferir el salto de costos fijos hasta 13–14 clientes | ~S/ 1,700 menos de quema en el caso base | Alta |
| **Ofrecer DESPEGUE 12 por defecto a todo prospecto de perfil STARTER** | **2 ventas en los meses 1–6 cierran la brecha de caja de S/ 1,637 (§5.2.1). Además sube el LTV de la ruta de S/ 138 a S/ 1,183 garantizados** | **Crítica** |
| Vender planes anuales adelantados (Comercial/Professional/Empresarial) | Adelanta 12 meses de caja con 20% de descuento | Media |

### Requerimiento de capital por escenario

| Escenario | Capital inicial necesario | ¿Suficiente con S/ 10,700? |
|---|---|---|
| MÍNIMO | S/ 28,000+ | ❌ Requiere financiamiento o 0 salario fundador por 24 meses |
| **MEDIO** | **S/ 14,000–15,000** | ⚠️ **NO — faltan S/ 1,637 sin margen de seguridad** |
| **MEDIO con 2–3 DESPEGUE 12 en los meses 1–6** | **S/ 10,700** | ✅ **Sí — valle de caja S/ 9,683 a S/ 9,032 (§5.2.1)** |
| MÁXIMO | S/ 6,000 | ✅ Break-even acumulado en Mes 8, sin consumir la reserva |

---

*Elaborado: Mayo 2026 · **Revisado y recalculado: Julio 2026 (v2, pre-lanzamiento)***  
*Supuestos: tipo de cambio S/ 3.80/$, **precios de lista CON IGV 18% incluido — todo el análisis***  
*corre sobre ingreso neto (precio ÷ 1.18)*, costos IA con tarifas Anthropic mayo 2026*  
*Grilla de precios: ver [`04_planes_precios.md`](04_planes_precios.md) (fuente de verdad)*

### Registro de correcciones de la v2

| # | Corrección | Efecto |
|---|---|---|
| 1 | §4.2 igualaba **ingresos = costos fijos**, ignorando el COGS. El break-even exige **margen bruto = costos fijos** | El "punto de inflexión" pasa de 11 clientes / ARPU S/ 268 a **16–17 clientes / ARPU S/ 554 c/IGV** |
| 2 | §4.2 usaba S/ 2,945 de costo fijo para 11, 15 y 20 clientes, cuando el tramo correcto es S/ 3,800 | Agravaba el error 1 en la misma dirección |
| 3 | El pie de página declaraba "sin IGV en precios", contradiciendo el tarifario | Todo el unit economics recalculado sobre ingreso neto: márgenes –15% relativo |
| 4 | PSE/OSE SUNAT no se cargaba a STARTER ni COMERCIAL | LCOGS S/ 76→106 y S/ 114→144 |
| 5 | STARTER modelado como plan permanente | Modelado como cohorte de 3 meses con conversión a COMERCIAL |
| 6 | La nota de §2.1 citaba Sonnet a ~$0.027/consulta, cifra que no reconcilia con sus propias líneas de costo (S/ 103 y S/ 257) | Corregida a ~$0.0135/consulta |
| 7 | EMPRESARIAL con consultas IA ilimitadas y PROFESSIONAL con SUNAT ilimitada | Topes de 5,000 consultas y 2,000 CPE: el margen deja de estar abierto |

### Actualización de julio 2026 — DESPEGUE 12

| # | Cambio | Efecto |
|---|---|---|
| 8 | Se incorpora **DESPEGUE 12** (S/ 3,300/año prepagados = S/ 275/mes) al unit economics: §2.1 con margen de ciclo **S/ 1,183 (42%)** y §2.3 con **LTV S/ 1,183 garantizado por contrato** | El umbral de renovación para llegar a LTV:CAC 3x baja de **~43% a ~16%** |
| 9 | La palanca #2 de §5.2 ("cobrar planes anuales adelantados") se cuantifica en la nueva **§5.2.1** | **2 puentes en los meses 1–6 cierran los S/ 1,637**; con los 3 STARTER del mix, el valle de caja pasa de S/ 12,337 a **S/ 9,032** |
| 10 | Se separa explícitamente **curva de EBITDA** de **curva de caja** — antes el documento usaba el EBITDA acumulado como proxy del saldo de tesorería | Con prepagos las dos curvas divergen. **El break-even mensual del Mes 9 no se mueve**: DESPEGUE 12 resuelve tesorería, no rentabilidad |
| 11 | Se elimina la referencia al plan "Starter anual S/ 143", incomercializable con un plan de 3 meses de vigencia | Sustituido por DESPEGUE 12 en `04_planes_precios.md` |
