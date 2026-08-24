import bcrypt

from fastapi import HTTPException
from sqlalchemy.orm import Session

from backend.middleware.role_guard import get_allowed_modules
from backend.services.kpi_service import get_kpis_data

from .dtos import CreateUserDTO, ResetPasswordDTO, UpdateRoleDTO
from .repositories import PanelDataRepository, UserRepository

_VALID_ROLES = {"admin", "ventas", "finanzas", "logistica", "gerencia", "operador"}

_PANEL_CONFIG: dict[str, dict] = {
    "admin": {
        "panel_type":  "admin",
        "agent":       "orchestrator",
        "agent_label": "Orquestador",
        "agent_color": "#f59e0b",
        "sidebar_items": [
            {"key": "dashboard",         "label": "Dashboard Global",       "icon": "grid",          "path": "/dashboard/admin"},
            {"key": "chat_ia",           "label": "Chat IA",                "icon": "message-circle","path": "/chat"},
            {"key": "inv_stock",         "label": "Stock",                  "icon": "box",           "path": "/inventario/stock"},
            {"key": "inv_entradas",      "label": "Entradas",               "icon": "arrow-down",    "path": "/inventario/entradas"},
            {"key": "inv_salidas",       "label": "Salidas",                "icon": "arrow-up",      "path": "/inventario/salidas"},
            {"key": "inv_transferencias","label": "Transferencias",         "icon": "repeat",        "path": "/inventario/transferencias"},
            {"key": "inv_lotes",         "label": "Lotes",                  "icon": "layers",        "path": "/inventario/lotes"},
            {"key": "inv_historial",     "label": "Historial",              "icon": "clock",         "path": "/inventario/historial"},
            {"key": "ventas",            "label": "Ventas y Pedidos",       "icon": "shopping-cart", "path": "/ventas"},
            {"key": "facturas",          "label": "Finanzas y Facturación", "icon": "file-text",     "path": "/finanzas"},
            {"key": "ordenes_compra",    "label": "Órdenes de Compra",      "icon": "clipboard",     "path": "/compras"},
            {"key": "proveedores",       "label": "Proveedores",            "icon": "truck",         "path": "/proveedores"},
            {"key": "reportes",          "label": "Reportes Ejecutivos",    "icon": "bar-chart",     "path": "/reportes"},
            {"key": "config",            "label": "Configuración",          "icon": "settings",      "path": "/config"},
        ],
        "dashboard_widgets": [
            "ventas_totales", "stock_critico", "facturas_pendientes",
            "ordenes_activas", "mapa_agentes",
        ],
    },

    "ventas": {
        "panel_type":  "ventas",
        "agent":       "commercial",
        "agent_label": "AgenteComercial",
        "agent_color": "#3b82f6",
        "sidebar_items": [
            {"key": "dashboard", "label": "Mi Dashboard",          "icon": "grid",           "path": "/dashboard/ventas"},
            {"key": "pedidos",   "label": "Mis Pedidos",           "icon": "shopping-cart",  "path": "/ventas/pedidos"},
            {"key": "clientes",  "label": "Clientes",              "icon": "users",          "path": "/ventas/clientes"},
            {"key": "productos", "label": "Productos Disponibles", "icon": "box",            "path": "/ventas/productos"},
            {"key": "reportes",  "label": "Mis Reportes",          "icon": "bar-chart",      "path": "/ventas/reportes"},
            {"key": "chat_ia",   "label": "Chat IA",               "icon": "message-circle", "path": "/chat"},
        ],
        "dashboard_widgets": [
            "pedidos_hoy", "productos_mas_vendidos", "meta_del_mes",
        ],
    },

    "finanzas": {
        "panel_type":  "finanzas",
        "agent":       "financial",
        "agent_label": "AgenteFinanciero",
        "agent_color": "#22c55e",
        "sidebar_items": [
            {"key": "dashboard",      "label": "Dashboard Financiero", "icon": "grid",           "path": "/dashboard/finanzas"},
            {"key": "facturas",       "label": "Facturas",             "icon": "file-text",      "path": "/finanzas/facturas"},
            {"key": "pagos",          "label": "Pagos",                "icon": "credit-card",    "path": "/finanzas/pagos"},
            {"key": "ordenes_compra", "label": "Órdenes de Compra",   "icon": "clipboard",      "path": "/finanzas/compras"},
            {"key": "proveedores",    "label": "Proveedores",          "icon": "truck",          "path": "/finanzas/proveedores"},
            {"key": "reportes",       "label": "Reportes Financieros", "icon": "bar-chart",      "path": "/finanzas/reportes"},
            {"key": "chat_ia",        "label": "Chat IA",              "icon": "message-circle", "path": "/chat"},
        ],
        "dashboard_widgets": [
            "facturas_pendientes_cobro", "pagos_del_dia", "balance_del_mes",
        ],
    },

    "logistica": {
        "panel_type":  "logistica",
        "agent":       "logistics",
        "agent_label": "AgenteLogístico",
        "agent_color": "#f97316",
        "sidebar_items": [
            {"key": "dashboard",          "label": "Dashboard Logístico", "icon": "grid",           "path": "/dashboard/logistica"},
            {"key": "movimientos",        "label": "Movimientos",         "icon": "activity",       "path": "/logistica/movimientos"},
            {"key": "inv_stock",          "label": "Stock",               "icon": "box",            "path": "/inventario/stock"},
            {"key": "inv_entradas",       "label": "Entradas",            "icon": "arrow-down",     "path": "/inventario/entradas"},
            {"key": "inv_salidas",        "label": "Salidas",             "icon": "arrow-up",       "path": "/inventario/salidas"},
            {"key": "inv_transferencias", "label": "Transferencias",      "icon": "repeat",         "path": "/inventario/transferencias"},
            {"key": "inv_lotes",          "label": "Lotes",               "icon": "layers",         "path": "/inventario/lotes"},
            {"key": "ordenes_compra",     "label": "Órdenes de Compra",   "icon": "clipboard",      "path": "/logistica/compras"},
            {"key": "proveedores",        "label": "Proveedores",         "icon": "truck",          "path": "/logistica/proveedores"},
            {"key": "chat_ia",            "label": "Chat IA",             "icon": "message-circle", "path": "/chat"},
        ],
        "dashboard_widgets": [
            "alertas_stock_bajo", "ordenes_en_transito", "proveedores_activos",
        ],
    },

    "gerencia": {
        "panel_type":  "gerencia",
        "agent":       "analytics",
        "agent_label": "AgenteAnalítico",
        "agent_color": "#a855f7",
        "sidebar_items": [
            {"key": "dashboard",  "label": "Dashboard Ejecutivo", "icon": "grid",           "path": "/dashboard/gerencia"},
            {"key": "ventas_kpi", "label": "Ventas del Período",  "icon": "trending-up",    "path": "/gerencia/ventas"},
            {"key": "costos",     "label": "Costos y Márgenes",   "icon": "dollar-sign",    "path": "/gerencia/costos"},
            {"key": "comparativa","label": "Comparativa por Área","icon": "bar-chart",      "path": "/gerencia/comparativa"},
            {"key": "chat_ia",    "label": "Chat IA",             "icon": "message-circle", "path": "/chat"},
        ],
        "dashboard_widgets": [
            "ingresos_vs_costos", "margen_bruto", "top_productos", "tendencia_ventas",
        ],
    },

    "operador": {
        "panel_type":  "operador",
        "agent":       "logistics",
        "agent_label": "AgenteLogístico",
        "agent_color": "#f97316",
        "sidebar_items": [
            {"key": "inv_stock",    "label": "Stock",    "icon": "box",            "path": "/inventario/stock"},
            {"key": "inv_entradas", "label": "Entradas", "icon": "arrow-down",     "path": "/inventario/entradas"},
            {"key": "inv_salidas",  "label": "Salidas",  "icon": "arrow-up",       "path": "/inventario/salidas"},
            {"key": "chat_ia",      "label": "Chat IA",  "icon": "message-circle", "path": "/chat"},
        ],
        "dashboard_widgets": ["stock_critico"],
    },
}


