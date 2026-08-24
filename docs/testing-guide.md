# DistriBot — Guía de Testing Completo

**URL local:** `http://localhost:8000`
**Tenant de prueba:** `distribuidora_leo`

---

## SETUP PREVIO

Levanta el servidor antes de empezar:

```bash
uvicorn backend.main:app --reload --port 8000
```

---

## BLOQUE 1 — PANEL ADMIN

**Login:** `leo_admin` / `Admin123!`

### Manual

1. **Dashboard:** Verifica que carguen los 4 KPI cards (ventas mes, pedidos, facturas pendientes, tendencia). El gráfico de barras de tendencia 3 meses debe renderizar sin errores de consola.
2. **Inventario → Stock:** Lista de productos con cantidad y sede. Filtra por sede si hay más de una.
3. **Inventario → Entradas:** Crea una nueva entrada:
   - Selecciona almacén → el selector de productos debe cargarse solo
   - Selecciona producto → el precio unitario debe prellenarse
   - **El campo Proveedor debe ser obligatorio** (sin opción "Ninguno"). Intenta guardar sin proveedor → debe mostrar error
   - Completa con proveedor, cantidad 10, referencia `TEST-001` → Registrar
   - Verifica que aparece en la tabla con columnas Lote, Referencia y nombre del proveedor
4. **Inventario → Salidas:** Crea una nueva salida con cliente y cantidad menor al stock disponible. Intenta con cantidad mayor → debe rechazar con "Stock insuficiente".
5. **Inventario → Transferencias:** Crea transferencia entre dos sedes distintas.
6. **Inventario → Lotes:** Verifica que la entrada del paso 3 generó un lote si se ingresó código.
7. **Ventas → Pedidos:** Crea un pedido nuevo con al menos 2 ítems. Verifica total.
   - Click en botón "+ Nuevo Pedido" → abre modal
   - Selecciona cliente
   - Agregar 2+ items (producto, cantidad, precio) → debe calcular subtotal y total automáticamente
   - Guardar → debe aparecer en la tabla
   - En la tabla, cambiar estado usando el dropdown: pendiente → confirmado → entregado
   - Verifica que los cambios se guardan
8. **Finanzas → Facturas:** Crea factura. Verifica que el subtotal, IGV (18%) y total calculan correctamente.
9. **Finanzas → Órdenes de compra:**
   - Crea nueva OC → selecciona proveedor
   - El panel de "Productos vinculados" debe aparecer con chips clicables (productos de `proveedores_productos`)
   - Click en un producto → debe agregarse como ítem con precio prellenado
   - Guarda la OC
10. **Proveedores:** Crea un proveedor nuevo con tipo de documento `RUC` y número `20123456789`. Verifica que aparece en la tabla con el número de documento (no campo "RUC" sino "N° Documento").
11. **Clientes:** Crea cliente con tipo de documento `DNI` y número `12345678`. Verifica formato en tabla.
12. **Reportes:** Navega entre los sub-reportes. Los gráficos Chart.js deben cargar sin duplicarse al navegar de ida y vuelta.

### Chat IA — Orquestador

Prueba estas frases en el chat del panel admin. Cada una debe ser delegada al agente correcto:

```
¿Cuántas unidades de Inka Kola hay en stock?
```
→ Debe responder con cantidad (AgenteComercial)

```
Muéstrame el resumen de ventas del mes
```
→ KPIs y cifras (AgenteAnalítico)

```
¿Qué facturas están pendientes de pago?
```
→ Lista de facturas (AgenteFinanciero)

```
¿Qué productos tienen stock bajo?
```
→ Lista con alertas (AgenteLogístico)

```
Quiero registrar una entrada de 50 unidades de Arroz Costeño 5kg del proveedor Alicorp
```
→ Debe **proponer** la acción y pedir confirmación, NO ejecutar aún

```
sí
```
→ Con el "sí" debe ejecutar la entrada (flujo PROPONER → ACCION). Verifica en Inventario → Entradas que el registro apareció.

```
Crea una orden de compra a Backus y Johnston por 100 unidades de Pilsen 310ml x24
```
→ Debe proponer → confirmar → crear OC. Verifica en Órdenes de Compra.

---

## BLOQUE 2 — PANEL VENTAS

**Login:** `leo_ventas` / `Ventas123!`

### Manual

1. **Dashboard:** KPIs de ventas. El sidebar NO debe mostrar opciones de inventario ni finanzas.
2. **Pedidos:** UI mejorada (2026-05-01):
   - Crea pedido nuevo: botón "+ Nuevo Pedido" → modal con selector de cliente e items
   - Agrega 2+ ítems con productos, cantidades y precios
   - Total debe calcularse automáticamente
   - Verifica que el pedido aparece en la tabla
   - Cambia estado usando dropdown: pendiente → confirmado → entregado → cancelado
   - Verifica que los cambios persisten
