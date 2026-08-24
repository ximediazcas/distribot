Aplica todas las migraciones de Alembic pendientes a la base de datos.

Ejecuta:
```bash
.venv/Scripts/python.exe -m alembic upgrade head
```

Para crear una nueva migración automática:
```bash
.venv/Scripts/python.exe -m alembic revision --autogenerate -m "$ARGUMENTS"
```

Si no se pasan argumentos, pide al usuario una descripción breve para el mensaje de la migración.
