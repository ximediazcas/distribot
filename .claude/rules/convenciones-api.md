# Convenciones de API

## Formato de respuesta

Todos los endpoints deben retornar:
```json
{ "success": true, "data": <any>, "message": "descripción" }
```
En caso de error usar `HTTPException` con el código HTTP apropiado, no envolver en `{ success: false }`.

## Autenticación

- Dashboard web: `Authorization: Bearer <JWT>` (vigencia 8h, HS256)
- Agente sync: `x-api-key: <key>` + `x-tenant-id: <id>`
- Panel admin: query param `?secret=<ADMIN_SECRET>`

La dependencia `require_jwt` valida `tenant.activo` en cada request.
Desactivar un tenant bloquea todas sus sesiones de inmediato.

## Multi-tenant

- Todos los modelos tienen `tenant_id`. Nunca omitirlo en queries.
- Filtrar siempre por `tenant_id` del JWT antes de devolver datos.
- No mezclar datos entre tenants bajo ninguna circunstancia.

## Rutas

- Inventario/auth existentes: no modificar rutas ni contratos.
- Nuevos endpoints de agentes: `POST /api/agents/chat`
- Config de panel: `GET /api/panels/config`
- Documentación Swagger en `/docs` (solo si `ENABLE_DOCS=true`).

## Rate limiting

SlowAPI está configurado en `backend/main.py`. No agregar rate limiting ad-hoc en rutas individuales.