# ── PanelConfigService ─────────────────────────────────────────────────────────

class PanelConfigService:
    def get_config(self, rol: str, payload: dict) -> dict:
        config = _PANEL_CONFIG.get(rol, _PANEL_CONFIG["operador"])
        return {
            **config,
            "allowed_modules": sorted(get_allowed_modules(rol)),
            "username":  payload.get("username"),
            "tenant_id": payload.get("tenant_id"),
        }


# ── PanelDataService ───────────────────────────────────────────────────────────

class PanelDataService:
    def __init__(self, db: Session, tenant_id: str) -> None:
        self._repo = PanelDataRepository(db, tenant_id)
        self._db   = db
        self._tid  = tenant_id

    def get_pedidos(self)       -> list[dict]: return self._repo.get_pedidos()
    def get_clientes(self)      -> list[dict]: return self._repo.get_clientes()
    def get_productos(self)     -> list[dict]: return self._repo.get_productos()
    def get_facturas(self)      -> list[dict]: return self._repo.get_facturas()
    def get_pagos(self)         -> list[dict]: return self._repo.get_pagos()
    def get_ordenes_compra(self)-> list[dict]: return self._repo.get_ordenes_compra()
    def get_proveedores(self)   -> list[dict]: return self._repo.get_proveedores()
    def get_kpis(self)          -> dict:       return get_kpis_data(self._tid, self._db)

    def get_historial(
        self,
        fecha_desde: str | None,
        fecha_hasta: str | None,
        buscar: str | None,
        page: int,
        per_page: int = 50,
    ) -> tuple[list[dict], int]:
        return self._repo.get_historial(fecha_desde, fecha_hasta, buscar, page, per_page)


