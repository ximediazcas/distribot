# DistriBot — Templates por Industria

Cada carpeta contiene una configuración lista para usar con un cliente nuevo.
Copiar el archivo elegido como `config.json` en la carpeta del agente.

## ¿Qué template usar?

| El cliente es...                              | Template           |
|-----------------------------------------------|--------------------|
| Farmacia, botica, droguería                   | `farmacia/`        |
| Ferretería, maderera, material de construcción | `ferreteria/`     |
| Distribuidora, mayorista, importadora         | `distribuidora/`   |
| Restaurante, pollería, cafetería, food service | `restaurante/`    |

**¿No encaja exactamente?** Elegir el más cercano y ajustar los nombres de columna. El sistema es tolerante — los aliases con `|` cubren la mayoría de variantes.

---

## Estructura de cada template

```
{industria}/
├── config.excel.json   ← Cliente con Excel propio
├── config.mysql.json   ← Cliente con sistema ERP (Farmawin, Kontacom, etc.)
└── LEEME.txt           ← Instrucciones paso a paso para el técnico
```

---

## Diferencias clave por industria

### Farmacia
- `lotes` **obligatorio** (Ley 29459, control DIGEMID)
- `skip_rows: 1` por defecto (logo en fila 1)
- `interval_minutes: 5` (alta rotación)
- Sistemas comunes: Farmawin, Sisfarma, MedSoft

### Ferretería
- Sin `lotes` (productos sin vencimiento)
- `skip_rows: 0` por defecto
- `interval_minutes: 15`
- Sistemas comunes: Kontacom, SIIGO, Access/Excel

### Distribuidora
- Sin `lotes` (salvo distribuidoras de alimentos perecederos — usar base farmacia)
- `skip_rows: 0` (ajustar a 2-3 si exportan desde SAP/Defontana)
- `interval_minutes: 10`
- Sistemas comunes: Defontana, StarSoft, SAP B1, MySQL propio

### Restaurante
- `salidas` = consumo de cocina, **no ventas al cliente**
- `skip_rows: 1` (nombre del local en fila 1)
- `interval_minutes: 60` (actualización por turno)
- `unidad` es campo crítico (kg, lt, und)
- Sistemas comunes: Poster POS, CUPOS, MySQL propio

---

## Flujo de instalación rápida

```
1. Identificar industria → elegir carpeta
2. Abrir LEEME.txt → seguir pasos
3. Copiar config.excel.json o config.mysql.json como config.json
4. Rellenar: tenant_id, api_key, path/credenciales BD
5. Ajustar nombres de hojas y columnas según el Excel/sistema real
6. Probar: distribot-agent.exe --config config.json --dry-run
7. Si OK → iniciar agente en modo daemon
```

---

## Personalización del mapping

Los aliases con `|` permiten reconocer múltiples nombres de columna:

```json
"CODIGO|COD_PROD|COD|SKU": "producto_id"
```

Si el cliente tiene un nombre no listado, **agregarlo como alias** en vez de
reemplazar los existentes. Esto protege la config si el cliente cambia su Excel.

---

## Campos requeridos vs opcionales

| Campo          | stock | entradas | salidas | lotes |
|----------------|-------|----------|---------|-------|
| `producto_id`  | ✅    | ✅       | ✅      | ✅    |
| `nombre`       | ✅    | ⬜       | ⬜      | ✅    |
| `cantidad`     | ✅    | ✅       | ✅      | ✅    |
| `fecha`        | —     | ✅       | ✅      | —     |
| `referencia`   | —     | ✅       | ✅      | —     |
| `fecha_venc`   | —     | —        | —       | ✅    |
| `lote_codigo`  | —     | —        | —       | ✅    |
| `precio_*`     | ⬜    | ⬜       | ⬜      | —     |
| `categoria`    | ⬜    | —        | —       | —     |
| `unidad`       | ⬜    | —        | —       | —     |
| `proveedor`    | —     | ⬜       | —       | —     |
| `cliente`      | —     | —        | ⬜      | —     |

✅ Requerido &nbsp;&nbsp; ⬜ Opcional &nbsp;&nbsp; — No aplica
