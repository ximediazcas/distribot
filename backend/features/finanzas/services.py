from datetime import datetime

from fastapi import HTTPException
from sqlalchemy.orm import Session

from backend.core.documentos import validar_documento
from backend.database.models import Factura, OrdenCompra, Pago, Proveedor, ProveedorProducto

from .dtos import (
    AnularFacturaDTO,
    FacturaCreateDTO,
    FacturaDTO,
    OrdenCreateDTO,
    OrdenDTO,
    OrdenEstadoDTO,
    OrdenUpdateDTO,
    PagoCreateDTO,
    PagoDTO,
    ProveedorCreateDTO,
    ProveedorDTO,
    ProveedorUpdateDTO,
)
from .repositories import (
    FacturasRepository,
    OrdenesRepository,
    PagosRepository,
    ProveedoresRepository,
)

IGV_RATE            = 0.18
_LIMITE_PROVEEDORES = 500

_TRANSICIONES_ORDEN: dict[str, set] = {
    "pendiente":  {"aprobada", "cancelada"},
    "aprobada":   {"en_proceso", "cancelada", "recibida"},
    "en_proceso": {"recibida", "cancelada"},
}
_TRANSICIONES_ROL: dict[str, dict[str, set]] = {
    "finanzas":  {
        "pendiente":  {"aprobada", "cancelada"},
        "en_proceso": {"cancelada"},          # finanzas no recibe mercadería
    },
    "logistica": {
        "aprobada":   {"recibida"},
        "en_proceso": {"recibida"},
    },
}

# Una orden solo se edita mientras no esté cerrada
_ESTADOS_ORDEN_EDITABLE = {"pendiente", "aprobada", "en_proceso"}


# ── Helpers de serialización ───────────────────────────────────────────────────

def _factura_dto(f: Factura) -> FacturaDTO:
    return FacturaDTO(
        id=f.id, numero=f.numero,
        cliente=f.cliente.nombre if f.cliente else "—",
        cliente_id=f.cliente_id,
        items=[
            {"producto": li.producto, "cantidad": float(li.cantidad),
             "precio_unit": float(li.precio_unit), "subtotal": float(li.subtotal)}
            for li in (f.lineas or [])
        ],
        subtotal=float(f.subtotal), igv=float(f.igv), total=float(f.total),
        estado=f.estado,
        fecha=f.fecha.isoformat() if f.fecha else None,
    )


def _pago_dto(p: Pago) -> PagoDTO:
    return PagoDTO(
        id=p.id, factura_id=p.factura_id,
        monto=float(p.monto), metodo=p.metodo,
        referencia=p.referencia,
        fecha=p.fecha.isoformat() if p.fecha else None,
    )


def _orden_dto(o: OrdenCompra) -> OrdenDTO:
    return OrdenDTO(
        id=o.id, proveedor_id=o.proveedor_id,
        proveedor=o.proveedor.nombre if o.proveedor else "—",
        items=[
            {"producto_id": li.producto_id, "nombre": li.nombre,
             "cantidad": float(li.cantidad), "precio_unit": float(li.precio_unit),
             "subtotal": float(li.subtotal)}
            for li in (o.lineas or [])
        ],
        total=float(o.total), estado=o.estado,
        fecha_creacion=o.fecha_creacion.isoformat() if o.fecha_creacion else None,
        fecha_entrega=o.fecha_entrega.isoformat() if o.fecha_entrega else None,
    )


def _proveedor_dto(p: Proveedor) -> ProveedorDTO:
    td = p.tipo_documento
    return ProveedorDTO(
        id=p.id, nombre=p.nombre,
        tipo_documento_id=p.tipo_documento_id,
        tipo_documento=td.nombre if td else None,
        numero_documento=p.numero_documento,
        contacto=p.contacto, telefono=p.telefono, email=p.email,
        tiempo_entrega_dias=p.tiempo_entrega_dias,
        rating=float(p.rating) if p.rating else 0,
        activo=p.activo,
        created_at=p.created_at.isoformat() if p.created_at else None,
    )


# ── FacturasService ────────────────────────────────────────────────────────────

