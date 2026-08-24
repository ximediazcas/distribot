from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend.core.dependencies import require_jwt, require_role
from backend.core.responses import ok
from backend.database.connection import get_db_dep

from .dtos import CreateUserDTO, ResetPasswordDTO, UpdateRoleDTO
from .services import PanelConfigService, PanelDataService, UserManagementService

router = APIRouter(prefix="/api/panels", tags=["panels"])

_PAGE_SIZE = 50


# ── Configuración de panel ─────────────────────────────────────────────────────

@router.get("/config")
def get_panel_config(payload: dict = Depends(require_jwt)):
    rol    = payload.get("rol", "operador")
    config = PanelConfigService().get_config(rol, payload)
    return ok(data=config)


# ── Datos de panel (read-only) ─────────────────────────────────────────────────

@router.get("/data/pedidos")
def get_pedidos(payload: dict = Depends(require_jwt), db: Session = Depends(get_db_dep)):
    return ok(data=PanelDataService(db, payload["tenant_id"]).get_pedidos())


@router.get("/data/clientes")
def get_clientes(payload: dict = Depends(require_jwt), db: Session = Depends(get_db_dep)):
    return ok(data=PanelDataService(db, payload["tenant_id"]).get_clientes())


@router.get("/data/productos")
def get_productos(payload: dict = Depends(require_jwt), db: Session = Depends(get_db_dep)):
    return ok(data=PanelDataService(db, payload["tenant_id"]).get_productos())


@router.get("/data/facturas")
def get_facturas(payload: dict = Depends(require_jwt), db: Session = Depends(get_db_dep)):
    return ok(data=PanelDataService(db, payload["tenant_id"]).get_facturas())


@router.get("/data/pagos")
def get_pagos(payload: dict = Depends(require_jwt), db: Session = Depends(get_db_dep)):
    return ok(data=PanelDataService(db, payload["tenant_id"]).get_pagos())


@router.get("/data/ordenes-compra")
def get_ordenes_compra(payload: dict = Depends(require_jwt), db: Session = Depends(get_db_dep)):
    return ok(data=PanelDataService(db, payload["tenant_id"]).get_ordenes_compra())


@router.get("/data/proveedores")
def get_proveedores(payload: dict = Depends(require_jwt), db: Session = Depends(get_db_dep)):
    return ok(data=PanelDataService(db, payload["tenant_id"]).get_proveedores())


@router.get("/data/kpis")
def get_kpis(payload: dict = Depends(require_jwt), db: Session = Depends(get_db_dep)):
    return ok(data=PanelDataService(db, payload["tenant_id"]).get_kpis())


@router.get("/data/historial")
def get_historial(
    payload:     dict = Depends(require_jwt),
    db:          Session = Depends(get_db_dep),
    fecha_desde: str = Query(None),
    fecha_hasta: str = Query(None),
    buscar:      str = Query(None),
    page:        int = Query(1, ge=1),
):
    svc   = PanelDataService(db, payload["tenant_id"])
    items, total = svc.get_historial(fecha_desde, fecha_hasta, buscar, page, _PAGE_SIZE)
    pages = max(1, -(-total // _PAGE_SIZE))
    return ok(data={"items": items, "total": total, "page": page, "pages": pages})


# ── Gestión de usuarios (admin only) ──────────────────────────────────────────

@router.get("/config/users")
def get_config_users(
    payload: dict    = Depends(require_role("admin")),
    db:      Session = Depends(get_db_dep),
):
    return ok(data=UserManagementService(db, payload["tenant_id"]).list_users())


@router.post("/config/users")
def create_config_user(
    body:    CreateUserDTO,
    payload: dict    = Depends(require_role("admin")),
    db:      Session = Depends(get_db_dep),
):
    data = UserManagementService(db, payload["tenant_id"]).create_user(body)
    return ok(data=data, message="Usuario creado.")


@router.patch("/config/users/{user_id}/role")
def update_config_user_role(
    user_id: int,
    body:    UpdateRoleDTO,
    payload: dict    = Depends(require_role("admin")),
    db:      Session = Depends(get_db_dep),
):
    UserManagementService(db, payload["tenant_id"]).update_role(user_id, body, payload["user_id"])
    return ok(message="Rol actualizado.")


@router.patch("/config/users/{user_id}/toggle")
def toggle_config_user(
    user_id: int,
    payload: dict    = Depends(require_role("admin")),
    db:      Session = Depends(get_db_dep),
):
    activo = UserManagementService(db, payload["tenant_id"]).toggle_user(user_id, payload["user_id"])
    return ok(data={"activo": activo}, message=f"Usuario {'activado' if activo else 'desactivado'}.")


@router.patch("/config/users/{user_id}/reset-password")
def reset_config_user_password(
    user_id: int,
    body:    ResetPasswordDTO,
    payload: dict    = Depends(require_role("admin")),
    db:      Session = Depends(get_db_dep),
):
    UserManagementService(db, payload["tenant_id"]).reset_password(user_id, body)
    return ok(message="Contraseña actualizada.")