# ── UserManagementService ─────────────────────────────────────────────────────

class UserManagementService:
    def __init__(self, db: Session, tenant_id: str) -> None:
        self._repo = UserRepository(db, tenant_id)

    def list_users(self) -> dict:
        tenant = self._repo.get_tenant()
        limit  = self._repo.get_users_limit(tenant) if tenant else None
        users  = self._repo.list_users()
        return {
            "items": [
                {
                    "id":         u.id,
                    "username":   u.username,
                    "nombre":     u.nombre,
                    "rol":        u.rol,
                    "activo":     u.activo,
                    "created_at": u.created_at.isoformat() if u.created_at else None,
                    "last_login": u.last_login.isoformat() if u.last_login else None,
                }
                for u in users
            ],
            "total":        len(users),
            "active_count": sum(1 for u in users if u.activo),
            "limit":        limit,
            "plan":         tenant.plan if tenant else "—",
        }

    def create_user(self, dto: CreateUserDTO) -> dict:
        tenant = self._repo.get_tenant()
        limit  = self._repo.get_users_limit(tenant) if tenant else None
        if limit is not None and self._repo.count_active_users() >= limit:
            raise HTTPException(
                status_code=403,
                detail=f"Plan '{tenant.plan}': límite de {limit} usuarios activos alcanzado.",
            )
        if dto.rol not in _VALID_ROLES:
            raise HTTPException(status_code=400, detail=f"Rol inválido: {dto.rol}")
        if len(dto.password) < 8:
            raise HTTPException(status_code=400, detail="Contraseña mínimo 8 caracteres.")
        if self._repo.username_exists(dto.username):
            raise HTTPException(status_code=409, detail=f"El usuario '{dto.username}' ya existe.")
        pw_hash = bcrypt.hashpw(dto.password.encode(), bcrypt.gensalt()).decode()
        u = self._repo.create_user(dto.username, pw_hash, dto.nombre, dto.rol)
        return {"id": u.id}

    def update_role(self, user_id: int, dto: UpdateRoleDTO, caller_id: int) -> None:
        if dto.rol not in _VALID_ROLES:
            raise HTTPException(status_code=400, detail=f"Rol inválido: {dto.rol}")
        user = self._repo.get_user(user_id)
        if not user:
            raise HTTPException(status_code=404, detail="Usuario no encontrado.")
        if user.id == caller_id:
            raise HTTPException(status_code=403, detail="No puedes cambiar tu propio rol.")
        self._repo.update_role(user, dto.rol)

    def toggle_user(self, user_id: int, caller_id: int) -> bool:
        user = self._repo.get_user(user_id)
        if not user:
            raise HTTPException(status_code=404, detail="Usuario no encontrado.")
        if user.id == caller_id:
            raise HTTPException(status_code=403, detail="No puedes desactivarte a ti mismo.")
        return self._repo.toggle_activo(user)

    def reset_password(self, user_id: int, dto: ResetPasswordDTO) -> None:
        if len(dto.new_password) < 8:
            raise HTTPException(status_code=400, detail="Contraseña mínimo 8 caracteres.")
        user = self._repo.get_user(user_id)
        if not user:
            raise HTTPException(status_code=404, detail="Usuario no encontrado.")
        pw_hash = bcrypt.hashpw(dto.new_password.encode(), bcrypt.gensalt()).decode()
        self._repo.update_password(user, pw_hash)
