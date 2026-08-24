## Tipo de cambio

- [ ] 🐛 Bug fix
- [ ] ✨ Nueva feature
- [ ] ♻️ Refactor
- [ ] 📚 Documentación
- [ ] 🔧 DevOps / Configuración
- [ ] 🚨 Hotfix en producción

## Feature del roadmap (si aplica)

<!-- Ej: "Fase 0 — Fundacional", "Feature 3 — Crédito a Clientes" -->

## Descripción

<!-- Explica QUÉ cambia y POR QUÉ. El código dice el qué; este campo dice el por qué. -->

## Cambios en base de datos

- [ ] Sin cambios de esquema
- [ ] Nueva migración Alembic: `alembic/versions/_______.py`
- [ ] Tabla(s) nueva(s): <!-- nombre_tabla -->
- [ ] Columnas agregadas a tabla existente: <!-- tabla.columna (nullable) -->

## Plan de pruebas

<!-- Describe cómo verificaste que funciona. Incluye el comando si aplica. -->

```bash
pytest tests/ruta/al/test.py -v
```

## Checklist

- [ ] `pytest tests/ -v` pasa localmente
- [ ] CI verde en esta rama (lint + tests sin errores)
- [ ] Todos los queries filtran por `tenant_id` (multi-tenant obligatorio)
- [ ] Sin `.env` ni credenciales hardcodeadas en el código
- [ ] Sin `print()` o `console.log()` de debug
- [ ] AgenteAnalítico sigue siendo solo lectura (si se modificaron agentes)
- [ ] Migraciones Alembic generadas si se cambiaron modelos ORM
