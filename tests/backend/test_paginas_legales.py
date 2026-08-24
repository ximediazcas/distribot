"""Las cuatro páginas legales tienen que resolver a un archivo que existe.

El contrato de servicio las incorpora por referencia y fija su orden de prelación, así que
un 404 aquí es un documento contractual inaccesible, no un enlace roto cualquiera.
"""

import pytest


@pytest.mark.parametrize("ruta", ["/terminos", "/privacidad", "/cookies", "/sla"])
def test_pagina_legal_se_sirve(client, ruta):
    resp = client.get(ruta)

    assert resp.status_code == 200, f"{ruta} no se sirve"
    assert "text/html" in resp.headers["content-type"]
