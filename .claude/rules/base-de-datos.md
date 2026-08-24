# Convenciones de Base de Datos

## SQLAlchemy

- Usar `SessionLocal` de `backend/database/connection.py` como dependencia FastAPI.
- Modelos ORM en `backend/database/models.py`. Queries reutilizables en `backend/database/queries.py`.
- Siempre cerrar la sesión con `db.close()` o usar el context manager de FastAPI (`Depends`).

## Alembic

- Toda modificación de esquema va en una migración Alembic. Nunca `CREATE TABLE` o `ALTER TABLE` manual en producción.
- Nombre de migración: fase + descripción corta (ej. `phase8_widget_chat`).
- Antes de generar: asegurarse de que los modelos en `models.py` estén actualizados.
- Comando: `.venv/Scripts/python.exe -m alembic revision --autogenerate -m "descripcion"`

## Tablas existentes (no modificar esquema)

- `stock`, `entradas`, `salidas`, `lotes`, `transferencias`
- `tenants`, `usuarios`, `api_keys`
- `sedes`, `proveedores` (solo agregar columnas con `nullable=True`)
- `auth_logs` — solo eventos de autenticación, NO es el audit log de negocio

## Tablas Fase 1 (ya creadas, esquema normalizado en v2)

- `facturas` — `cliente_id INT FK NOT NULL → clientes.id` (ya NO usa `cliente TEXT`)
- `pagos`, `ordenes_compra` — sin cambios de esquema
- `pedidos_venta` — `cliente_id INT FK NOT NULL → clientes.id` (ya NO usa `cliente TEXT`)
- `salidas` — mantiene `cliente TEXT` (usado por agente sync .exe) + `cliente_id INT FK nullable`
- Todas tienen `tenant_id` (FK a `tenants.id`, NOT NULL).

## Tablas v2 (creadas con migración `phaseV2_clientes_auditlog`)

- `clientes` — tenant_id, nombre, ruc, email, telefono, direccion, activo
- `audit_log` — audit log de negocio: tenant_id, usuario_id, accion, tabla, registro_id, datos_ant(JSON), datos_nue(JSON), fuente (`'crud'` | `'ia_chat'`)
  - Distinto de `auth_logs` (solo autenticación)

## Supabase

- Región: São Paulo (`sa-east-1`).
- Connection pooling activo. No abrir más de 10 conexiones simultáneas en desarrollo.
- Las migraciones se aplican en producción via `alembic upgrade head` en el build command de Render.