class FacturasService:
    def __init__(self, db: Session, tenant_id: str) -> None:
        self._repo = FacturasRepository(db, tenant_id)
        self._db   = db

    def listar(self, estado, cliente_id, fecha_desde, fecha_hasta, page) -> dict:
        items, total = self._repo.listar(estado, cliente_id, fecha_desde, fecha_hasta, page)
        return {"items": [_factura_dto(f).model_dump() for f in items], "total": total, "page": page}

    def crear(self, dto: FacturaCreateDTO, usuario_id: int) -> FacturaDTO:
        if not self._repo.get_cliente(dto.cliente_id):
            raise HTTPException(status_code=404, detail="Cliente no encontrado")

        items_data = []
        for item in dto.items:
            d = item.model_dump()
            d["subtotal"] = round(d["cantidad"] * d["precio_unit"], 2)
            items_data.append(d)

        subtotal = round(sum(i["subtotal"] for i in items_data), 2)
        igv      = round(subtotal * IGV_RATE, 2)
        total    = round(subtotal + igv, 2)

        factura = Factura(
            tenant_id=self._repo._tenant_id, cliente_id=dto.cliente_id,
            numero=self._repo.next_numero(),
            subtotal=subtotal, igv=igv, total=total,
            estado="pendiente", fecha=datetime.now(),
        )
        factura = self._repo.crear(factura, items_data)
        self._repo.auditar(usuario_id, "crear", factura.id, datos_nue=_factura_dto(factura).model_dump())
        return _factura_dto(factura)

    def anular(self, factura_id: int, dto: AnularFacturaDTO, usuario_id: int) -> FacturaDTO:
        factura = self._repo.get_by_id(factura_id)
        if not factura:
            raise HTTPException(status_code=404, detail="Factura no encontrada")
        if factura.estado != "pendiente":
            raise HTTPException(
                status_code=400,
                detail=f"Solo se pueden anular facturas pendientes (estado actual: {factura.estado})",
            )
        datos_ant     = _factura_dto(factura).model_dump()
        factura.estado = "anulada"
        self._db.commit()

        datos_nue = _factura_dto(factura).model_dump()
        datos_nue["motivo_anulacion"] = dto.motivo
        self._repo.auditar(usuario_id, "anular", factura.id, datos_ant=datos_ant, datos_nue=datos_nue)
        return _factura_dto(factura)


# ── PagosService ───────────────────────────────────────────────────────────────

class PagosService:
    def __init__(self, db: Session, tenant_id: str) -> None:
        self._repo        = PagosRepository(db, tenant_id)
        self._repo_fact   = FacturasRepository(db, tenant_id)
        self._db          = db

    def listar(self, factura_id, metodo, fecha_desde, fecha_hasta, page) -> dict:
        items, total = self._repo.listar(factura_id, metodo, fecha_desde, fecha_hasta, page)
        return {"items": [_pago_dto(p).model_dump() for p in items], "total": total, "page": page}

    def registrar(self, dto: PagoCreateDTO, usuario_id: int) -> PagoDTO:
        factura = self._repo_fact.get_by_id(dto.factura_id)
        if not factura:
            raise HTTPException(status_code=404, detail="Factura no encontrada")
        if factura.estado == "anulada":
            raise HTTPException(status_code=400, detail="No se puede pagar una factura anulada")

        pagado = sum(float(p.monto) for p in factura.pagos)
        saldo  = float(factura.total) - pagado
        if dto.monto > saldo + 0.01:
            raise HTTPException(
                status_code=400,
                detail=f"El monto ({dto.monto:.2f}) supera el saldo pendiente ({saldo:.2f})",
            )

        fecha_pago = datetime.fromisoformat(dto.fecha) if dto.fecha else datetime.now()
        pago = Pago(
            tenant_id=self._repo._tenant_id, factura_id=dto.factura_id,
            monto=dto.monto, metodo=dto.metodo,
            referencia=dto.referencia or "", fecha=fecha_pago,
        )
        self._db.add(pago)

        if dto.monto >= saldo - 0.01:
            factura.estado = "pagada"

        self._db.commit()
        self._db.refresh(pago)

        self._repo.auditar(usuario_id, "crear", pago.id, datos_nue=_pago_dto(pago).model_dump())
        return _pago_dto(pago)


# ── OrdenesService ─────────────────────────────────────────────────────────────

