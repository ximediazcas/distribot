# POLÍTICA DE PRIVACIDAD — DISTRIBOT

*Última actualización: agosto 2026*

---

## ⚠️ Este documento ya no contiene el texto de la política

La Política de Privacidad es un **documento público y versionado**, publicado en:

**https://distribot.onrender.com/privacidad** — fuente: [`frontend/legal/privacidad.html`](../../frontend/legal/privacidad.html)

Se eliminó la copia que vivía aquí por la misma razón que en el SLA: eran dos textos paralelos
con cifras distintas (retención de inventario, historial de chat, plazos de atención de derechos
ARCO, plazo de preaviso) y ninguno declaraba cuál mandaba. **Hay una sola copia y está
publicada.** Cualquier cambio va en el HTML.

El orden de prelación entre documentos está fijado en la cláusula 11 del
[contrato de servicio](01_contrato_servicio.md):

> contrato firmado → SLA → Términos y Condiciones → Política de Privacidad / Cookies → material comercial

---

## Correcciones aplicadas al eliminar esta copia

Quedan anotadas porque no son cambios de redacción, sino de fondo:

- **Se retiró "interés legítimo" como base legal.** Es una categoría del RGPD europeo, no de la
  Ley 29733 peruana. Invocarla dejaba sin base legal real el tratamiento que pretendía amparar.
  Las bases legales que quedan son la ejecución del contrato y el consentimiento del titular.
- **Se declaró a Groq como encargado de tratamiento.** El documento solo listaba Anthropic,
  Supabase y Render, pero [`backend/services/llm_service.py`](../../backend/services/llm_service.py)
  hace fallback automático a Groq y hoy Groq procesa la mayor parte del tráfico de IA.
- **Se eliminó `precio_historial` de la tabla de retención.** Esa tabla no existe en el modelo de
  datos; se documentaba una limpieza automática de algo inexistente.
- **Se corrigió la retención del historial de chat**: es la vigencia del contrato, no 6 meses.
  No hay ninguna purga implementada a los 6 meses.
- **Se declararon las copias de seguridad** (7 días de retención). Sin eso, el "borrado
  irreversible" que promete la política no era exacto: un dato eliminado sobrevive en backup.
- **Se corrigieron los plazos ARCO**: acceso 20 días hábiles, pero rectificación, cancelación y
  oposición son **10 días hábiles** bajo el reglamento de la Ley 29733 (D.S. 003-2013-JUS). El
  documento anunciaba 20 para los cuatro.
- **Se unificó el preaviso de cambios** a 30 días calendario, igual que tarifas y funcionalidades.

---

## Pendiente antes del primer cliente (Fases 4 y 5)

- **Identificar al responsable del tratamiento.** La política publicada no da razón social, RUC,
  domicilio ni canal de contacto de privacidad — incumple el deber de información del art. 18 de
  la Ley 29733. Bloqueado hasta que exista el SAC.
- **Anexo de encargo de tratamiento.** Respecto de los datos de los clientes finales del tenant,
  DistriBot es **encargado**, no responsable. Hoy se autodeclara responsable.
- **Declarar la categoría "datos de clientes finales del tenant"** (DNI/RUC, dirección, teléfono
  en `clientes`, `facturas`, `pedidos_venta`). Es el banco de datos más voluminoso y no aparece
  en la política.
- **Flujo transfronterizo (art. 15 Ley 29733).** La política afirma que EE.UU. y Brasil "cuentan
  con niveles de protección adecuados"; la ANPDP no los ha declarado tales.
- **Protocolo de notificación de brechas** con plazo en horas, contenido mínimo y responsables.
- **Inscripción del banco de datos ante la ANPDP.**

---

*DistriBot — Gestión de inventario con IA*
*Lima, Perú*
