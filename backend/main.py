from contextlib import asynccontextmanager
from fastapi import FastAPI, Header, Request, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from starlette.middleware.base import BaseHTTPMiddleware
from fastapi.responses import FileResponse
from fastapi.openapi.docs import get_swagger_ui_html, get_redoc_html
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from backend.limiter import limiter
from backend.core.config import settings
from backend.core.logging_config import setup_logging
from dotenv import load_dotenv
import os
from pathlib import Path

NO_CACHE = {"Cache-Control": "no-cache, no-store, must-revalidate", "Pragma": "no-cache"}

load_dotenv()
setup_logging()

# Get project root directory (parent of backend/)
PROJECT_ROOT = Path(__file__).parent.parent

from backend.database.connection import init_db
from backend.api.routes import api_router
from backend.api.routes_auth import router as auth_router
from backend.api.routes_sync import router as sync_router
from backend.api.routes_admin import router as admin_router
from backend.api.routes_wizard import router as wizard_router
from backend.features.panels.router import router as panels_router
from backend.features.chat.router import router as agents_router
from backend.routers.movimientos import router as movimientos_router
from backend.features.clientes.router import router as clientes_router
from backend.features.finanzas.router import router as finanzas_router
from backend.features.productos.router import router as productos_router
from backend.features.categorias.router import router as categorias_router
from backend.features.pedidos.router import router as pedidos_router
from backend.features.super_admin.router import router as super_admin_router
from backend.features.credito.router import router as credito_router
from backend.features.pos.router import router as pos_router
from backend.features.sunat.router import router as sunat_router
from backend.features.comprobantes.router import router as comprobantes_router
from backend.features.trazabilidad.router import router as trazabilidad_router
from backend.features.trazabilidad.router import public_router as trazabilidad_public_router
from backend.features.analytics.router import router as analytics_router
from backend.features.compras.router import router as compras_router
from backend.features.crm.router import router as crm_router
from backend.features.reportes.router import router as reportes_router
from backend.features.reportes.router import public_router as reportes_public_router
from backend.features.reportes.router import bi_router as reportes_bi_router
from backend.features.publico.router import router as publico_router

# Docs protegidos por ?secret=ADMIN_SECRET (accesibles en producción con la clave)
_ENABLE_DOCS  = os.getenv("ENABLE_DOCS", "false").lower() == "true"
# Secret para acceder a /admin — requerido en producción
_ADMIN_SECRET = (os.getenv("ADMIN_SECRET") or "").strip()
if not _ADMIN_SECRET:
    raise RuntimeError("ADMIN_SECRET env var is required — set it before starting the server")
if not os.getenv("DATABASE_URL"):
    raise RuntimeError("DATABASE_URL env var is required — set it before starting the server")


@asynccontextmanager
async def lifespan(app: FastAPI):
    from backend.events.handlers.trazabilidad_handler import register_handlers
    register_handlers()
    init_db()
    yield


app = FastAPI(
    title="DistriBot API",
    description="Asistente de almacén con IA — Multi-tenant",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs"            if _ENABLE_DOCS else None,
    redoc_url="/redoc"          if _ENABLE_DOCS else None,
    openapi_url="/openapi.json" if _ENABLE_DOCS else None,
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_middleware(SlowAPIMiddleware)

_origins = [o.strip() for o in os.getenv("ALLOWED_ORIGINS", "").split(",") if o.strip()]
_is_prod = os.getenv("ENVIRONMENT", "development").lower() == "production"
if _is_prod and not _origins:
    raise RuntimeError("ALLOWED_ORIGINS no configurado — requerido en producción")
_allow_credentials = bool(_origins) and "*" not in _origins

app.add_middleware(
    CORSMiddleware,
    allow_origins=_origins if _origins else ["*"],
    allow_credentials=_allow_credentials,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "x-api-key", "x-tenant-id", "x-admin-secret"],
)

# ─── Routers API ──────────────────────────────────
app.include_router(api_router,   prefix="/api")
app.include_router(auth_router)
app.include_router(sync_router)
app.include_router(admin_router)
app.include_router(wizard_router)
app.include_router(panels_router)
app.include_router(agents_router)
app.include_router(movimientos_router)
app.include_router(productos_router)
app.include_router(categorias_router)
app.include_router(clientes_router)
app.include_router(finanzas_router)
app.include_router(pedidos_router)
app.include_router(super_admin_router)
app.include_router(credito_router)
app.include_router(pos_router)
app.include_router(sunat_router)
app.include_router(comprobantes_router)
app.include_router(trazabilidad_router)
app.include_router(trazabilidad_public_router)
app.include_router(analytics_router)
app.include_router(compras_router)
app.include_router(crm_router)
app.include_router(reportes_router)
app.include_router(reportes_public_router)
app.include_router(reportes_bi_router)
app.include_router(publico_router)