class OrdenesService:
    def __init__(self, db: Session, tenant_id: str) -> None:
        self._repo = OrdenesRepository(db, tenant_id)
        self._db   = db

    def listar(self, estado, proveedor_id, fecha_desde, fecha_hasta, page) -> dict:
        items, total = self._repo.listar(estado, proveedor_id, fecha_desde, fecha_hasta, page)
        return {"items": [_orden_dto(o).model_dump() for o in items], "total": total, "page": page}

    def crear(self, dto: OrdenCreateDTO, usuario_id: int) -> OrdenDTO:
        proveedor = self._repo.get_proveedor(dto.proveedor_id)
        if not proveedor:
            raise HTTPException(status_code=404, detail="Proveedor no encontrado")

        items_data = []
        for item in dto.items:
            d = item.model_dump()
            d["subtotal"] = round(d["cantidad"] * d["precio_unit"], 2)
            items_data.append(d)
        total = round(sum(i["subtotal"] for i in items_data), 2)

        fecha_entrega = datetime.fromisoformat(dto.fecha_entrega) if dto.fecha_entrega else None
        orden = OrdenCompra(
            tenant_id=self._repo._tenant_id, proveedor_id=dto.proveedor_id,
            total=total,
            estado="pendiente", fecha_creacion=datetime.now(),
            fecha_entrega=fecha_entrega,
        )
        orden = self._repo.crear(orden, items_data)
        self._repo.auditar(usuario_id, "crear", orden.id, datos_nue=_orden_dto(orden).model_dump())
        return _orden_dto(orden)

    def actualizar(self, orden_id: int, dto: OrdenUpdateDTO, usuario_id: int) -> OrdenDTO:
        orden = self._repo.get_by_id(orden_id)
        if not orden:
            raise HTTPException(status_code=404, detail="Orden no encontrada")
        if orden.estado not in _ESTADOS_ORDEN_EDITABLE:
            raise HTTPException(
                status_code=400,
                detail=f"No se puede editar una orden en estado '{orden.estado}'",
            )

        items_data = []
        for item in dto.items:
            d = item.model_dump()
            d["subtotal"] = round(d["cantidad"] * d["precio_unit"], 2)
            items_data.append(d)

        datos_ant           = _orden_dto(orden).model_dump()
        orden.total         = round(sum(i["subtotal"] for i in items_data), 2)
        orden.fecha_entrega = datetime.fromisoformat(dto.fecha_entrega) if dto.fecha_entrega else None
        orden = self._repo.reemplazar_items(orden, items_data)

        self._repo.auditar(usuario_id, "actualizar", orden.id,
                           datos_ant=datos_ant, datos_nue=_orden_dto(orden).model_dump())
        return _orden_dto(orden)

    def actualizar_estado(self, orden_id: int, dto: OrdenEstadoDTO, usuario_id: int, rol: str) -> OrdenDTO:
        orden = self._repo.get_by_id(orden_id)
        if not orden:
            raise HTTPException(status_code=404, detail="Orden no encontrada")

        permitidos_global = _TRANSICIONES_ORDEN.get(orden.estado, set())
        restriccion_rol   = _TRANSICIONES_ROL.get(rol, {}).get(orden.estado)
        permitidos        = restriccion_rol if restriccion_rol is not None else permitidos_global

        if dto.estado not in permitidos:
            raise HTTPException(
                status_code=400,
                detail=f"No se puede pasar de '{orden.estado}' a '{dto.estado}'. "
                       f"Transiciones permitidas: {', '.join(permitidos) or 'ninguna'}",
            )

        datos_ant    = _orden_dto(orden).model_dump()
        orden.estado = dto.estado
        self._db.commit()

        self._repo.auditar(usuario_id, "actualizar", orden.id,
                           datos_ant=datos_ant, datos_nue=_orden_dto(orden).model_dump())
        return _orden_dto(orden)


# ── ProveedoresService ────────────────────────────────────────────────────────

