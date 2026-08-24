# SLA Y TÉRMINOS DE SERVICIO — DISTRIBOT

*Última actualización: agosto 2026*

---

## ⚠️ Este documento ya no contiene el texto del SLA

El SLA es ahora un **documento público y versionado**, publicado en:

- **SLA:** https://distribot.onrender.com/sla — fuente: [`frontend/legal/sla.html`](../../frontend/legal/sla.html)
- **Términos y Condiciones:** https://distribot.onrender.com/terminos — fuente: [`frontend/legal/terminos.html`](../../frontend/legal/terminos.html)

Se eliminó la copia que vivía aquí porque era la causa raíz del problema que este documento
tenía: dos textos paralelos que decían cifras distintas (uptime del plan Empresarial, tiempos de
soporte, plazos de retención e impago) y ninguno declaraba cuál mandaba. **Hay una sola copia y
está publicada.** Cualquier cambio va en el HTML.

El SLA se incorpora por referencia al contrato de servicio mediante su cláusula 11, que fija
además el orden de prelación entre documentos:

> contrato firmado → SLA → Términos y Condiciones → Política de Privacidad / Cookies → material comercial

---

## Cifras canónicas (referencia rápida interna)

Si alguna de estas cifras cambia, hay que actualizarla en **los cinco sitios**: `sla.html`,
`terminos.html`, `privacidad.html`, `01_contrato_servicio.md` y `04_planes_precios.md`.

| Concepto | Starter | Comercial | Professional | Empresarial |
|---|---|---|---|---|
| Uptime mensual | 95% | 95% | 97% | 99% |
| Soporte (severidad crítica) | Email 48 h hábiles | Email 24 h hábiles | Email prioritario 12 h hábiles | WhatsApp + email 4 h, L–D 9:00–21:00 |

| Concepto | Valor |
|---|---|
| Retención de datos del cliente | Vigencia del contrato + 30 días de gracia |
| Retención de `auth_logs` | 365 días |
| Retención de backups | 7 días |
| Impago → suspensión | 30 días calendario, con aviso previo de 3 días |
| Impago → resolución | 60 días calendario |
| Preaviso de cambios (precio, servicio, políticas) | 30 días calendario |
| Tope de responsabilidad | 3 meses de servicio pagado |
| Período de prueba | 14 días, todos los planes |
| IGV | 18%, **incluido** en todos los importes publicados |

---

## Operación interna (no forma parte del documento público)

**Limpieza de registros de autenticación** — `POST /admin/cleanup`, en
[`backend/api/routes_admin.py`](../../backend/api/routes_admin.py).

- Es un endpoint **manual**: hoy no existe ningún cron que lo dispare. La política publicada
  dice "limpieza periódica ejecutada por el Proveedor" precisamente por eso; no promete
  automatismo que no existe.
- Variable de entorno: `CLEANUP_AUTH_LOGS_DAYS` (default: 365).
- Solo borra `auth_logs`. **No existe** limpieza de `precio_historial` (esa tabla no está en el
  modelo de datos; las versiones anteriores de este documento la documentaban por error) ni
  borrado automático de los datos de un tenant al terminar el contrato — ese borrado se ejecuta
  a mano y es deuda pendiente antes del primer cliente.

---

*DistriBot — Gestión de inventario con IA*