# ─── Health ───────────────────────────────────────
@app.get("/health")
def health():
    return {"status": "ok"}

# ─── Frontend ─────────────────────────────────────
FRONTEND_DIR = PROJECT_ROOT / "frontend"
DIST_DIR = FRONTEND_DIR / "dist"

def _dashboard_html() -> Path:
    """Retorna la ruta del dashboard.html: desde dist si existe, sino desde pages."""
    dist_html = DIST_DIR / "dashboard.html"
    return dist_html if dist_html.exists() else FRONTEND_DIR / "pages" / "dashboard.html"

@app.get("/")
def landing_page():
    return FileResponse(str(FRONTEND_DIR / "pages" / "landing.html"), headers=NO_CACHE)

# ─── Dashboard por rol ────────────────────────
_DASHBOARD_ROLES = {"admin", "ventas", "finanzas", "logistica", "gerencia", "operador"}

@app.get("/dashboard/{rol}")
def dashboard_panel(rol: str):
    if rol not in _DASHBOARD_ROLES:
        raise HTTPException(status_code=404)
    return FileResponse(str(_dashboard_html()), headers=NO_CACHE)

@app.get("/login")
def login_page():
    return FileResponse(str(FRONTEND_DIR / "login.html"), headers=NO_CACHE)

@app.get("/wizard", include_in_schema=False)
def wizard_page():
    return FileResponse(str(FRONTEND_DIR / "pages" / "wizard.html"), headers=NO_CACHE)

@app.get("/admin", include_in_schema=False)
def admin_page(x_admin_secret: str = Header(default="")):
    if x_admin_secret != _ADMIN_SECRET:
        raise HTTPException(status_code=404)
    return FileResponse(str(FRONTEND_DIR / "pages" / "admin.html"), headers=NO_CACHE)

@app.get("/super-admin", include_in_schema=False)
def super_admin_page(secret: str = Query(default="")):
    if secret != _ADMIN_SECRET:
        raise HTTPException(status_code=404, detail="Invalid or missing secret")
    return FileResponse(str(FRONTEND_DIR / "pages" / "super-admin.html"), headers=NO_CACHE)

@app.get("/openapi.json", include_in_schema=False)
def openapi_json(secret: str = Query(default="")):
    if secret != _ADMIN_SECRET:
        raise HTTPException(status_code=404)
    return app.openapi()

@app.get("/docs", include_in_schema=False)
def docs_ui(secret: str = Query(default="")):
    if secret != _ADMIN_SECRET:
        raise HTTPException(status_code=404)
    return get_swagger_ui_html(
        openapi_url=f"/openapi.json?secret={secret}",
        title="DistriBot API — Docs",
    )

@app.get("/redoc", include_in_schema=False)
def redoc_ui(secret: str = Query(default="")):
    if secret != _ADMIN_SECRET:
        raise HTTPException(status_code=404)
    return get_redoc_html(
        openapi_url=f"/openapi.json?secret={secret}",
        title="DistriBot API — ReDoc",
    )

@app.get("/terminos", include_in_schema=False)
def terminos_page():
    return FileResponse(f"{FRONTEND_DIR}/legal/terminos.html", headers=NO_CACHE)

@app.get("/privacidad", include_in_schema=False)
def privacidad_page():
    return FileResponse(f"{FRONTEND_DIR}/legal/privacidad.html", headers=NO_CACHE)

@app.get("/cookies", include_in_schema=False)
def cookies_page():
    return FileResponse(f"{FRONTEND_DIR}/legal/cookies.html", headers=NO_CACHE)

@app.get("/sla", include_in_schema=False)
def sla_page():
    return FileResponse(f"{FRONTEND_DIR}/legal/sla.html", headers=NO_CACHE)

class StaticCacheMiddleware(BaseHTTPMiddleware):
    """Agrega cache headers a archivos estáticos (CSS/JS/imágenes).

    Fuera de producción no se cachea nada: con max-age=86400 el navegador ni
    siquiera revalidaba, así que una edición de CSS o JS no se veía hasta
    vaciar la caché a mano.
    """
    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        if request.url.path.startswith("/static/"):
            # No cachear archivos críticos de auth/seguridad
            if any(x in request.url.path for x in ["/auth.js", "/login.js", "/dashboard.js"]):
                response.headers["Cache-Control"] = "no-cache, must-revalidate"
            elif settings.is_production:
                response.headers["Cache-Control"] = "public, max-age=86400"
            else:
                response.headers["Cache-Control"] = "no-cache, must-revalidate"
        return response

app.add_middleware(StaticCacheMiddleware)

if os.path.exists(FRONTEND_DIR):
    static_dir = DIST_DIR if (DIST_DIR / "dashboard.html").exists() else FRONTEND_DIR
    app.mount("/static", StaticFiles(directory=static_dir), name="static")