class ProveedoresService:
    def __init__(self, db: Session, tenant_id: str) -> None:
        self._repo = ProveedoresRepository(db, tenant_id)
        self._db   = db

    def listar(self, nombre, numero_documento, activo, page) -> dict:
        items, total, total_activos = self._repo.listar(nombre, numero_documento, activo, page)
        return {
            "items":         [_proveedor_dto(p).model_dump() for p in items],
            "total":         total,
            "page":          page,
            "total_activos": total_activos,
            "limite":        _LIMITE_PROVEEDORES,
        }

    def crear(self, dto: ProveedorCreateDTO, usuario_id: int) -> ProveedorDTO:
        if self._repo.contar_activos() >= _LIMITE_PROVEEDORES:
            raise HTTPException(
                status_code=400,
                detail=f"Limite de {_LIMITE_PROVEEDORES} proveedores activos alcanzado",
            )
        num_doc = (dto.numero_documento or "").strip()
        if num_doc and self._repo.get_by_documento(num_doc):
            raise HTTPException(status_code=400, detail=f"Ya existe un proveedor con documento {num_doc}")
        tipo = None
        if dto.tipo_documento_id:
            tipo = self._repo.get_tipo_documento(dto.tipo_documento_id)
            if not tipo:
                raise HTTPException(status_code=400, detail="Tipo de documento invalido")
        validar_documento(tipo.nombre if tipo else None, num_doc)

        prov = Proveedor(
            tenant_id=self._repo._tenant_id, nombre=dto.nombre,
            tipo_documento_id=dto.tipo_documento_id,
            numero_documento=num_doc, contacto=dto.contacto or "",
            telefono=dto.telefono or "", email=dto.email or "",
            tiempo_entrega_dias=dto.tiempo_entrega_dias or 0,
        )
        self._db.add(prov)
        self._db.commit()
        self._db.refresh(prov)
        self._repo.auditar(usuario_id, "crear", prov.id, datos_nue=_proveedor_dto(prov).model_dump())
        return _proveedor_dto(prov)

    def actualizar(self, proveedor_id: int, dto: ProveedorUpdateDTO, usuario_id: int) -> ProveedorDTO:
        prov = self._repo.get_by_id_activo(proveedor_id)
        if not prov:
            raise HTTPException(status_code=404, detail="Proveedor no encontrado")

        datos_ant = _proveedor_dto(prov).model_dump()
        if dto.tipo_documento_id is not None and not self._repo.get_tipo_documento(dto.tipo_documento_id):
            raise HTTPException(status_code=400, detail="Tipo de documento invalido")
        for campo in ("nombre", "tipo_documento_id", "numero_documento",
                      "contacto", "telefono", "email", "tiempo_entrega_dias"):
            val = getattr(dto, campo)
            if val is not None:
                setattr(prov, campo, val)

        # Valida contra el tipo final (el nuevo si cambió, si no el que ya tenía)
        tipo = self._repo.get_tipo_documento(prov.tipo_documento_id) if prov.tipo_documento_id else None
        validar_documento(tipo.nombre if tipo else None, prov.numero_documento)

        self._db.commit()
        self._db.refresh(prov)
        self._repo.auditar(usuario_id, "actualizar", prov.id,
                           datos_ant=datos_ant, datos_nue=_proveedor_dto(prov).model_dump())
        return _proveedor_dto(prov)

    def desactivar(self, proveedor_id: int, usuario_id: int) -> None:
        prov = self._repo.get_by_id_activo(proveedor_id)
        if not prov:
            raise HTTPException(status_code=404, detail="Proveedor no encontrado")
        datos_ant  = _proveedor_dto(prov).model_dump()
        prov.activo = False
        self._db.commit()
        self._repo.auditar(usuario_id, "desactivar", prov.id, datos_ant=datos_ant)

    def listar_productos(self, proveedor_id: int) -> list:
        if not self._repo.get_by_id(proveedor_id):
            raise HTTPException(status_code=404, detail="Proveedor no encontrado")
        rows = self._repo.listar_productos(proveedor_id)
        return [
            {"id": pp.id, "producto_id": p.id, "nombre": p.nombre,
             "codigo": p.codigo, "precio_compra": float(p.precio_compra or 0)}
            for pp, p in rows
        ]

    def vincular_productos(self, proveedor_id: int, producto_ids: list[int]) -> dict:
        prov = self._repo.get_by_id_activo(proveedor_id)
        if not prov:
            raise HTTPException(status_code=404, detail="Proveedor no encontrado")
        added = 0
        for pid in producto_ids:
            if not self._repo.get_vinculo(proveedor_id, pid):
                self._db.add(ProveedorProducto(
                    tenant_id=self._repo._tenant_id,
                    proveedor_id=proveedor_id,
                    producto_id=pid,
                ))
                added += 1
        self._db.commit()
        return {"added": added}

    def desvincular_producto(self, proveedor_id: int, producto_id: int) -> None:
        vínculo = self._repo.get_vinculo(proveedor_id, producto_id)
        if not vínculo:
            raise HTTPException(status_code=404, detail="Vinculo no encontrado")
        self._db.delete(vínculo)
        self._db.commit()
