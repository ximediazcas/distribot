"""
Lote 5 — consistencia visual (B17/B18).

No hay runner JS instalado, así que estas comprobaciones son estáticas sobre
los fuentes: barato y suficiente para que la regresión salte en CI.
  B17: summaryCard() emite .kpi-card y todos sus modificadores existen en CSS.
  B18: ningún font-family inline en JS; la familia se define solo en CSS
       (o en FONT, para Chart.js, que no lee variables CSS).
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
JS   = sorted((ROOT / "frontend" / "js").rglob("*.js"))
CSS  = (ROOT / "frontend" / "css" / "dashboard.css").read_text(encoding="utf-8")
SHARED = (ROOT / "frontend" / "js" / "dashboard" / "shared.js").read_text(encoding="utf-8")


class TestTarjetaKpiUnica:
    def test_summary_card_emite_kpi_card(self):
        """Antes summaryCard pintaba su propia tarjeta con estilos inline."""
        assert 'class="kpi-card' in SHARED
        assert "border-radius:8px" not in SHARED  # el estilo inline viejo

    def test_modificadores_de_color_existen_en_css(self):
        mods = set(re.findall(r'"(kpi-(?:blue|yellow|red|green))"', SHARED))
        assert mods, "summaryCard debería declarar modificadores de color"
        for mod in mods:
            assert f".kpi-card.{mod}" in CSS, mod

    def test_sin_barra_de_acento(self):
        """La tarjeta no lleva franja superior: cualquier variante (border-top,
        inset shadow, ::before o background) se deforma contra el border-radius
        en las esquinas. El color va solo en el número."""
        bloque = CSS[CSS.index(".kpi-card {"):CSS.index(".kpi-card:hover")]
        assert "border-top:" not in bloque
        assert "inset"       not in bloque
        assert "linear-gradient" not in bloque
        assert ".kpi-card::before { content: none; }" in CSS

    def test_modificadores_tinen_el_valor(self):
        for mod in ("blue", "yellow", "red", "green"):
            assert re.search(rf"\.kpi-card\.kpi-{mod}\s+\.kpi-value", CSS), mod

    def test_fila_kpi_sin_fondo_propio(self):
        """app.css da a .kpi-row fondo blanco y borde inferior (franja continua);
        con tarjetas separadas por gap eso asoma como un rectángulo detrás."""
        i = CSS.index(".kpi-row {")
        bloque = CSS[i:CSS.index("}", i)]
        assert "background: transparent" in bloque
        assert "border-bottom: none" in bloque

    def test_clases_que_usa_summary_card_estan_definidas(self):
        for clase in ("kpi-card", "kpi-label", "kpi-value", "kpi-sub", "kpi-trend", "kpi-hint"):
            assert f".{clase}" in CSS, clase


class TestTipografia:
    def test_sin_font_family_inline_en_js(self):
        culpables = [
            f"{p.relative_to(ROOT)}:{i}"
            for p in JS
            for i, linea in enumerate(p.read_text(encoding="utf-8").splitlines(), 1)
            if "font-family:" in linea
        ]
        assert not culpables, "font-family inline; usar clases CSS:\n" + "\n".join(culpables)

    def test_familias_declaradas_en_un_solo_sitio_del_js(self):
        """Chart.js no lee variables CSS: el único JS que nombra familias es FONT
        (frontend/js/utils.js). Cualquier otro literal es una desincronización."""
        culpables = [
            str(p.relative_to(ROOT)) for p in JS
            if re.search(r'"(IBM Plex Mono|DM Sans|Sora)"', p.read_text(encoding="utf-8"))
            and p.name != "utils.js"
        ]
        assert not culpables, "usar FONT de utils.js en vez del nombre literal: " + ", ".join(culpables)

    def test_texto_descriptivo_de_kpi_no_es_mono(self):
        """.kpi-sub es 'productos bajo mínimo', no un dato tabular."""
        for regla in (".kpi-sub", ".kpi-trend"):
            bloque = CSS[CSS.index(regla):CSS.index(regla) + 240]
            assert "var(--font-body)" in bloque, regla
