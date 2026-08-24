"""
backend/agents/agent_utils.py
Utilidades compartidas entre todos los agentes IA.
"""

import json
import re

from sqlalchemy.orm import Session

# ─── Tipos de acción del AgenteLogístico ──────────────────────────────────────
ACTION_CREAR_ORDEN              = "crear_orden_compra"
ACTION_ENTRADA                  = "registrar_entrada"
ACTION_SALIDA                   = "registrar_salida"
ACTION_TRANSFERENCIA            = "crear_transferencia"
ACTION_CONSULTAR_TRANSFERENCIAS = "consultar_transferencias"
ACTION_EDITAR_ENTRADA           = "editar_entrada"
ACTION_EDITAR_SALIDA            = "editar_salida"
ACTION_CREAR_PRODUCTO           = "crear_producto"
ACTION_ACTUALIZAR_PRODUCTO      = "actualizar_producto"
ACTION_DESACTIVAR_PRODUCTO      = "desactivar_producto"
ACTION_CREAR_CATEGORIA          = "crear_categoria"
ACTION_ACTUALIZAR_CATEGORIA     = "actualizar_categoria"
ACTION_DESACTIVAR_CATEGORIA     = "desactivar_categoria"

# ─── Tipos de acción del AgenteFinanciero ─────────────────────────────────────
ACTION_CREAR_FACTURA  = "crear_factura"
ACTION_REGISTRAR_PAGO = "registrar_pago"

# ─── Tipos de acción del AgenteComercial ──────────────────────────────────────
ACTION_CREAR_PEDIDO  = "crear_pedido"


def parse_tag(tag: str, text: str) -> dict | None:
    """Extrae y parsea JSON desde un tag XML-like <TAG>...</TAG>."""
    match = re.search(rf'<{tag}>(.*?)</{tag}>', text, re.DOTALL)
    if not match:
        return None
    try:
        return json.loads(match.group(1).strip())
    except Exception:
        return None


def clean_tags(text: str, *tags: str) -> str:
    """Elimina uno o más tags XML-like del texto de respuesta al usuario."""
    pattern = "|".join(tags)
    return re.sub(rf'<(?:{pattern})>.*?</(?:{pattern})>', '', text, flags=re.DOTALL).strip()


# ─── Helpers públicos compartidos por todos los agentes ───────────────────────

def parse_accion(text: str) -> dict | None:
    """Extrae el bloque <ACCION>...</ACCION> del LLM."""
    return parse_tag("ACCION", text)


def parse_proponer(text: str) -> dict | None:
    """Extrae el bloque <PROPONER>...</PROPONER> del LLM (AgenteLogístico)."""
    return parse_tag("PROPONER", text)


def clean_response(text: str, *extra_tags: str) -> str:
    """
    Elimina tags de control del texto visible al usuario.
    Siempre elimina <ACCION>. Pasar extra_tags para eliminar también <PROPONER>, etc.
    """
    tags = ("ACCION",) + extra_tags
    cleaned = clean_tags(text, *tags)
    return re.sub(r'\n{3,}', '\n\n', cleaned).strip()


def get_or_create_cliente(nombre: str, tenant_id: str, db: Session, numero_documento: str = "") -> int:
    """
    Busca un cliente activo por número de documento (RUC) o nombre normalizado.

    Estrategia de búsqueda:
    1. Si numero_documento está disponible, buscar por eso primero (más confiable)
    2. Si no encuentra o no hay numero_documento, buscar por nombre (strip + lowercase)
    3. Si no existe, lo crea con los datos mínimos.

    Retorna el cliente_id.
    """
    from backend.database.models import Cliente
    from sqlalchemy import func as sqlfunc

    # Normalizar inputs
    nombre_norm = nombre.strip()
    numero_documento_norm = numero_documento.strip() if numero_documento else ""

    # Búsqueda 1: Por número de documento (RUC) si está disponible
    if numero_documento_norm and numero_documento_norm != "":
        cliente = (
            db.query(Cliente)
            .filter(
                Cliente.tenant_id == tenant_id,
                Cliente.numero_documento == numero_documento_norm,
                Cliente.activo,
            )
            .first()
        )
        if cliente:
            return cliente.id

    # Búsqueda 2: Por nombre normalizado (case-insensitive)
    cliente = (
        db.query(Cliente)
        .filter(
            Cliente.tenant_id == tenant_id,
            sqlfunc.lower(Cliente.nombre) == nombre_norm.lower(),
            Cliente.activo,
        )
        .first()
    )
    if cliente:
        return cliente.id

    # Crear nuevo cliente si no existe
    nuevo = Cliente(
        tenant_id=tenant_id,
        nombre=nombre_norm,
        numero_documento=numero_documento_norm,
    )
    db.add(nuevo)
    db.flush()   # obtiene el id sin hacer commit completo
    return nuevo.id
