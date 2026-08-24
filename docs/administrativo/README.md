# Documentos Administrativos — DistriBot

Carpeta con toda la documentación necesaria para la operación comercial del servicio.

---

## ⚡ CAMBIOS JULIO 2026 (pre-lanzamiento)

✅ **Nuevos precios vigentes** — STARTER S/ 179, COMERCIAL S/ 399, PROFESSIONAL S/ 699, EMPRESARIAL S/ 1,299  
✅ **SUNAT incluida en TODOS los planes** — desaparece el ADD-ON de S/ 100/mes; cada plan trae su cuota de comprobantes  
✅ **Precios con IGV incluido** — el precio de vitrina es el que se paga  
✅ **STARTER pasa a ser plan de entrada** — vigencia máxima 3 meses, luego continúa en Comercial  
✅ **Se retiran las promesas de "ilimitado" con costo variable** — Professional 2,000 CPE, Empresarial 5,000 consultas IA  
✅ **Sincronización .exe deja de venderse** — pasa a ser herramienta interna con la que el equipo ejecuta la migración de datos  
✅ **Se elimina la "instalación estándar" de S/ 150** — no existía como servicio real; queda un solo cargo único: migración de datos S/ 300  
✅ **Nace DESPEGUE 12** — contrato anual prepagado de S/ 3,300 (S/ 275/mes parejos): 3 meses con límites Starter + 9 con límites Comercial. Elimina el salto de +123% del mes 4, ahorra S/ 828 al cliente (20%) y adelanta 12 meses de caja  
✅ **Se elimina la fila "Starter anual S/ 143"** del tarifario — era contradictoria (Starter dura 3 meses, no admite contrato de 12). La reemplaza DESPEGUE 12  

---

## Planes vigentes (julio 2026) ✅ ACTUALIZADO

| Plan | Precio mensual | Precio anual (/mes) | CPE SUNAT | Perfil |
|---|---|---|---|---|
| **Starter** | S/ 179 | — *(ver Despegue 12)* | 100 | 1 sede, 2 usuarios, 1 agente (Logístico). **Máx. 3 meses**, luego Comercial |
| **Despegue 12** 🚀 | — *(sólo anual)* | **S/ 275** | 100 → 500 | Contrato anual prepagado **S/ 3,300**: 3 meses con límites Starter + 9 con límites Comercial. Sin salto de precio en el mes 4 |
| **Comercial** | S/ 399 | S/ 319 | 500 | 2 sedes, 5 usuarios, 2 agentes (Logístico+Comercial) |
| **Professional** | S/ 699 | S/ 559 | 2,000 | 5 sedes, 12 usuarios, 4 agentes IA, panel gerencia (⭐ plan ancla) |
| **Empresarial** | S/ 1,299 | S/ 1,039 | ilimitado | Sedes y usuarios ilimitados, 5 agentes, API, SLA 99%, onboarding |

Todos los precios **incluyen IGV 18%**.  
Migración de datos: **S/ 300** pago único (opcional, todos los planes). Es el único cargo único del catálogo.

**Sobre DESPEGUE 12:** no es un quinto nivel de producto, es la modalidad de contratación anual
de la ruta de entrada. Ruta mensual equivalente S/ 4,128 → precio anual S/ 3,300, **ahorro
S/ 828 (20%)**. Margen bruto 42% (S/ 1,183 sobre S/ 2,797 de ingreso neto). Se cobra 100%
adelantado y es la palanca #2 de cierre de brecha de caja del modelo financiero
(`08_modelo_financiero_proyeccion.md` §5.2). **Cuidado operativo:** el cambio de límites del
mes 4 es manual — está en el checklist 05.

## ADD-ONS disponibles

| Add-on | Precio | Aplica a | Límites |
|---|---|---|---|
| Consultas IA adicionales | S/ 29/mes | Todos | +500 consultas/mes |
| Sedes adicionales (+1) | S/ 39/mes | Todos | Por sede |
| Usuarios adicionales (+5) | S/ 25/mes | Todos | Por pack de 5 |
| Sonnet IA upgrade | S/ 150/mes | Professional | Mejor calidad de respuestas IA |
| Google Sheets sync | S/ 50/mes | Starter, Comercial | Sincronización automática |
| Capacitación extra (1h) | S/ 80 | Todos | Pago único, remota o presencial |
| Comprobante SUNAT extra | S/ 0.50 c/u | Todos | Sobre la cuota incluida del plan |

