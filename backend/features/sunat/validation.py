"""Validaciones locales de RUC peruano (sin llamadas externas)."""


_PESOS = [5, 4, 3, 2, 7, 6, 5, 4, 3, 2]


def validate_ruc_format(ruc: str) -> bool:
    """
    Valida formato y dígito verificador del RUC peruano.
    Algoritmo: suma ponderada de los primeros 10 dígitos, módulo 11.
    """
    if not ruc.isdigit() or len(ruc) != 11:
        return False
    total = sum(int(d) * p for d, p in zip(ruc[:10], _PESOS))
    resto = total % 11
    check = 11 - resto
    if check == 10:
        check = 0   # sum % 11 == 1
    elif check == 11:
        check = 1   # sum % 11 == 0
    return check == int(ruc[10])
