import re
import anthropic
import os
from backend.database.connection import get_db

client = anthropic.Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))

# Palabras clave prohibidas — escritura, sistema, exfiltración
_FORBIDDEN = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|TRUNCATE|CREATE|GRANT|REVOKE|COPY|"
    r"pg_read_file|pg_ls_dir|lo_export|dblink|pg_sleep|EXECUTE|DO)\b",
    re.IGNORECASE,
)

def load_prompt(tenant_id: str) -> str:
    path = os.path.join(os.path.dirname(__file__), "prompts/sql_prompt.txt")
    with open(path, "r", encoding="utf-8") as f:
        return f.read().replace("{tenant_id}", tenant_id)

def _validate_sql(sql: str) -> str:
    """
    Limpia y valida que la respuesta del modelo sea SQL SELECT seguro.
    Lanza ValueError si no cumple.
    """
    # Quitar bloques de código markdown si el modelo los incluyó
    sql = re.sub(r"```(?:sql)?", "", sql, flags=re.IGNORECASE).strip().strip("`").strip()

    # Debe empezar con SELECT
    if not sql.upper().lstrip().startswith("SELECT"):
        raise ValueError("Respuesta no es una consulta SELECT válida.")

    # No debe contener palabras clave de escritura o sistema
    match = _FORBIDDEN.search(sql)
    if match:
        raise ValueError(f"SQL contiene palabra clave prohibida: {match.group()}")

    return sql

def generate_and_run(question: str, tenant_id: str) -> list[dict]:
    """Convierte una pregunta en SQL, lo ejecuta y retorna los resultados."""
    system = load_prompt(tenant_id)

    response = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=500,
        system=system,
        messages=[{"role": "user", "content": question}],
    )

    raw = response.content[0].text.strip()
    sql = _validate_sql(raw)

    conn = get_db()
    try:
        rows = conn.execute(sql).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()
