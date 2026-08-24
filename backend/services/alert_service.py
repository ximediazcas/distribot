"""
backend/services/alert_service.py
Alertas de bajo stock: webhook HTTP y/o email vía Resend API.
Cooldown compartido de 1h por tenant.

Variables de entorno:
  RESEND_API_KEY  — API key de resend.com (requerido para email)
  RESEND_FROM     — dirección remitente (default: DistriBot <onboarding@resend.dev>)
                    En producción con dominio propio: alerts@distribot.com
"""

import logging
import os
from datetime import datetime, timedelta, timezone

import httpx

from backend.database.connection import get_db
from backend.database.models import Producto, Stock, Tenant

log = logging.getLogger("DistriBotAlerts")

_COOLDOWN_HOURS  = 1
_RESEND_ENDPOINT = "https://api.resend.com/emails"


def check_and_fire(tenant_id: str, sede_id: int | None = None) -> None:
    """
    Revisa productos con stock < stock_minimo para el tenant dado.
    Notifica por webhook (si tenant.webhook_url) y/o email Resend (si tenant.alert_email).
    El cooldown se activa cuando al menos un canal notificó con éxito.
    Silencia excepciones para no bloquear el flujo principal.
    """
    db = get_db()
    try:
        tenant = db.query(Tenant).filter(Tenant.id == tenant_id).first()
        if not tenant:
            return

        # Cooldown: máximo 1 alerta por hora
        if tenant.last_webhook_sent_at:
            elapsed = datetime.now(timezone.utc) - tenant.last_webhook_sent_at
            if elapsed < timedelta(hours=_COOLDOWN_HOURS):
                log.debug(f"[Alerts] cooldown activo para {tenant_id}")
                return

        # Buscar productos bajo mínimo
        query = (
            db.query(Producto, Stock)
            .join(Stock, (Stock.producto_id == Producto.id) & (Stock.tenant_id == Producto.tenant_id))
            .filter(
                Producto.tenant_id == tenant_id,
                Producto.activo,
                Stock.cantidad < Producto.stock_min,
            )
        )
        if sede_id is not None:
            query = query.filter(Stock.sede_id == sede_id)

        bajos = query.all()
        if not bajos:
            return

        items = [
            {
                "producto_id":  p.id,
                "nombre":       p.nombre,
                "stock":        s.cantidad,
                "stock_minimo": p.stock_min,
            }
            for p, s in bajos
        ]

        notificado = False

        # Canal 1: webhook HTTP
        if tenant.webhook_url:
            if not tenant.webhook_url.startswith("https://"):
                log.warning(f"[Alerts] webhook_url de {tenant_id} no es HTTPS — ignorando")
            else:
                payload = {
                    "tenant_id": tenant_id,
                    "event":     "stock_bajo_minimo",
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "productos": items,
                }
                try:
                    resp = httpx.post(
                        tenant.webhook_url, json=payload,
                        timeout=5.0, follow_redirects=False,
                    )
                    log.info(f"[Alerts] webhook enviado a {tenant_id}: HTTP {resp.status_code}")
                    if resp.status_code < 300:
                        notificado = True
                    else:
                        log.warning(f"[Alerts] webhook de {tenant_id} retornó {resp.status_code}")
                except Exception as exc:
                    log.error(f"[Alerts] error enviando webhook a {tenant_id}: {exc}")

        # Canal 2: email Resend (por tenant)
        if tenant.alert_email:
            if _send_resend_email(tenant_id, tenant.nombre, tenant.alert_email, items):
                notificado = True

        # Actualizar cooldown si al menos un canal funcionó
        if notificado:
            tenant.last_webhook_sent_at = datetime.now(timezone.utc)
            db.commit()

    except Exception as exc:
        log.error(f"[Alerts] error inesperado en check_and_fire({tenant_id}): {exc}")
    finally:
        db.close()


def _send_resend_email(tenant_id: str, tenant_nombre: str, to_addr: str, items: list) -> bool:
    """Envía email via Resend API. Retorna True si tuvo éxito."""
    api_key = os.getenv("RESEND_API_KEY")
    if not api_key:
        log.warning("[Alerts] RESEND_API_KEY no configurado — email omitido")
        return False

    from_addr = os.getenv("RESEND_FROM", "DistriBot <onboarding@resend.dev>")

    lineas_html = "".join(
        f"<li><strong>{it['nombre']}</strong>: {it['stock']} uds "
        f"<span style='color:#e74c3c'>(mínimo: {it['stock_minimo']})</span></li>"
        for it in items
    )
    html_body = f"""
    <div style="font-family:sans-serif;max-width:520px;margin:0 auto">
      <h2 style="color:#e74c3c">⚠ Alerta de stock bajo</h2>
      <p><strong>Empresa:</strong> {tenant_nombre}</p>
      <p><strong>Fecha:</strong> {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')}</p>
      <p>Los siguientes productos están por debajo del mínimo de stock:</p>
      <ul>{lineas_html}</ul>
      <hr style="border:none;border-top:1px solid #eee;margin:24px 0"/>
      <p style="color:#888;font-size:12px">DistriBot — Sistema de gestión de inventario</p>
    </div>
    """

    try:
        resp = httpx.post(
            _RESEND_ENDPOINT,
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json={
                "from":    from_addr,
                "to":      [to_addr],
                "subject": f"[DistriBot] Alerta stock bajo — {tenant_nombre}",
                "html":    html_body,
            },
            timeout=8.0,
        )
        if resp.status_code in (200, 201):
            log.info(f"[Alerts] email Resend enviado a {to_addr} para {tenant_id}")
            return True
        else:
            log.error(f"[Alerts] Resend retornó {resp.status_code}: {resp.text}")
            return False
    except Exception as exc:
        log.error(f"[Alerts] error enviando email Resend para {tenant_id}: {exc}")
        return False
