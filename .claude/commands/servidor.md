Levanta el servidor FastAPI en modo desarrollo en el puerto 8000.

Ejecuta:
```bash
uvicorn backend.main:app --reload --port 8000
```

Recuerda que el servidor requiere el archivo `.env` con las variables `DATABASE_URL`, `ANTHROPIC_API_KEY`, `GROQ_API_KEY`, `JWT_SECRET` y `ADMIN_SECRET`.
