from datetime import date, timedelta
from decimal import Decimal
from typing import Optional

from fastapi import HTTPException
from sqlalchemy.orm import Session

from backend.database.models import AuditLog, Cliente
from backend.dtos.common import PagedResponseDTO
from backend.features.credito.dtos import (
    AlertaCreditoDTO,
    CreditoCheckDTO,
    CreditoClienteDTO,
    CuentaCobrarDTO,
    GestionCobranzaCreateDTO,
    GestionCobranzaDTO,
)
from backend.features.credito.models import CreditoCliente, CuentaCobrar, GestionCobranza
from backend.features.credito.repositories import (
    CreditoClienteRepository,
    CuentaCobrarRepository,
    GestionCobranzaRepository,
)


def _audit(
    db: Session,
    tenant_id: str,
    usuario_id: Optional[int],
    accion: str,
    tabla: str,
    registro_id: int,
    datos_ant: Optional[dict] = None,
    datos_nue: Optional[dict] = None,
) -> None:
    db.add(
        AuditLog(
            tenant_id=tenant_id,
            usuario_id=usuario_id,
            accion=accion,
            tabla=tabla,
            registro_id=registro_id,
            datos_anteriores=datos_ant,
            datos_nuevos=datos_nue,
            fuente="crud",
        )
    )


def _credito_to_dto(cc: CreditoCliente) -> CreditoClienteDTO:
    disponible = max(Decimal("0"), cc.limite_credito - cc.saldo_actual)
    return CreditoClienteDTO(
        id=cc.id,
        cliente_id=cc.cliente_id,
        limite_credito=cc.limite_credito,
        dias_credito=cc.dias_credito,
        saldo_actual=cc.saldo_actual,
        saldo_disponible=disponible,
        estado=cc.estado,
    )


def _cuenta_to_dto(c: CuentaCobrar) -> CuentaCobrarDTO:
    today = date.today()
    venc = c.fecha_vencimiento.date() if hasattr(c.fecha_vencimiento, "date") else c.fecha_vencimiento
    dias_vencido = max(0, (today - venc).days)
    return CuentaCobrarDTO(
        id=c.id,
        cliente_id=c.cliente_id,
        factura_id=c.factura_id,
        monto_original=c.monto_original,
        monto_cobrado=c.monto_cobrado,
        saldo_pendiente=c.saldo_pendiente,
        fecha_emision=c.fecha_emision,
        fecha_vencimiento=c.fecha_vencimiento,
        estado=c.estado,
        dias_vencido=dias_vencido,
    )


def _gestion_to_dto(g: GestionCobranza) -> GestionCobranzaDTO:
    return GestionCobranzaDTO(
        id=g.id,
        cuenta_cobrar_id=g.cuenta_cobrar_id,
        usuario_id=g.usuario_id,
        tipo_contacto=g.tipo_contacto,
        resultado=g.resultado,
        promesa_fecha=g.promesa_fecha,
        promesa_monto=g.promesa_monto,
        nota=g.nota,
        created_at=g.created_at,
    )


