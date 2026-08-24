"""Validación de documentos de identidad peruanos.

Fuente de verdad para clientes y proveedores: el frontend puede validar lo mismo
para dar feedback inmediato, pero el rechazo real ocurre aquí.
"""

from fastapi import HTTPException

# Prefijos de RUC válidos en SUNAT:
#   10 persona natural · 15 no domiciliado · 17 sucesión indivisa · 20 persona jurídica
_RUC_PREFIJOS = ("10", "15", "17", "20")


def validar_documento(tipo: str | None, numero: str | None) -> None:
    """Lanza HTTPException 400 si el número no corresponde al tipo indicado.

    Un número vacío se acepta: el documento es opcional en clientes y proveedores.
    Un tipo desconocido no bloquea — el catálogo `tipos_documentos` puede crecer.
    """
    numero = (numero or "").strip()
    if not numero or not tipo:
        return

    tipo = tipo.strip().upper()

    if tipo == "RUC":
        if not (numero.isdigit() and len(numero) == 11):
            raise HTTPException(status_code=400, detail="El RUC debe tener 11 dígitos numéricos")
        if not numero.startswith(_RUC_PREFIJOS):
            raise HTTPException(
                status_code=400,
                detail=f"RUC inválido: debe empezar con {', '.join(_RUC_PREFIJOS)}",
            )
    elif tipo == "DNI":
        if not (numero.isdigit() and len(numero) == 8):
            raise HTTPException(status_code=400, detail="El DNI debe tener 8 dígitos numéricos")
    elif tipo == "CE":
        if not (numero.isalnum() and 8 <= len(numero) <= 12):
            raise HTTPException(
                status_code=400,
                detail="El carné de extranjería debe tener entre 8 y 12 caracteres alfanuméricos",
            )


def demo() -> None:
    """Auto-check: python -m backend.core.documentos"""
    def falla(tipo, numero):
        try:
            validar_documento(tipo, numero)
            return False
        except HTTPException:
            return True

    # Válidos
    for tipo, num in [("RUC", "20123456789"), ("RUC", "10123456789"),
                      ("DNI", "12345678"), ("CE", "001234567"),
                      ("PASAPORTE", "cualquier-cosa"),
                      ("RUC", ""), (None, "12345678")]:
        validar_documento(tipo, num)

    # Inválidos
    assert falla("RUC", "2012345678")     # 10 dígitos
    assert falla("RUC", "2012345678A")    # con letra
    assert falla("RUC", "99123456789")    # prefijo inválido
    assert falla("DNI", "1234567")        # 7 dígitos
    assert falla("DNI", "1234567A")       # con letra
    assert falla("CE", "123")             # muy corto
    print("documentos: OK")


if __name__ == "__main__":
    demo()
