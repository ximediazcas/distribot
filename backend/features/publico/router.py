"""Endpoints públicos de la landing.

Sin autenticación a propósito: los consume la web pública. Cualquier dato que
se agregue acá queda expuesto a internet, así que el router se limita a
agregados y a nombres con consentimiento expreso (ver repositories.py).
El rate limiting lo aplica SlowAPI globalmente en backend/main.py.
"""

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from backend.core.responses import ok
from backend.database.connection import get_db_dep

from .services import PublicoService

router = APIRouter(prefix="/api/publico", tags=["publico"])


@router.get("/landing")
def get_landing(response: Response, db: Session = Depends(get_db_dep)):
    """Datos reales para la landing: referencias opt-in y estadísticas globales."""
    data = PublicoService(db).get_landing()
    # Que el CDN absorba el tráfico anónimo antes de que llegue a la app.
    response.headers["Cache-Control"] = "public, max-age=300"
    return ok(data=data.model_dump(), message="Datos de landing obtenidos")