class CreditoService:

    def check_credito_disponible(
        self,
        db: Session,
        tenant_id: str,
        cliente_id: int,
        monto: Decimal,
    ) -> CreditoCheckDTO:
        repo = CreditoClienteRepository(db, tenant_id)
        cc = repo.get_by_cliente_id(cliente_id)
        if not cc:
            return CreditoCheckDTO(
                disponible=False,
                saldo_disponible=Decimal("0"),
                limite=Decimal("0"),
                saldo_actual=Decimal("0"),
                estado="sin_credito",
                requiere_override_admin=False,
            )

        saldo_disponible = max(Decimal("0"), cc.limite_credito - cc.saldo_actual)

        if cc.estado == "bloqueado":
            return CreditoCheckDTO(
                disponible=False,
                saldo_disponible=saldo_disponible,
                limite=cc.limite_credito,
                saldo_actual=cc.saldo_actual,
                estado=cc.estado,
                requiere_override_admin=False,
            )

        if cc.estado == "suspendido":
            return CreditoCheckDTO(
                disponible=False,
                saldo_disponible=saldo_disponible,
                limite=cc.limite_credito,
                saldo_actual=cc.saldo_actual,
                estado=cc.estado,
                requiere_override_admin=True,
            )

        disponible = (cc.saldo_actual + monto) <= cc.limite_credito
        return CreditoCheckDTO(
            disponible=disponible,
            saldo_disponible=saldo_disponible,
            limite=cc.limite_credito,
            saldo_actual=cc.saldo_actual,
            estado=cc.estado,
            requiere_override_admin=False,
        )

    def get_credito_cliente(
        self, db: Session, tenant_id: str, cliente_id: int
    ) -> CreditoClienteDTO:
        repo = CreditoClienteRepository(db, tenant_id)
        cc = repo.get_by_cliente_id(cliente_id)
        if not cc:
            raise HTTPException(status_code=404, detail="El cliente no tiene crédito configurado")
        return _credito_to_dto(cc)

    def update_credito_cliente(
        self,
        db: Session,
        tenant_id: str,
        cliente_id: int,
        limite_credito: Optional[Decimal],
        dias_credito: Optional[int],
        usuario_id: Optional[int],
    ) -> CreditoClienteDTO:
        repo = CreditoClienteRepository(db, tenant_id)
        cc = repo.get_by_cliente_id(cliente_id)
        if not cc:
            raise HTTPException(status_code=404, detail="El cliente no tiene crédito configurado")

        datos_ant = {"limite_credito": str(cc.limite_credito), "dias_credito": cc.dias_credito}

        if limite_credito is not None:
            if limite_credito < cc.saldo_actual:
                raise HTTPException(
                    status_code=400,
                    detail=(
                        f"No se puede reducir el límite ({limite_credito}) "
                        f"por debajo del saldo actual ({cc.saldo_actual})"
                    ),
                )
            cc.limite_credito = limite_credito

        if dias_credito is not None:
            cc.dias_credito = dias_credito

        repo.save(cc)
        _audit(
            db, tenant_id, usuario_id, "actualizar", "credito_clientes", cc.id,
            datos_ant=datos_ant,
            datos_nue={"limite_credito": str(cc.limite_credito), "dias_credito": cc.dias_credito},
        )
        db.commit()
        db.refresh(cc)
        return _credito_to_dto(cc)

    def suspender_credito(
        self,
        db: Session,
        tenant_id: str,
        cliente_id: int,
        motivo: str,
        usuario_id: Optional[int],
    ) -> CreditoClienteDTO:
        repo = CreditoClienteRepository(db, tenant_id)
        cc = repo.get_by_cliente_id(cliente_id)
        if not cc:
            raise HTTPException(status_code=404, detail="El cliente no tiene crédito configurado")

        datos_ant = {"estado": cc.estado}
        cc.estado = "suspendido"
        repo.save(cc)
        _audit(
            db, tenant_id, usuario_id, "suspender", "credito_clientes", cc.id,
            datos_ant=datos_ant,
            datos_nue={"estado": "suspendido", "motivo": motivo},
        )
        db.commit()
        db.refresh(cc)
        return _credito_to_dto(cc)

    def reactivar_credito(
        self,
        db: Session,
        tenant_id: str,
        cliente_id: int,
        usuario_id: Optional[int],
    ) -> CreditoClienteDTO:
        repo = CreditoClienteRepository(db, tenant_id)
        cc = repo.get_by_cliente_id(cliente_id)
        if not cc:
            raise HTTPException(status_code=404, detail="El cliente no tiene crédito configurado")

        datos_ant = {"estado": cc.estado}
        cc.estado = "activo"
        repo.save(cc)
        _audit(
            db, tenant_id, usuario_id, "reactivar", "credito_clientes", cc.id,
            datos_ant=datos_ant,
            datos_nue={"estado": "activo"},
        )
        db.commit()
        db.refresh(cc)
        return _credito_to_dto(cc)

    def registrar_cuenta_cobrar(
        self,
        db: Session,
        tenant_id: str,
        factura_id: int,
        cliente_id: int,
        monto: Decimal,
        dias_credito: int,
        usuario_id: Optional[int] = None,
    ) -> CuentaCobrar:
        repo = CreditoClienteRepository(db, tenant_id)
        cc = repo.get_by_cliente_id(cliente_id)
        if cc and cc.estado == "bloqueado":
            raise HTTPException(status_code=400, detail="Cliente bloqueado — no se puede registrar crédito")

        fecha_venc = date.today() + timedelta(days=dias_credito)
        cuenta = CuentaCobrar(
            tenant_id=tenant_id,
            cliente_id=cliente_id,
            factura_id=factura_id,
            monto_original=monto,
            monto_cobrado=Decimal("0"),
            saldo_pendiente=monto,
            fecha_vencimiento=fecha_venc,
        )
        db.add(cuenta)

        if cc:
            cc.saldo_actual = cc.saldo_actual + monto
            db.add(cc)

        db.flush()
        _audit(
            db, tenant_id, usuario_id, "crear", "cuentas_cobrar", cuenta.id,
            datos_nue={"factura_id": factura_id, "monto": str(monto)},
        )
        db.commit()
        db.refresh(cuenta)
        return cuenta

    def registrar_cobro(
        self,
        db: Session,
        tenant_id: str,
        cuenta_cobrar_id: int,
        monto_cobrado: Decimal,
        usuario_id: Optional[int] = None,
    ) -> CuentaCobrar:
        cuenta_repo = CuentaCobrarRepository(db, tenant_id)
        cuenta = cuenta_repo.get_by_id(cuenta_cobrar_id)
        if not cuenta:
            raise HTTPException(status_code=404, detail="Cuenta por cobrar no encontrada")
        if cuenta.estado in ("cobrado", "castigado"):
            raise HTTPException(status_code=400, detail=f"La cuenta está en estado '{cuenta.estado}'")

        nuevo_cobrado = cuenta.monto_cobrado + monto_cobrado
        nuevo_saldo = cuenta.monto_original - nuevo_cobrado
        if nuevo_saldo < Decimal("-0.01"):
            raise HTTPException(
                status_code=400,
                detail=f"El monto cobrado supera el saldo pendiente ({cuenta.saldo_pendiente})",
            )

        datos_ant = {
            "monto_cobrado": str(cuenta.monto_cobrado),
            "saldo_pendiente": str(cuenta.saldo_pendiente),
        }
        cuenta.monto_cobrado = nuevo_cobrado
        cuenta.saldo_pendiente = max(Decimal("0"), nuevo_saldo)
        if cuenta.saldo_pendiente <= Decimal("0.01"):
            cuenta.estado = "cobrado"

        credito_repo = CreditoClienteRepository(db, tenant_id)
        cc = credito_repo.get_by_cliente_id(cuenta.cliente_id)
        if cc:
            cc.saldo_actual = max(Decimal("0"), cc.saldo_actual - monto_cobrado)
            db.add(cc)

        db.add(cuenta)
        db.flush()
        _audit(
            db, tenant_id, usuario_id, "cobrar", "cuentas_cobrar", cuenta.id,
            datos_ant=datos_ant,
            datos_nue={"monto_cobrado": str(nuevo_cobrado), "saldo_pendiente": str(cuenta.saldo_pendiente)},
        )
        db.commit()
        db.refresh(cuenta)
        return cuenta

    def get_cartera_aging(
        self,
        db: Session,
        tenant_id: str,
        tramo: str,
        page: int = 1,
        per_page: int = 20,
    ) -> PagedResponseDTO:
        repo = CuentaCobrarRepository(db, tenant_id)
        items, total = repo.list_by_aging(tramo, page, per_page)
        return PagedResponseDTO.from_repo([_cuenta_to_dto(c) for c in items], total, page, per_page)

    def get_cuentas_cobrar(
        self,
        db: Session,
        tenant_id: str,
        cliente_id: Optional[int] = None,
        estado: Optional[str] = None,
        page: int = 1,
        per_page: int = 20,
    ) -> PagedResponseDTO:
        repo = CuentaCobrarRepository(db, tenant_id)
        items, total = repo.list(page=page, per_page=per_page, cliente_id=cliente_id, estado=estado)
        return PagedResponseDTO.from_repo([_cuenta_to_dto(c) for c in items], total, page, per_page)

    def registrar_gestion(
        self,
        db: Session,
        tenant_id: str,
        body: GestionCobranzaCreateDTO,
        usuario_id: Optional[int],
    ) -> GestionCobranzaDTO:
        cuenta_repo = CuentaCobrarRepository(db, tenant_id)
        cuenta = cuenta_repo.get_by_id(body.cuenta_cobrar_id)
        if not cuenta:
            raise HTTPException(status_code=404, detail="Cuenta por cobrar no encontrada")

        gestion = GestionCobranza(
            tenant_id=tenant_id,
            cuenta_cobrar_id=body.cuenta_cobrar_id,
            usuario_id=usuario_id,
            tipo_contacto=body.tipo_contacto,
            resultado=body.resultado,
            promesa_fecha=body.promesa_fecha,
            promesa_monto=body.promesa_monto,
            nota=body.nota,
        )
        db.add(gestion)
        db.flush()
        _audit(
            db, tenant_id, usuario_id, "crear", "gestion_cobranza", gestion.id,
            datos_nue={"cuenta_cobrar_id": body.cuenta_cobrar_id, "resultado": body.resultado},
        )
        db.commit()
        db.refresh(gestion)
        return _gestion_to_dto(gestion)

    def get_gestiones(
        self, db: Session, tenant_id: str, cuenta_cobrar_id: int
    ) -> list[GestionCobranzaDTO]:
        repo = GestionCobranzaRepository(db, tenant_id)
        return [_gestion_to_dto(g) for g in repo.list_by_cuenta_cobrar(cuenta_cobrar_id)]

    def get_alertas_credito(
        self, db: Session, tenant_id: str
    ) -> list[AlertaCreditoDTO]:
        alertas: list[AlertaCreditoDTO] = []

        # 1. Clientes con saldo > 80% del límite
        creditos = (
            db.query(CreditoCliente)
            .filter(
                CreditoCliente.tenant_id == tenant_id,
                CreditoCliente.estado == "activo",
                CreditoCliente.limite_credito > 0,
            )
            .all()
        )
        for cc in creditos:
            pct = float(cc.saldo_actual) / float(cc.limite_credito) * 100
            if pct >= 80:
                cliente = db.query(Cliente).filter(Cliente.id == cc.cliente_id).first()
                nombre = cliente.nombre if cliente else f"Cliente #{cc.cliente_id}"
                alertas.append(
                    AlertaCreditoDTO(
                        cliente_id=cc.cliente_id,
                        nombre_cliente=nombre,
                        tipo="limite_80pct",
                        detalle=f"Uso de crédito al {pct:.1f}%",
                        saldo_actual=cc.saldo_actual,
                        limite_credito=cc.limite_credito,
                        porcentaje_uso=round(pct, 2),
                    )
                )

        # 2. Cuentas vencidas sin gestión en los últimos 7 días
        today = date.today()
        cuentas_vencidas = (
            db.query(CuentaCobrar)
            .filter(
                CuentaCobrar.tenant_id == tenant_id,
                CuentaCobrar.estado.in_(["pendiente", "vencido"]),
                CuentaCobrar.fecha_vencimiento < today,
            )
            .all()
        )
        gestion_repo = GestionCobranzaRepository(db, tenant_id)
        for cuenta in cuentas_vencidas:
            if not gestion_repo.has_recent_gestion(cuenta.id, days=7):
                cliente = db.query(Cliente).filter(Cliente.id == cuenta.cliente_id).first()
                nombre = cliente.nombre if cliente else f"Cliente #{cuenta.cliente_id}"
                cc = (
                    db.query(CreditoCliente)
                    .filter(
                        CreditoCliente.tenant_id == tenant_id,
                        CreditoCliente.cliente_id == cuenta.cliente_id,
                    )
                    .first()
                )
                saldo_actual = cc.saldo_actual if cc else Decimal("0")
                limite = cc.limite_credito if cc else Decimal("0")
                pct = float(saldo_actual) / float(limite) * 100 if limite else 0.0
                alertas.append(
                    AlertaCreditoDTO(
                        cliente_id=cuenta.cliente_id,
                        nombre_cliente=nombre,
                        tipo="vencido_sin_gestion",
                        detalle=f"Cuenta #{cuenta.id} vencida sin gestión en 7 días",
                        saldo_actual=saldo_actual,
                        limite_credito=limite,
                        porcentaje_uso=round(pct, 2),
                    )
                )

        return alertas