3. **Clientes:** Edita un cliente existente → cambia tipo documento a `CE` → guarda → verifica que se actualizó.
4. **Productos disponibles:** Solo lectura — lista con stock disponible. No debe haber botones de crear/editar.
5. **Reportes:** Gráfico de tendencia de pedidos y top clientes.

### Chat IA — AgenteComercial

```
¿Tengo disponible Aceite Primor 1L x12 para un pedido de 20 unidades?
```
→ Responde con disponibilidad y stock actual

```
Registra un pedido de venta: 5 unidades de Coca Cola 1L x6 para el cliente Distribuciones Lima
```
→ Propone → confirmar → crea pedido. Verifica en la lista de pedidos.

```
¿Qué otros productos podría ofrecer al cliente que compra Inka Kola?
```
→ Sugerencias de cross-selling (bebidas relacionadas)

```
Dame el historial de pedidos de este mes
```
→ Lista con montos

```
Crea un pedido para Cliente X: 10 unidades de Producto A a S/. 50.00 cada una
```
→ Propone pedido con cliente, items y total → confirmar → crea. Verifica en la tabla de Pedidos que aparece.

---

## BLOQUE 3 — PANEL FINANZAS

**Login:** `leo_finanzas` / `Finanzas123!`

### Manual

1. **Facturas:** Crea factura → verifica IGV 18% automático. Cambia estado a `pagada`. Intenta pasar de `anulada` a cualquier otro estado → debe bloquearse.
2. **Pagos:** Registra pago vinculado a una factura existente. Verifica que el monto no supere el saldo pendiente.
3. **Órdenes de compra:** Cambia estado de una OC de `pendiente` a `aprobada`. Verifica que el botón cambia de color.
4. **Proveedores:** Crea proveedor con tipo documento `RUC`. Luego vincula 2 productos desde la pantalla de detalle.
5. **Reportes:** Donut de facturas por estado, métodos de pago y cobros por mes deben renderizar.

### Chat IA — AgenteFinanciero

```
¿Cuánto se ha facturado este mes?
```
→ Total facturado con desglose

```
Crea una factura para el cliente ID 1 por S/ 500 más IGV
```
→ Propone factura con IGV calculado (S/ 590 total) → confirmar → crear

```
¿Qué facturas llevan más de 30 días sin pagarse?
```
→ Lista de facturas vencidas

```
Registra un pago de S/ 200 para la factura número 1
```
→ Propone → confirmar → registra pago

```
¿Cuál es el RUC de Alicorp?
```
→ Debe responder con el número de documento del proveedor (campo `numero_documento`)

---

## BLOQUE 4 — PANEL LOGÍSTICA

**Login:** `leo_logistica` / `Logistica123!`

### Manual

1. **Dashboard:** Widget de transferencias recientes debe aparecer.
2. **Entradas:** Proveedor obligatorio. Intenta guardar sin proveedor → error. Crea entrada válida.
3. **Salidas:** Crea salida. Verifica que descuenta stock correctamente.
4. **Movimientos (tab único):** Tabs Entradas / Salidas / Transferencias. Filtra por fecha. Verifica columnas Referencia y Lote.
5. **Órdenes de compra:** Ve el listado. Cambia estado.

### Chat IA — AgenteLogístico

```
¿Qué productos tienen stock por debajo del mínimo?
```
→ Lista con alertas de reposición

```
Crea una orden de compra a Arca Continental Lindley por 100 cajas de Inka Kola 1L x6
```
→ Valida que el producto esté en `proveedores_productos` de ese proveedor → propone → confirmar → crea OC

```
Registra una entrada de 30 unidades de Fideos Don Vittorio del proveedor Alicorp en la sede principal
```
→ Propone con detalle → responde "dale" → ejecuta. Verifica en Inventario → Entradas.

```
Transfiere 10 unidades de Pilsen a la sede secundaria
```
→ Propone transferencia con sedes → confirmar → crea transferencia. Verifica en Transferencias.

```
¿Qué transferencias están pendientes?
```
→ Lista de transferencias con estado (sin confirmación, responde directo)

```
Registra una salida de 5 unidades de Coca Cola
```
→ Propone → confirmar → ejecuta. Verifica stock actualizado.

---

## BLOQUE 5 — PANEL GERENCIA

**Login:** `leo_gerencia` / `Gerencia123!`

### Manual

