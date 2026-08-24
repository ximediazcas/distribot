# CHECKLIST — ALTA DE NUEVO CLIENTE

**Cliente:** ____________________
**Fecha alta:** ____________________
**Responsable:** ____________________

---

## ANTES DE CREAR LA CUENTA

- [ ] Contrato firmado recibido (con precios vigentes julio 2026)
- [ ] Primer pago confirmado
- [ ] Datos del cliente completos (RUC, email, representante)
- [ ] Modalidad: ☐ Mensual  ☐ Anual prepagada (cobro 100% adelantado al firmar)
- [ ] Plan mensual: ☐ Starter (S/ 179)  ☐ Comercial (S/ 399)  ☐ Professional (S/ 699)  ☐ Empresarial (S/ 1,299) — precios con IGV incluido
- [ ] Plan anual prepagado: ☐ **Despegue 12 (S/ 3,300/año = S/ 275/mes)**  ☐ Comercial (S/ 3,828)  ☐ Professional (S/ 6,708)  ☐ Empresarial (S/ 12,468)
- [ ] Si es Starter mensual: fecha de vencimiento de los 3 meses agendada y upgrade a Comercial (S/ 399) avisado al cliente
- [ ] Si es **Despegue 12**: los S/ 3,300 están cobrados **completos** antes de crear la cuenta (no se activa con pago parcial)
- [ ] Si es **Despegue 12**: fecha del cambio de tramo agendada → **primer día del mes 4** (ver bloque de abajo)
- [ ] Migración de datos: ☐ Contratada (S/ 300, pago único)  ☐ No aplica (el cliente carga su inventario desde el panel)
- [ ] ADD-ONS confirmados: ☐ Google Sheets (S/ 50/mes)  ☐ Sonnet IA (S/ 150/mes)  ☐ +500 consultas IA (S/ 29/mes)  ☐ +1 sede (S/ 39/mes)  ☐ +5 usuarios (S/ 25/mes)  ☐ Otro: __________
- [ ] Formato de archivos de inventario confirmado (Excel/CSV/BD)

---

## CREACIÓN EN EL SISTEMA

- [ ] Crear tenant en la BD (tenant_id: `____________________`)
- [ ] Crear usuario principal (username: `____________________`)
- [ ] Generar API Key del agente
- [ ] Configurar nombre de empresa en el tenant

**Comandos de referencia (ejecutar en la consola del admin):**
```
POST /admin/tenants          → crear tenant
POST /admin/tenants/{id}/users  → crear usuario
POST /admin/tenants/{id}/keys   → generar API key
```

---

## SI EL CLIENTE CONTRATÓ **DESPEGUE 12** (recordatorio operativo)

El cliente paga S/ 275 parejos los 12 meses, pero **los límites del sistema cambian en el mes 4**.
Ese cambio es manual: si no se ejecuta, el cliente pagó por 2 sedes y 5 usuarios que nunca recibió.

- [ ] Tenant creado con límites de **Starter**: 1 sede · 2 usuarios · 1 agente (Logístico) · 200 consultas IA/mes · 100 CPE SUNAT/mes
- [ ] **Fecha del cambio de tramo anotada:** ____/____/______ *(primer día del mes 4 desde el alta)*
- [ ] Recordatorio agendado en calendario con **15 días de anticipación** al cambio
- [ ] Anotado en la ficha del cliente: **fecha de vencimiento del contrato anual** ____/____/______

**El día del cambio (mes 4) — subir límites a Comercial:**

- [ ] 2 sedes · 5 usuarios · 2 agentes (Logístico + Comercial) · 600 consultas IA/mes · 500 CPE SUNAT/mes
- [ ] Verificado en el panel que los nuevos límites están activos
- [ ] Avisado al cliente: *"desde hoy tienes tu segunda sede, 3 usuarios más y el agente de ventas activos — **tu pago sigue siendo el mismo**"*
- [ ] ⚠️ **NO se emite cobro adicional.** Ya está pagado. Un cobro por error en el mes 4 destruye
      exactamente el argumento con el que se vendió el plan

**30 días antes del vencimiento del año:**

- [ ] Contactar al cliente con las dos opciones de continuidad: Comercial mensual (S/ 399) o Comercial anual (S/ 3,828)

---

## ENVÍO DE DOCUMENTOS AL CLIENTE

- [ ] Carta de bienvenida enviada (con usuario + contraseña temporal)
- [ ] API Key enviada por separado (¡nunca en el mismo correo que la contraseña!)
- [ ] Guía de onboarding adjunta
- [ ] Agente (.zip) enviado si corresponde

---

## CONFIGURACIÓN DEL AGENTE (si aplica)

- [ ] Tipo de fuente confirmado: ☐ Excel  ☐ CSV  ☐ MySQL  ☐ SQL Server  ☐ Access
- [ ] Ruta del archivo / conexión definida
- [ ] Mapeo de columnas configurado
- [ ] Primera sincronización exitosa verificada

---

## POST-INSTALACIÓN

- [ ] Cliente confirmó ingreso exitoso al sistema
- [ ] Stock visible y correcto
- [ ] Agente sincronizando (punto verde en el panel)
- [ ] Llamada/mensaje de bienvenida realizado (opcional)
- [ ] Fecha de seguimiento agendada: ____________________

---

## NOTAS

```
____________________________________________________
____________________________________________________
____________________________________________________
```

---

*Archivar una copia de este checklist completado por cliente*
