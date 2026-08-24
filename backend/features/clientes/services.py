from fastapi import HTTPException
from sqlalchemy.orm import Session

from backend.core.documentos import validar_documento
from backend.database.models import Cliente

from .dtos import ClienteCreateDTO, ClienteDTO, ClienteUpdateDTO
from .repositories import ClienteRepository

_LIMITE_CLIENTES = 5000


def _to_dto(c: Cliente) -> ClienteDTO:
    td = c.tipo_documento
    return ClienteDTO(
        id=c.id,
        nombre=c.nombre,
        tipo_documento_id=c.tipo_documento_id,
        tipo_documento=td.nombre if td else None,
        numero_documento=c.numero_documento,
        telefono=c.telefono,
        email=c.email,
        direccion=c.direccion,
        activo=c.activo,
        created_at=c.created_at.isoformat() if c.created_at else None,
    )


class ClienteService:
    def __init__(self, db: Session, tenant_id: str) -> None:
        self._repo = ClienteRepository(db, tenant_id)
        self._db   = db

    def listar(
        self,
        nombre: str | None,
        numero_documento: str | None,
        activo: bool | None,
        page: int,
    ) -> dict:
        items, total, total_activos = self._repo.listar(nombre, numero_documento, activo, page)
        return {
            "items":         [_to_dto(c).model_dump() for c in items],
            "total":         total,
            "page":          page,
            "per_page":      50,
            "total_activos": total_activos,
            "limite":        _LIMITE_CLIENTES,
        }

    def crear(self, dto: ClienteCreateDTO, usuario_id: int) -> ClienteDTO:
        if self._repo.contar_activos() >= _LIMITE_CLIENTES:
            raise HTTPException(
                status_code=400,
                detail=f"Limite de {_LIMITE_CLIENTES} clientes activos alcanzado",
            )

        num_doc = (dto.numero_documento or "").strip()
        if num_doc and self._repo.get_by_documento(num_doc):
            raise HTTPException(status_code=400, detail=f"Ya existe un cliente con documento {num_doc}")

        tipo = None
        if dto.tipo_documento_id:
            tipo = self._repo.get_tipo_documento(dto.tipo_documento_id)
            if not tipo:
                raise HTTPException(status_code=400, detail="Tipo de documento invalido")
        validar_documento(tipo.nombre if tipo else None, num_doc)

        cliente = Cliente(
            tenant_id=self._repo._tenant_id,
            nombre=dto.nombre,
            tipo_documento_id=dto.tipo_documento_id,
            numero_documento=num_doc,
            telefono=dto.telefono or "",
            email=dto.email or "",
            direccion=dto.direccion or "",
        )
        self._db.add(cliente)
        self._db.commit()
        self._db.refresh(cliente)

        self._repo.auditar(usuario_id, "crear", cliente.id, datos_nue=_to_dto(cliente).model_dump())
        return _to_dto(cliente)

    def actualizar(self, cliente_id: int, dto: ClienteUpdateDTO, usuario_id: int) -> ClienteDTO:
        cliente = self._repo.get_by_id_activo(cliente_id)
        if not cliente:
            raise HTTPException(status_code=404, detail="Cliente no encontrado")

        datos_ant = _to_dto(cliente).model_dump()

        if dto.nombre is not None:
            cliente.nombre = dto.nombre
        if dto.tipo_documento_id is not None:
            if not self._repo.get_tipo_documento(dto.tipo_documento_id):
                raise HTTPException(status_code=400, detail="Tipo de documento invalido")
            cliente.tipo_documento_id = dto.tipo_documento_id
        if dto.numero_documento is not None:
            num_doc = dto.numero_documento.strip()
            if num_doc and num_doc != cliente.numero_documento:
                if self._repo.get_by_documento(num_doc, excluir_id=cliente_id):
                    raise HTTPException(status_code=400, detail=f"Ya existe otro cliente con documento {num_doc}")
            cliente.numero_documento = num_doc

        # Valida contra el tipo final (el nuevo si cambió, si no el que ya tenía)
        tipo = self._repo.get_tipo_documento(cliente.tipo_documento_id) if cliente.tipo_documento_id else None
        validar_documento(tipo.nombre if tipo else None, cliente.numero_documento)
        if dto.telefono is not None:
            cliente.telefono = dto.telefono
        if dto.email is not None:
            cliente.email = dto.email
        if dto.direccion is not None:
            cliente.direccion = dto.direccion

        self._db.commit()
        self._db.refresh(cliente)

        self._repo.auditar(usuario_id, "actualizar", cliente.id,
                           datos_ant=datos_ant, datos_nue=_to_dto(cliente).model_dump())
        return _to_dto(cliente)

    def desactivar(self, cliente_id: int, usuario_id: int) -> None:
        cliente = self._repo.get_by_id_activo(cliente_id)
        if not cliente:
            raise HTTPException(status_code=404, detail="Cliente no encontrado")

        pedidos = self._repo.contar_pedidos_activos(cliente_id)
        if pedidos > 0:
            raise HTTPException(
                status_code=400,
                detail=f"No se puede desactivar: tiene {pedidos} pedido(s) activo(s)",
            )

        datos_ant = _to_dto(cliente).model_dump()
        cliente.activo = False
        self._db.commit()

        self._repo.auditar(usuario_id, "desactivar", cliente.id, datos_ant=datos_ant)