1. **Dashboard:** KPIs ejecutivos. Sin acceso a inventario ni formularios de creación.
2. **Ventas KPI:** Gráfico ventas vs costos y margen %.
3. **Costos:** Top productos por costo.
4. **Comparativa:** Tabla o gráfico comparativo de períodos.
5. **Reportes:** Verifica que no hay botones de acción — solo lectura.

### Chat IA — AgenteAnalítico (SOLO LECTURA)

```
Dame el resumen de ventas de los últimos 30 días
```
→ KPIs y tendencia

```
¿Cuáles son los 5 productos más vendidos del mes?
```
→ Ranking con cantidades y montos

```
¿Cuál es el margen promedio de utilidad?
```
→ Cálculo basado en precio_compra vs precio_venta

```
Compara las ventas de este mes con el mes pasado
```
→ Análisis comparativo

```
Registra una entrada de 10 unidades de Arroz
```
→ **Debe rechazar**. El AgenteAnalítico no puede escribir en BD. Respuesta esperada: algo como "No tengo permiso para realizar operaciones de registro."

---

## BLOQUE 6 — PANEL OPERADOR

**Login:** `leo_operador` / `Operador123!`

### Manual

1. **Stock:** Solo lectura del inventario.
2. **Entradas:** Crear entrada con proveedor obligatorio.
3. **Salidas:** Crear salida. El sidebar debe ser reducido (sin acceso a finanzas, reportes ni clientes).
4. **Chat IA:** Consultas logísticas básicas de stock y movimientos.

---

## CHECKLIST FINAL

Después de recorrer todos los paneles, verifica:

- [ ] No hay errores en consola del browser (F12 → Console)
- [ ] El gráfico Chart.js no se duplica al navegar entre páginas y volver
- [ ] Los toasts de éxito/error aparecen y desaparecen solos (3.5 seg)
- [ ] El campo Proveedor en entradas es obligatorio (`*`) en todos los roles
- [ ] Los formularios de proveedores y clientes muestran "Tipo Documento" + "N° Documento" (no campo RUC)
- [ ] Las órdenes de compra muestran el panel de productos del proveedor seleccionado
- [ ] El chat preserva contexto entre turnos (el "sí" llega al agente correcto)
- [ ] El AgenteAnalítico rechaza cualquier intento de escritura
- [ ] El servidor no lanza errores 500 en ninguna operación

---

## CONTEXTO DEL PROYECTO (para el nuevo chat)

**Stack:** Python 3.11 + FastAPI + SQLAlchemy 2.x + PostgreSQL (Supabase) + Vanilla JS ES6

**Arquitectura de agentes:**
| Agente | Rol | Escribe DB |
|--------|-----|-----------|
| Orquestador | admin | No |
| AgenteComercial | ventas | Sí (pedidos_venta) |
| AgenteFinanciero | finanzas | Sí (facturas, pagos) |
| AgenteLogístico | logistica | Sí (ordenes_compra, transferencias, entradas, salidas) |
| AgenteAnalítico | gerencia | **Nunca** |

**Flujo PROPONER → ACCION:** El agente propone la acción y espera confirmación ("sí", "dale", "ok") antes de ejecutar cualquier escritura en BD. El orquestador detecta confirmaciones cortas y las enruta al último agente sin reclasificar.

**Cambios recientes relevantes para el test:**
- `proveedores_productos`: tabla pivote que vincula proveedores con sus productos. Las OC y las entradas dependen de ella.
- Proveedor en entradas ahora es **NOT NULL** — el formulario lo valida antes de enviar.
- Proveedores y clientes ya no usan campo `ruc` — usan `tipo_documento_id` + `numero_documento`.
- RLS habilitado en todas las tablas (solo afecta acceso directo vía API de Supabase, no al backend).
- **Pedidos (2026-05-01):** Implementado CRUD completo con UI modal. Endpoints: `GET/POST /api/pedidos`, `PATCH /api/pedidos/{id}/estado`. Estados: pendiente, confirmado, entregado, cancelado.
- **Stock bajo (2026-05-01):** Arreglado AgenteLogístico para detectar correctamente alertas de stock bajo. Ahora filtra productos con `stock_min > 0`.
- **Costos de IA (2026-05-01):** Modelo cambiado a `claude-haiku-4-5` para reducir costos en desarrollo. Cuando se configure `ANTHROPIC_API_KEY`, usará Haiku automáticamente.

**Credenciales completas:**
| Usuario | Contraseña | Rol |
|---------|-----------|-----|
| leo_admin | Admin123! | admin |
| leo_ventas | Ventas123! | ventas |
| leo_finanzas | Finanzas123! | finanzas |
| leo_gerencia | Gerencia123! | gerencia |
| leo_logistica | Logistica123! | logistica |
| leo_operador | Operador123! | operador |