**Nota importante:** la facturación electrónica SUNAT ya no es un ADD-ON — viene incluida en los cuatro planes con la cuota de comprobantes indicada arriba.

## Documentos disponibles

| # | Archivo | Descripción | Estado |
|---|---|---|---|
| 01 | `01_contrato_servicio.md` | Contrato de prestación de servicios SaaS | ✅ **Actualizado julio 2026** — cláusula 2 con modalidad anual prepagada y mecánica de DESPEGUE 12 |
| 02 | `02_carta_bienvenida.md` | Plantilla de bienvenida para nuevos clientes | ✅ Vigente — personalizar por cliente |
| 03 | `03_guia_onboarding_cliente.md` | Guía paso a paso para el cliente | ✅ Actualizado mayo 2026 — nota sobre sincronización opcional |
| 04 | `04_planes_precios.md` | Referencia interna de planes y precios | ✅ **Actualizado julio 2026** — DESPEGUE 12, se elimina la fila Starter anual, márgenes |
| 05 | `05_checklist_alta_cliente.md` | Checklist operativo para dar de alta un cliente | ✅ **Actualizado julio 2026** — casillas de modalidad anual + bloque de cambio de tramo del mes 4 |
| 06 | `06_politica_privacidad.md` | **Stub** → la política vive en `frontend/legal/privacidad.html` y se publica en `/privacidad` | ✅ **Agosto 2026** — se eliminó la copia duplicada; el archivo solo apunta a la publicada |
| 07 | `07_sla_terminos_servicio.md` | **Stub** → el SLA vive en `frontend/legal/sla.html` y se publica en `/sla` | ✅ **Agosto 2026** — se eliminó la copia duplicada; conserva la tabla de cifras canónicas y las notas de operación interna |
| 08 | `08_modelo_financiero_proyeccion.md` | Modelo de proyección financiera y plan de inversión | ✅ **Actualizado julio 2026** — DESPEGUE 12 en unit economics, LTV y §5.2 (brecha de caja) |

## Pendientes antes del primer cliente

- [ ] Completar datos del proveedor (nombre, RUC, domicilio fiscal, email de privacidad distinto
      del de soporte, WhatsApp) en todos los documentos — bloqueado hasta que exista el SAC
- [ ] Anexo de encargo de tratamiento: respecto de los datos de los clientes finales del tenant,
      DistriBot es **encargado**, no responsable
- [ ] Reconstruir la limitación de responsabilidad con negociación individual acreditable
      (art. 1398 CC invalida las limitaciones en contratos de adhesión)
- [ ] Cláusulas ausentes: IA, fuerza mayor, régimen de terminación, brechas, responsabilidad
      tributaria del ADD-ON SUNAT, cesión, supervivencia, divisibilidad, notificaciones
- [ ] Inscripción del banco de datos ante la ANPDP
- [ ] Render y Supabase en plan pago **antes** de firmar el primer cliente: el uptime del SLA no
      se sostiene en free tier
- [ ] Revisión de un abogado colegiado sobre el paquete ya cerrado — una sola vez, al final
- [x] Decidir si la política de privacidad se publica en el sitio web — **sí**, está publicada en
      `/privacidad`, junto con `/terminos`, `/cookies` y `/sla`

## Flujo de alta de un nuevo cliente

```
1. Cliente interesado
   ↓
2. Enviar propuesta de planes (04)
   ↓
3. Firmar contrato (01)
   ↓
4. Recibir pago
   ↓
5. Ejecutar checklist de alta (05)
   ↓
6. Enviar carta de bienvenida + accesos (02)
   ↓
7. Enviar guía de onboarding + agente (03)
   ↓
8. Seguimiento a los 3 días
```
