"""
scripts/seed_demo.py
Trunca tablas de negocio y carga datos demo para 4 meses:
  - Abril 2026 (completo)
  - Mayo  2026 (completo)
  - Junio 2026 (completo)
  - Julio 2026 (1-30)

Preserva: tenants, users, api_keys, auth_logs, chat_logs

Tablas cubiertas (26):
  sedes, categorias, tipos_documentos, productos, proveedores, proveedores_productos,
  clientes, stock, entradas, lotes, salidas, transferencias,
  ordenes_compra, orden_compra_items, pedidos_venta, facturas, factura_items, pagos,
  audit_log, subscription_plans (*global), tenant_subscriptions, addon_subscriptions,
  ai_consumption_daily, chat_quotas, reportes_programados, dashboard_tokens

Uso:
    python scripts/seed_demo.py
    python scripts/seed_demo.py --tenant demo_cliente   # solo un tenant
"""
import sys
import os
import secrets
import argparse
import calendar
from decimal import Decimal
from datetime import datetime

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv
load_dotenv()

from sqlalchemy import text
from backend.database.connection import get_db
import backend.features.sunat.models  # noqa: F401
import backend.features.credito.models  # noqa: F401
from backend.database.models import (
    Tenant, User, Sede, Producto, Proveedor, Cliente, Stock,
    Entrada, Salida, Transferencia, Lote, OrdenCompra, PedidoVenta,
    Factura, Pago, AuditLog, FacturaItem, OrdenCompraItem, Categoria, TipoDocumento,
    ProveedorProducto, SubscriptionPlan, TenantSubscription, AddonSubscription,
    AIConsumptionDaily, ChatQuota, ReporteProgramado, DashboardToken,
)

# Meses a generar: (year, month, ultimo_dia)
MESES = [
    (2026, 4, 30),   # Abril completo
    (2026, 5, 31),   # Mayo completo
    (2026, 6, 30),   # Junio completo
    (2026, 7, 30),   # Julio parcial (hasta hoy)
]


def dec(v) -> Decimal:
    return Decimal(str(v))


# ─── CATÁLOGOS ────────────────────────────────────────────────────────────────

PRODUCTOS_DEF = [
    # (codigo, nombre, categoria, unidad, precio_compra, precio_venta, stock_min)
    ("PRD001", "Inka Kola 1L x6",              "Bebidas",   "CAJA",    24.00,  32.00,  10),
    ("PRD002", "Coca Cola 1L x6",              "Bebidas",   "CAJA",    22.00,  30.00,  10),
    ("PRD003", "Agua San Luis 625ml x12",      "Bebidas",   "PAQUETE", 12.00,  18.00,  15),
    ("PRD004", "Pilsen 310ml x24",             "Cervezas",  "CAJA",    48.00,  62.00,   8),
    ("PRD005", "Arroz Costeno 5kg",            "Abarrotes", "SACO",    22.50,  28.00,  20),
    ("PRD006", "Azucar Nortena 1kg x10",       "Abarrotes", "PAQUETE", 35.00,  45.00,  15),
    ("PRD007", "Aceite Primor 1L x12",         "Abarrotes", "CAJA",    65.00,  85.00,  10),
    ("PRD008", "Fideos Don Vittorio 500g x20", "Abarrotes", "CAJA",    52.00,  68.00,  12),
    ("PRD009", "Detergente Ariel 1kg x10",     "Limpieza",  "CAJA",    78.00,  98.00,   8),
    ("PRD010", "Lejia Clorox 900ml x12",       "Limpieza",  "CAJA",    42.00,  56.00,  10),
    ("PRD011", "Jabon Marsella 230g x72",      "Limpieza",  "CAJA",    56.00,  72.00,   6),
    ("PRD012", "Papas Lays 40g x40",           "Snacks",    "CAJA",    48.00,  64.00,  10),
    ("PRD013", "Galletas Oreo 174g x24",       "Snacks",    "CAJA",    62.00,  80.00,   8),
    ("PRD014", "Shampoo H&S 400ml x12",        "Higiene",   "CAJA",    95.00, 125.00,   5),
    ("PRD015", "Papel Elite x4 x12",           "Higiene",   "PAQUETE", 38.00,  52.00,  12),
]

PROVEEDORES_DEF = [
    ("Arca Continental Lindley", "20100115694", "Carlos Perez",   "01-3456789", "ventas@arcacontl.pe",  2, "4.50"),
    ("Alicorp S.A.A.",           "20100055237", "Maria Torres",   "01-2345678", "pedidos@alicorp.pe",   3, "4.20"),
    ("P&G Peru S.R.L.",          "20100264573", "Juan Rodriguez", "01-4567890", "pedidos@pg.pe",        4, "3.90"),
    ("Backus y Johnston",        "20100053455", "Ana Garcia",     "01-5678901", "clientes@backus.pe",   2, "4.70"),
]

PROV_PROD_MAP = {
    "Arca Continental Lindley": ["PRD001", "PRD002", "PRD003"],
    "Alicorp S.A.A.":           ["PRD005", "PRD006", "PRD007", "PRD008", "PRD012", "PRD013"],
    "P&G Peru S.R.L.":          ["PRD009", "PRD010", "PRD011", "PRD014", "PRD015"],
    "Backus y Johnston":        ["PRD004"],
}

CLIENTES_DEF = [
    ("Bodega El Tigre",        "10456789012", "987654321", "bodega.tigre@gmail.com",    "Jr. Lima 234, Brena"),
    ("Minimarket Los Pinos",   "20234567891", "976543210", "minipinos@outlook.com",     "Av. Universitaria 1500, Los Olivos"),
    ("Rest. El Buen Sabor",    "20345678901", "965432109", "buensabor@restaurante.pe",  "Jr. Tacna 456, Lima Centro"),
    ("Distribuidora Sur Lima", "20456789012", "954321098", "surlima@distribuidora.com", "Av. Pachacutec 789, Villa El Salvador"),
    ("Supermercado Familiar",  "20567890123", "943210987", "familiar@supermercado.pe",  "Av. Proceres 1200, SJL"),
    ("Tienda La Esperanza",    "10678901234", "932109876", "laesperanza@tienda.com",    "Calle Esperanza 78, Miraflores"),
]

METODOS_PAGO = ["efectivo", "transferencia", "yape", "tarjeta", "plin"]

SUBSCRIPTION_PLANS = [
    ("starter",      "Starter",       149.00,  3,    1,    1,    100,  False, False, False, 1),
    ("comercial",    "Comercial",     349.00,  10,   2,    3,    500,  False, False, False, 2),
    ("professional", "Professional",  699.00,  25,   5,    5,   2000,  True,  False, True,  3),
    ("empresarial",  "Empresarial",  1299.00, None, None, None, None,  True,  True,  True,  4),
]

TENANT_PLAN_MAP = {
    "demo_cliente":  ("comercial",    "activo"),
    "cliente_1":     ("starter",      "activo"),
    "cliente_jhony": ("professional", "activo"),
}

PLAN_PRECIO = {
    "starter": "149.00", "comercial": "349.00",
    "professional": "699.00", "empresarial": "1299.00",
}

AGENTES_AI = [
    ("orchestrator", 20, 8,  18000, 5000),
    ("commercial",   10, 5,   9000, 3000),
    ("logistics",    12, 6,  10500, 3200),
    ("analytics",     6, 3,   7000, 2500),
    ("financial",     4, 2,   5500, 1800),
]


# ─── TRUNCAR ──────────────────────────────────────────────────────────────────

TABLES_TO_TRUNCATE = [
    "dashboard_tokens", "reportes_programados",
    "chat_quotas", "ai_consumption_daily",
    "addon_subscriptions", "tenant_subscriptions",
    "audit_log",
    "pagos", "factura_items", "facturas",
    "pedidos_venta",
    "orden_compra_items", "ordenes_compra",
    "lotes", "salidas", "entradas", "transferencias",
    "stock",
    "proveedores_productos",
    "clientes", "proveedores", "productos", "categorias",
    "sesiones_caja",   # unica FK viva hacia sedes fuera de esta lista
]


def truncate_tables(db):
    print("Truncando tablas de negocio...")
    tables = ", ".join(TABLES_TO_TRUNCATE)
    db.execute(text(f"TRUNCATE TABLE {tables} RESTART IDENTITY CASCADE"))
    # ponytail: sedes va por DELETE, no TRUNCATE CASCADE: users.sede_id y api_keys.sede_id
    # la referencian y el CASCADE borraba los usuarios que este script dice preservar.
    db.execute(text("UPDATE users SET sede_id = NULL WHERE sede_id IS NOT NULL"))
    db.execute(text("UPDATE api_keys SET sede_id = NULL WHERE sede_id IS NOT NULL"))
    db.execute(text("DELETE FROM sedes"))
    db.execute(text("ALTER SEQUENCE sedes_id_seq RESTART WITH 1"))
    db.commit()
    print(f"  OK {len(TABLES_TO_TRUNCATE)} tablas truncadas + sedes\n")


# ─── PLANES DE SUSCRIPCION ────────────────────────────────────────────────────

def seed_subscription_plans(db):
    print("Sembrando planes de suscripcion...")
    count = 0
    for pid, nombre, precio, max_usr, max_sed, max_agt, max_ia, sunat, api, sheets, orden in SUBSCRIPTION_PLANS:
        existing = db.query(SubscriptionPlan).filter(SubscriptionPlan.id == pid).first()
        if not existing:
            db.add(SubscriptionPlan(
                id=pid, nombre=nombre, precio_mes=dec(precio),
                max_usuarios=max_usr, max_sedes=max_sed, max_agentes=max_agt,
                max_consultas_ia=max_ia, incluye_sunat=sunat,
                incluye_api=api, incluye_sheets=sheets, activo=True, orden=orden,
            ))
            count += 1
    db.flush()
    db.commit()
    print(f"  OK {count} planes insertados ({len(SUBSCRIPTION_PLANS) - count} ya existian)\n")


# ─── GENERADOR DE TRANSACCIONES POR MES ───────────────────────────────────────

def seed_month(db, tenant_id, year, month, max_day, pm, provs, clientes, sp, sn,
               admin_id, vendedor_id, stk, corr_f, corr_oc, total_pedidos_mes):
    """Genera un mes de transacciones. Modifica stk in-place. Retorna (entradas_n, salidas_n, pedidos_n, facturas_n, pagos_n)."""

    p_arca, p_alic, p_pg, p_back = provs
    cl_bode, cl_mini, cl_rest, cl_dist, cl_supe, cl_tien = clientes
    mon_abbr = f"{month:02d}{str(year)[-2:]}"

    def d(day, hour=8, minute=0):
        return datetime(year, month, min(day, max_day), hour, minute, 0)

    def cap(day):
        return min(day, max_day)

    def add_stk(pid, sid, q): stk[(pid, sid)] = stk.get((pid, sid), 0) + q
    def sub_stk(pid, sid, q): stk[(pid, sid)] = max(0, stk.get((pid, sid), 0) - q)

    # ── ORDENES DE COMPRA ──────────────────────────────────────────────────────
    oc_count = 0

    def make_oc(prov, items_def, dia, estado="recibida"):
        nonlocal oc_count
        oc_count += 1
        if dia > max_day:
            return None
        oc = OrdenCompra(
            tenant_id=tenant_id, proveedor_id=prov.id,
            total=dec(0), estado=estado,
            fecha_creacion=d(dia),
            fecha_entrega=d(cap(dia + 2)) if estado in ("recibida", "aprobada") else d(cap(dia + 5)),
        )
        db.add(oc)
        db.flush()
        total = dec(0)
        for pobj, qty, pu in items_def:
            sub = dec(qty) * dec(pu)
            total += sub
            db.add(OrdenCompraItem(
                tenant_id=tenant_id, orden_compra_id=oc.id,
                producto_id=pobj.id, nombre=pobj.nombre,
                cantidad=qty, precio_unit=pu, subtotal=float(sub),
            ))
        oc.total = total
        return oc

    make_oc(p_arca, [(pm["PRD001"], 80, 24), (pm["PRD002"], 70, 22), (pm["PRD003"], 100, 12)], 1)
    make_oc(p_alic, [(pm["PRD005"], 50, 22.5), (pm["PRD006"], 40, 35), (pm["PRD008"], 45, 52)], 1)
    make_oc(p_back, [(pm["PRD004"], 60, 48)], 2)
    make_oc(p_pg,   [(pm["PRD009"], 25, 78), (pm["PRD010"], 40, 42),
                     (pm["PRD011"], 30, 56), (pm["PRD014"], 20, 95), (pm["PRD015"], 40, 38)], 2)
    make_oc(p_alic, [(pm["PRD007"], 30, 65), (pm["PRD012"], 50, 48), (pm["PRD013"], 35, 62)], 5)
    make_oc(p_arca, [(pm["PRD001"], 40, 24), (pm["PRD002"], 35, 22), (pm["PRD003"], 50, 12)], 8)
    make_oc(p_pg,   [(pm["PRD009"], 20, 78), (pm["PRD010"], 30, 42)], 12, estado="aprobada")
    make_oc(p_alic, [(pm["PRD005"], 30, 22.5), (pm["PRD006"], 25, 35)], 15)
    make_oc(p_back, [(pm["PRD004"], 40, 48)], 16)
    make_oc(p_arca, [(pm["PRD001"], 30, 24), (pm["PRD003"], 40, 12)], 19,
            estado="pendiente" if max_day <= 20 else "recibida")
    if max_day >= 22:
        make_oc(p_alic, [(pm["PRD005"], 40, 22.5), (pm["PRD007"], 25, 65)], 22)
    if max_day >= 25:
        make_oc(p_pg,   [(pm["PRD009"], 15, 78), (pm["PRD011"], 20, 56)], 25)
    if max_day >= 28:
        make_oc(p_arca, [(pm["PRD001"], 50, 24), (pm["PRD002"], 40, 22)], 28)
    db.flush()

    # ── ENTRADAS ───────────────────────────────────────────────────────────────
    entradas_n = 0

    def make_entrada(pobj, sid, qty, pu, prov, dia, hora=9, ref=""):
        nonlocal entradas_n
        if dia > max_day:
            return
        entradas_n += 1
        e = Entrada(
            tenant_id=tenant_id, sede_id=sid, producto_id=pobj.id,
            cantidad=qty, proveedor_id=prov.id,
            precio_unit=pu, fecha=d(dia, hora),
            observacion=f"Recepcion de {prov.nombre}",
            referencia=ref or f"OC-{dia:02d}{mon_abbr}",
        )
        db.add(e)
        db.flush()
        add_stk(pobj.id, sid, qty)
        db.add(Lote(tenant_id=tenant_id, sede_id=sid, producto_id=pobj.id,
                    entrada_id=e.id, lote_codigo=f"L{dia:02d}{mon_abbr}-{pobj.codigo}",
                    cantidad=qty, activo=True))

    # Semana 1
    make_entrada(pm["PRD001"], sp, 80, 24,    p_arca, 1,  9,  f"OC-01{mon_abbr}-ARCA")
    make_entrada(pm["PRD002"], sp, 70, 22,    p_arca, 1,  9,  f"OC-01{mon_abbr}-ARCA")
    make_entrada(pm["PRD003"], sp, 100, 12,   p_arca, 1,  10, f"OC-01{mon_abbr}-ARCA")
    make_entrada(pm["PRD005"], sp, 50, 22.5,  p_alic, 2,  9,  f"OC-01{mon_abbr}-ALIC")
    make_entrada(pm["PRD006"], sp, 40, 35,    p_alic, 2,  9,  f"OC-01{mon_abbr}-ALIC")
    make_entrada(pm["PRD008"], sp, 45, 52,    p_alic, 2,  10, f"OC-01{mon_abbr}-ALIC")
    make_entrada(pm["PRD004"], sp, 60, 48,    p_back, 2,  11, f"OC-02{mon_abbr}-BACK")
    make_entrada(pm["PRD009"], sp, 25, 78,    p_pg,   2,  11, f"OC-02{mon_abbr}-PG")
    make_entrada(pm["PRD010"], sp, 40, 42,    p_pg,   2,  12, f"OC-02{mon_abbr}-PG")
    make_entrada(pm["PRD011"], sp, 30, 56,    p_pg,   2,  12, f"OC-02{mon_abbr}-PG")
    make_entrada(pm["PRD014"], sp, 20, 95,    p_pg,   2,  13, f"OC-02{mon_abbr}-PG")
    make_entrada(pm["PRD015"], sp, 40, 38,    p_pg,   2,  13, f"OC-02{mon_abbr}-PG")
    make_entrada(pm["PRD007"], sp, 30, 65,    p_alic, 5,  9,  f"OC-05{mon_abbr}-ALIC")
    make_entrada(pm["PRD012"], sp, 50, 48,    p_alic, 5,  9,  f"OC-05{mon_abbr}-ALIC")
    make_entrada(pm["PRD013"], sp, 35, 62,    p_alic, 5,  10, f"OC-05{mon_abbr}-ALIC")
    # Semana 2
    make_entrada(pm["PRD001"], sp, 40, 24,    p_arca, 8,  9,  f"OC-08{mon_abbr}-ARCA")
    make_entrada(pm["PRD002"], sp, 35, 22,    p_arca, 8,  9,  f"OC-08{mon_abbr}-ARCA")
    make_entrada(pm["PRD003"], sp, 50, 12,    p_arca, 8,  10, f"OC-08{mon_abbr}-ARCA")
    make_entrada(pm["PRD001"], sn, 30, 24,    p_arca, 9,  9,  f"OC-08{mon_abbr}-ARCA-N")
    make_entrada(pm["PRD002"], sn, 25, 22,    p_arca, 9,  9,  f"OC-08{mon_abbr}-ARCA-N")
    make_entrada(pm["PRD003"], sn, 40, 12,    p_arca, 9,  10, f"OC-08{mon_abbr}-ARCA-N")
    make_entrada(pm["PRD009"], sn, 15, 78,    p_pg,   11, 10, f"OC-12{mon_abbr}-PG-N")
    make_entrada(pm["PRD010"], sn, 18, 42,    p_pg,   11, 10, f"OC-12{mon_abbr}-PG-N")
    # Semana 3
    make_entrada(pm["PRD005"], sp, 40, 22.5,  p_alic, 14, 9,  f"OC-15{mon_abbr}-ALIC")
    make_entrada(pm["PRD006"], sp, 30, 35,    p_alic, 14, 9,  f"OC-15{mon_abbr}-ALIC")
    make_entrada(pm["PRD007"], sp, 20, 65,    p_alic, 14, 10, f"OC-15{mon_abbr}-ALIC")
    make_entrada(pm["PRD004"], sp, 50, 48,    p_back, 15, 9,  f"OC-16{mon_abbr}-BACK")
    # Semana 4 (solo si el mes tiene esos días)
    make_entrada(pm["PRD001"], sp, 45, 24,    p_arca, 22, 9,  f"OC-22{mon_abbr}-ARCA")
    make_entrada(pm["PRD002"], sp, 35, 22,    p_arca, 22, 9,  f"OC-22{mon_abbr}-ARCA")
    make_entrada(pm["PRD005"], sp, 40, 22.5,  p_alic, 22, 10, f"OC-22{mon_abbr}-ALIC")
    make_entrada(pm["PRD007"], sp, 25, 65,    p_alic, 22, 10, f"OC-22{mon_abbr}-ALIC")
    make_entrada(pm["PRD009"], sp, 15, 78,    p_pg,   25, 9,  f"OC-25{mon_abbr}-PG")
    make_entrada(pm["PRD011"], sp, 20, 56,    p_pg,   25, 9,  f"OC-25{mon_abbr}-PG")
    make_entrada(pm["PRD001"], sp, 50, 24,    p_arca, 28, 9,  f"OC-28{mon_abbr}-ARCA")
    make_entrada(pm["PRD002"], sp, 40, 22,    p_arca, 28, 9,  f"OC-28{mon_abbr}-ARCA")
    make_entrada(pm["PRD004"], sp, 35, 48,    p_back, 28, 10, f"OC-28{mon_abbr}-BACK")
    db.flush()

    # ── TRANSFERENCIAS ─────────────────────────────────────────────────────────
    transf_n = 0

    def make_transf(pobj, orig, dest, qty, dia, hora=14, obs=""):
        nonlocal transf_n
        if dia > max_day:
            return
        transf_n += 1
        t = Transferencia(
            tenant_id=tenant_id, sede_origen_id=orig, sede_destino_id=dest,
            producto_id=pobj.id, cantidad=qty, fecha=d(dia, hora),
            estado="completada", observacion=obs or f"Reabastecimiento {pobj.nombre}",
        )
        db.add(t)
        sub_stk(pobj.id, orig, qty)
        add_stk(pobj.id, dest, qty)

    make_transf(pm["PRD001"], sp, sn, 12, 5,  14, "Reabastecimiento Norte - Inka Kola")
    make_transf(pm["PRD005"], sp, sn,  8, 7,  14, "Reabastecimiento Norte - Arroz")
    make_transf(pm["PRD008"], sp, sn,  6, 9,  15, "Reabastecimiento Norte - Fideos")
    make_transf(pm["PRD004"], sp, sn, 10, 12, 14, "Reabastecimiento Norte - Pilsen")
    make_transf(pm["PRD012"], sp, sn,  8, 15, 14, "Reabastecimiento Norte - Lays")
    make_transf(pm["PRD001"], sp, sn,  8, 18, 14, "Reabastecimiento Norte - Inka Kola")
    make_transf(pm["PRD003"], sp, sn, 10, 23, 14, "Reabastecimiento Norte - Agua")
    make_transf(pm["PRD006"], sp, sn,  6, 26, 14, "Reabastecimiento Norte - Azucar")
    db.flush()

    # ── SALIDAS ────────────────────────────────────────────────────────────────
    salidas_n = 0

    def make_salida(pobj, sid, qty, pu, cobj, dia, hora=10):
        nonlocal salidas_n
        if dia > max_day:
            return None
        salidas_n += 1
        s = Salida(
            tenant_id=tenant_id, sede_id=sid, producto_id=pobj.id,
            cantidad=qty, cliente_id=cobj.id,
            precio_unit=pu, fecha=d(dia, hora),
            observacion=f"Venta a {cobj.nombre}",
        )
        db.add(s)
        sub_stk(pobj.id, sid, qty)
        return s

    # Semana 1 (1-7)
    make_salida(pm["PRD001"], sp,  8, 32,  cl_bode, 1,  10)
    make_salida(pm["PRD003"], sp, 12, 18,  cl_bode, 1,  10)
    make_salida(pm["PRD001"], sp, 10, 32,  cl_mini, 2,   9)
    make_salida(pm["PRD002"], sp,  8, 30,  cl_mini, 2,   9)
    make_salida(pm["PRD005"], sp,  5, 28,  cl_rest, 2,  11)
    make_salida(pm["PRD006"], sp,  4, 45,  cl_rest, 2,  11)
    make_salida(pm["PRD008"], sp,  6, 68,  cl_dist, 3,  10)
    make_salida(pm["PRD001"], sp, 12, 32,  cl_dist, 3,  10)
    make_salida(pm["PRD003"], sp, 15, 18,  cl_supe, 3,  14)
    make_salida(pm["PRD004"], sp,  8, 62,  cl_supe, 4,   9)
    make_salida(pm["PRD009"], sp,  4, 98,  cl_supe, 4,   9)
    make_salida(pm["PRD010"], sp,  5, 56,  cl_tien, 4,  11)
    make_salida(pm["PRD011"], sp,  4, 72,  cl_tien, 4,  11)
    make_salida(pm["PRD012"], sp,  6, 64,  cl_bode, 5,  10)
    make_salida(pm["PRD013"], sp,  4, 80,  cl_mini, 5,  10)
    # Semana 2 (8-14)
    make_salida(pm["PRD002"], sp, 10, 30,  cl_dist, 6,   9)
    make_salida(pm["PRD007"], sp,  5, 85,  cl_dist, 6,   9)
    make_salida(pm["PRD005"], sp,  8, 28,  cl_supe, 6,  10)
    make_salida(pm["PRD014"], sp,  3, 125, cl_supe, 7,   9)
    make_salida(pm["PRD015"], sp,  5, 52,  cl_supe, 7,   9)
    make_salida(pm["PRD001"], sp, 10, 32,  cl_bode, 7,  11)
    make_salida(pm["PRD004"], sp, 10, 62,  cl_rest, 8,  10)
    make_salida(pm["PRD006"], sp,  6, 45,  cl_rest, 8,  10)
    make_salida(pm["PRD009"], sp,  5, 98,  cl_tien, 9,   9)
    make_salida(pm["PRD010"], sp,  8, 56,  cl_bode, 9,  10)
    make_salida(pm["PRD012"], sp,  8, 64,  cl_mini, 11,  9)
    make_salida(pm["PRD013"], sp,  6, 80,  cl_dist, 11, 10)
    make_salida(pm["PRD003"], sp, 10, 18,  cl_supe, 11, 11)
    make_salida(pm["PRD007"], sp,  4, 85,  cl_tien, 12,  9)
    make_salida(pm["PRD008"], sp,  8, 68,  cl_rest, 12, 10)
    # Semana 3 (15-21)
    make_salida(pm["PRD001"], sp, 10, 32,  cl_bode, 13,  9)
    make_salida(pm["PRD002"], sp,  8, 30,  cl_mini, 13,  9)
    make_salida(pm["PRD005"], sp,  6, 28,  cl_rest, 13, 11)
    make_salida(pm["PRD001"], sp,  8, 32,  cl_dist, 14,  9)
    make_salida(pm["PRD002"], sp,  6, 30,  cl_supe, 14, 10)
    make_salida(pm["PRD005"], sp,  5, 28,  cl_bode, 14, 11)
    make_salida(pm["PRD004"], sp,  8, 62,  cl_mini, 15,  9)
    make_salida(pm["PRD011"], sp,  5, 72,  cl_tien, 15, 10)
    make_salida(pm["PRD014"], sp,  4, 125, cl_supe, 16,  9)
    make_salida(pm["PRD015"], sp,  6, 52,  cl_dist, 16,  9)
    make_salida(pm["PRD001"], sp, 12, 32,  cl_rest, 18, 10)
    make_salida(pm["PRD003"], sp, 15, 18,  cl_bode, 18, 10)
    make_salida(pm["PRD007"], sp,  5, 85,  cl_mini, 19,  9)
    make_salida(pm["PRD008"], sp,  6, 68,  cl_dist, 19,  9)
    make_salida(pm["PRD001"], sp,  8, 32,  cl_supe, 20,  9)
    make_salida(pm["PRD006"], sp,  4, 45,  cl_tien, 20,  9)
    # Semana 4 (22-31, solo si el mes lo permite)
    make_salida(pm["PRD001"], sp, 10, 32,  cl_bode, 21, 10)
    make_salida(pm["PRD003"], sp, 12, 18,  cl_mini, 21, 10)
    make_salida(pm["PRD002"], sp,  8, 30,  cl_rest, 22,  9)
    make_salida(pm["PRD005"], sp,  6, 28,  cl_dist, 22,  9)
    make_salida(pm["PRD004"], sp,  9, 62,  cl_supe, 22, 10)
    make_salida(pm["PRD007"], sp,  5, 85,  cl_tien, 23,  9)
    make_salida(pm["PRD008"], sp,  7, 68,  cl_bode, 23, 10)
    make_salida(pm["PRD009"], sp,  4, 98,  cl_mini, 24,  9)
    make_salida(pm["PRD010"], sp,  6, 56,  cl_rest, 24,  9)
    make_salida(pm["PRD001"], sp, 12, 32,  cl_dist, 25, 10)
    make_salida(pm["PRD006"], sp,  5, 45,  cl_supe, 25, 10)
    make_salida(pm["PRD012"], sp,  8, 64,  cl_tien, 26,  9)
    make_salida(pm["PRD013"], sp,  6, 80,  cl_bode, 26, 10)
    make_salida(pm["PRD003"], sp, 15, 18,  cl_mini, 27, 10)
    make_salida(pm["PRD014"], sp,  4, 125, cl_rest, 27,  9)
    make_salida(pm["PRD001"], sp, 10, 32,  cl_dist, 28, 10)
    make_salida(pm["PRD002"], sp,  8, 30,  cl_supe, 28,  9)
    make_salida(pm["PRD004"], sp,  8, 62,  cl_tien, 29, 10)
    make_salida(pm["PRD005"], sp,  7, 28,  cl_bode, 29,  9)
    make_salida(pm["PRD001"], sp, 10, 32,  cl_mini, 30, 10)
    make_salida(pm["PRD007"], sp,  5, 85,  cl_rest, 30, 10)
    make_salida(pm["PRD003"], sp, 12, 18,  cl_dist, 31, 10)
    make_salida(pm["PRD006"], sp,  5, 45,  cl_supe, 31,  9)
    # Almacen Norte (dias 10-20)
    make_salida(pm["PRD001"], sn,  5, 32,  cl_bode, 10, 10)
    make_salida(pm["PRD003"], sn,  8, 18,  cl_mini, 10, 11)
    make_salida(pm["PRD002"], sn,  6, 30,  cl_tien, 11, 10)
    make_salida(pm["PRD001"], sn,  6, 32,  cl_supe, 13,  9)
    make_salida(pm["PRD003"], sn,  7, 18,  cl_dist, 13, 10)
    make_salida(pm["PRD004"], sn,  5, 62,  cl_rest, 14, 10)
    make_salida(pm["PRD009"], sn,  4, 98,  cl_bode, 15,  9)
    make_salida(pm["PRD001"], sn,  5, 32,  cl_mini, 18,  9)
    make_salida(pm["PRD002"], sn,  4, 30,  cl_supe, 20,  9)
    make_salida(pm["PRD005"], sn,  4, 28,  cl_tien, 23,  9)
    make_salida(pm["PRD012"], sn,  5, 64,  cl_bode, 25, 10)
    make_salida(pm["PRD001"], sn,  6, 32,  cl_rest, 27,  9)
    make_salida(pm["PRD003"], sn,  8, 18,  cl_dist, 29, 10)
    db.flush()

    # ── PEDIDOS DE VENTA ───────────────────────────────────────────────────────
    pedidos = []

    def make_pedido(cobj, items_def, dia, hora=10, estado="entregado"):
        if dia > max_day:
            return None
        items, total = [], dec(0)
        for pobj, qty, pu in items_def:
            sub = dec(qty) * dec(pu)
            items.append({"producto_id": pobj.id, "nombre": pobj.nombre,
                          "cantidad": qty, "precio_unit": float(pu), "subtotal": float(sub)})
            total += sub
        pv = PedidoVenta(
            tenant_id=tenant_id, cliente_id=cobj.id, items=items,
            total=total, estado=estado, fecha=d(dia, hora),
            vendedor_id=vendedor_id,
        )
        db.add(pv)
        pedidos.append((pv, total, cobj, dia))
        return pv

    # Semana 1
    make_pedido(cl_bode, [(pm["PRD001"], 8, 32), (pm["PRD003"], 12, 18)],                         1,  9)
    make_pedido(cl_mini, [(pm["PRD001"], 10, 32), (pm["PRD002"], 8, 30)],                          2,  9)
    make_pedido(cl_rest, [(pm["PRD005"], 5, 28), (pm["PRD006"], 4, 45)],                           2, 10)
    make_pedido(cl_dist, [(pm["PRD008"], 6, 68), (pm["PRD001"], 12, 32)],                          3,  9)
    make_pedido(cl_supe, [(pm["PRD003"], 15, 18), (pm["PRD004"], 8, 62), (pm["PRD009"], 4, 98)],   3, 14)
    make_pedido(cl_tien, [(pm["PRD010"], 5, 56), (pm["PRD011"], 4, 72)],                           4, 11)
    make_pedido(cl_bode, [(pm["PRD012"], 6, 64)],                                                  5, 10)
    make_pedido(cl_mini, [(pm["PRD013"], 4, 80)],                                                  5, 11)
    # Semana 2
    make_pedido(cl_dist, [(pm["PRD002"], 10, 30), (pm["PRD007"], 5, 85)],                          6,  9)
    make_pedido(cl_supe, [(pm["PRD005"], 8, 28), (pm["PRD014"], 3, 125), (pm["PRD015"], 5, 52)],   6, 10)
    make_pedido(cl_bode, [(pm["PRD001"], 10, 32)],                                                 7, 11)
    make_pedido(cl_rest, [(pm["PRD004"], 10, 62), (pm["PRD006"], 6, 45)],                          8, 10)
    make_pedido(cl_tien, [(pm["PRD009"], 5, 98), (pm["PRD010"], 8, 56)],                           9,  9)
    make_pedido(cl_mini, [(pm["PRD012"], 8, 64), (pm["PRD013"], 6, 80)],                          11,  9)
    make_pedido(cl_supe, [(pm["PRD003"], 10, 18)],                                                11, 11)
    make_pedido(cl_tien, [(pm["PRD007"], 4, 85), (pm["PRD008"], 8, 68)],                          12,  9)
    # Semana 3
    make_pedido(cl_dist, [(pm["PRD001"], 8, 32), (pm["PRD002"], 6, 30)],                          13,  9)
    make_pedido(cl_bode, [(pm["PRD005"], 5, 28), (pm["PRD006"], 4, 45)],                          14, 10)
    make_pedido(cl_mini, [(pm["PRD004"], 8, 62)],                                                 15,  9)
    make_pedido(cl_rest, [(pm["PRD001"], 12, 32), (pm["PRD003"], 15, 18)],                        18, 10)
    make_pedido(cl_dist, [(pm["PRD007"], 5, 85), (pm["PRD008"], 6, 68)],                          19,  9)
    make_pedido(cl_supe, [(pm["PRD001"], 8, 32), (pm["PRD014"], 4, 125)],                         20,  9,
               estado="confirmado" if max_day <= 20 else "entregado")
    make_pedido(cl_tien, [(pm["PRD011"], 5, 72)],                                                 20, 10,
               estado="pendiente" if max_day <= 20 else "entregado")
    # Semana 4
    make_pedido(cl_bode, [(pm["PRD001"], 10, 32), (pm["PRD003"], 12, 18)],                        22, 10)
    make_pedido(cl_mini, [(pm["PRD002"], 8, 30), (pm["PRD005"], 6, 28)],                          22,  9)
    make_pedido(cl_rest, [(pm["PRD004"], 9, 62), (pm["PRD006"], 5, 45)],                          23, 10)
    make_pedido(cl_dist, [(pm["PRD007"], 5, 85), (pm["PRD008"], 7, 68)],                          24,  9)
    make_pedido(cl_supe, [(pm["PRD009"], 4, 98), (pm["PRD010"], 6, 56)],                          24, 10)
    make_pedido(cl_tien, [(pm["PRD012"], 8, 64), (pm["PRD013"], 6, 80)],                          25,  9)
    make_pedido(cl_bode, [(pm["PRD001"], 12, 32), (pm["PRD006"], 5, 45)],                         26, 10)
    make_pedido(cl_mini, [(pm["PRD003"], 15, 18), (pm["PRD014"], 4, 125)],                        27,  9)
    make_pedido(cl_rest, [(pm["PRD001"], 10, 32), (pm["PRD002"], 8, 30)],                         28, 10)
    make_pedido(cl_dist, [(pm["PRD004"], 8, 62), (pm["PRD005"], 7, 28)],                          29,  9)
    make_pedido(cl_supe, [(pm["PRD001"], 10, 32), (pm["PRD007"], 5, 85)],                         30, 10)
    make_pedido(cl_tien, [(pm["PRD003"], 12, 18), (pm["PRD006"], 5, 45)],                         31, 10)
    db.flush()

    # ── FACTURAS ───────────────────────────────────────────────────────────────
    facturas = []

    def make_factura(cobj, pv_obj, total_venta, dia_f, estado="pagada"):
        corr_f[0] += 1
        sub  = (total_venta / dec("1.18")).quantize(dec("0.01"))
        igv_ = (total_venta - sub).quantize(dec("0.01"))
        f = Factura(
            tenant_id=tenant_id, cliente_id=cobj.id,
            numero=f"F001-{corr_f[0]:04d}",
            subtotal=sub, igv=igv_, total=total_venta,
            estado=estado, fecha=d(dia_f, 12),
        )
        db.add(f)
        db.flush()
        for item in (pv_obj.items or []):
            db.add(FacturaItem(
                tenant_id=tenant_id, factura_id=f.id,
                producto=item.get("nombre", ""),
                cantidad=item.get("cantidad"),
                precio_unit=item.get("precio_unit"),
                subtotal=item.get("subtotal"),
            ))
        facturas.append((f, estado, total_venta, dia_f))
        return f

    n_pedidos = len(pedidos)
    for i, (pv_obj, total_pv, cobj_p, dia_p) in enumerate(pedidos):
        dia_f = cap(dia_p + 1)
        # Últimos 3 pedidos del mes quedan pendientes
        estado_f = "pendiente" if i >= n_pedidos - 3 else "pagada"
        make_factura(cobj_p, pv_obj, total_pv, dia_f, estado=estado_f)
    db.flush()

    # ── PAGOS ──────────────────────────────────────────────────────────────────
    pagos_count = 0
    for idx, (f_obj, estado_f, total_f, dia_f) in enumerate(facturas):
        if estado_f == "pagada":
            metodo = METODOS_PAGO[idx % len(METODOS_PAGO)]
            ref    = f"TRF-{f_obj.numero}" if metodo == "transferencia" else ""
            db.add(Pago(
                tenant_id=tenant_id, factura_id=f_obj.id,
                monto=total_f, metodo=metodo,
                fecha=d(cap(dia_f + 1), 10),
                referencia=ref,
            ))
            pagos_count += 1
    db.flush()

    total_ventas = sum(t for _, t, _, _ in pedidos)
    return entradas_n, salidas_n, len(pedidos), len(facturas), pagos_count, total_ventas


# ─── SEED POR TENANT ──────────────────────────────────────────────────────────

def seed_tenant(db, tenant_id: str, tenant_nombre: str):
    print(f"{'='*60}")
    print(f"Tenant: {tenant_id}  -  {tenant_nombre}")
    print(f"{'='*60}")

    admin    = db.query(User).filter(User.tenant_id == tenant_id, User.rol == "admin").first()
    vendedor = db.query(User).filter(User.tenant_id == tenant_id, User.rol == "ventas").first() or admin
    admin_id    = admin.id    if admin    else None
    vendedor_id = vendedor.id if vendedor else None

    # ── SEDES ──────────────────────────────────────────────────────────────────
    sede_p = Sede(tenant_id=tenant_id, nombre="Principal",
                  direccion="Av. Argentina 1200, Brena, Lima", activo=True)
    sede_n = Sede(tenant_id=tenant_id, nombre="Almacen Norte",
                  direccion="Av. Universitaria 2800, Los Olivos, Lima", activo=True)
    db.add_all([sede_p, sede_n])
    db.flush()
    sp, sn = sede_p.id, sede_n.id
    print(f"  OK Sedes: Principal (id={sp}), Almacen Norte (id={sn})")

    # ── CATEGORIAS ─────────────────────────────────────────────────────────────
    categorias = {}
    for cat_nom in ("Bebidas", "Cervezas", "Abarrotes", "Limpieza", "Snacks", "Higiene"):
        cat = Categoria(tenant_id=tenant_id, nombre=cat_nom, activo=True)
        db.add(cat)
        categorias[cat_nom] = cat
    db.flush()

    # ── PRODUCTOS ──────────────────────────────────────────────────────────────
    productos = []
    for cod, nom, cat, und, pc, pv_, sm in PRODUCTOS_DEF:
        cat_id = categorias[cat].id if cat in categorias else None
        p = Producto(tenant_id=tenant_id, codigo=cod, nombre=nom, categoria_id=cat_id,
                     unidad=und, precio_compra=pc, precio_venta=pv_, stock_min=sm)
        db.add(p)
        productos.append(p)
    db.flush()
    pm = {p.codigo: p for p in productos}
    print(f"  OK {len(productos)} productos")

    # ── TIPOS DE DOCUMENTO ─────────────────────────────────────────────────────
    for _nombre in ("RUC", "DNI", "CE", "PASAPORTE"):
        if not db.query(TipoDocumento).filter(TipoDocumento.nombre == _nombre).first():
            db.add(TipoDocumento(nombre=_nombre, activo=True))
    db.flush()
    tipo_ruc = db.query(TipoDocumento).filter(TipoDocumento.nombre == "RUC").first()

    # ── PROVEEDORES ────────────────────────────────────────────────────────────
    provs = []
    for nom, ruc, cont, tel, email, te, rat in PROVEEDORES_DEF:
        pr = Proveedor(tenant_id=tenant_id, nombre=nom, numero_documento=ruc,
                       tipo_documento_id=tipo_ruc.id, contacto=cont,
                       telefono=tel, email=email, tiempo_entrega_dias=te,
                       rating=dec(rat), activo=True)
        db.add(pr)
        provs.append(pr)
    db.flush()
    prov_map = {p.nombre: p for p in provs}
    print(f"  OK {len(provs)} proveedores")

    # ── PROVEEDOR <-> PRODUCTO ─────────────────────────────────────────────────
    pp_count = 0
    for prov_nombre, codigos in PROV_PROD_MAP.items():
        prov_obj = prov_map.get(prov_nombre)
        if not prov_obj:
            continue
        for cod in codigos:
            prod_obj = pm.get(cod)
            if prod_obj:
                db.add(ProveedorProducto(tenant_id=tenant_id, proveedor_id=prov_obj.id,
                                         producto_id=prod_obj.id))
                pp_count += 1
    db.flush()
    print(f"  OK {pp_count} vinculos proveedor-producto")

    # ── CLIENTES ───────────────────────────────────────────────────────────────
    clientes = []
    for nom, ruc, tel, email, dir_ in CLIENTES_DEF:
        c = Cliente(tenant_id=tenant_id, nombre=nom, numero_documento=ruc,
                    tipo_documento_id=tipo_ruc.id, telefono=tel,
                    email=email, direccion=dir_, activo=True)
        db.add(c)
        clientes.append(c)
    db.flush()
    print(f"  OK {len(clientes)} clientes")

    # ── TRANSACCIONES POR MES ──────────────────────────────────────────────────
    stk = {}
    corr_f = [0]
    totales = {"entradas": 0, "salidas": 0, "pedidos": 0, "facturas": 0, "pagos": 0, "ventas": dec(0)}

    for year, month, max_day in MESES:
        e_n, s_n, p_n, f_n, pg_n, ventas = seed_month(
            db, tenant_id, year, month, max_day,
            pm, provs, clientes, sp, sn,
            admin_id, vendedor_id, stk, corr_f, [0], []
        )
        totales["entradas"] += e_n
        totales["salidas"]  += s_n
        totales["pedidos"]  += p_n
        totales["facturas"] += f_n
        totales["pagos"]    += pg_n
        totales["ventas"]   += ventas
        print(f"  OK {year}/{month:02d}: {e_n} entradas, {s_n} salidas, {p_n} pedidos, "
              f"{pg_n}/{f_n} facturas pagadas  |  S/. {ventas:,.2f}")

    # ── STOCK FINAL ────────────────────────────────────────────────────────────
    last_year, last_month, last_day = MESES[-1]
    fecha_stock = datetime(last_year, last_month, last_day, 23, 59, 0)
    for (pid, sid), qty in stk.items():
        db.add(Stock(tenant_id=tenant_id, producto_id=pid, sede_id=sid,
                     cantidad=max(0, qty), fecha_actualizacion=fecha_stock))
    db.flush()
    print(f"  OK Stock calculado: {len(stk)} filas  |  {sum(max(0,v) for v in stk.values())} unidades totales")

    # ── AUDIT LOG ──────────────────────────────────────────────────────────────
    audit_entries = [
        ("crear",      "clientes",    clientes[0].id, datetime(2026, 4, 1,  8, 0)),
        ("crear",      "clientes",    clientes[1].id, datetime(2026, 4, 1,  8, 0)),
        ("crear",      "clientes",    clientes[2].id, datetime(2026, 4, 1,  8, 0)),
        ("crear",      "clientes",    clientes[3].id, datetime(2026, 4, 1,  8, 0)),
        ("crear",      "clientes",    clientes[4].id, datetime(2026, 4, 1,  8, 0)),
        ("crear",      "clientes",    clientes[5].id, datetime(2026, 4, 1,  8, 0)),
        ("actualizar", "clientes",    clientes[0].id, datetime(2026, 4, 5, 11, 0)),
        ("crear",      "proveedores", provs[0].id,    datetime(2026, 4, 1,  8, 0)),
        ("crear",      "proveedores", provs[1].id,    datetime(2026, 4, 1,  8, 0)),
        ("anular",     "facturas",    None,            datetime(2026, 4, 8, 14, 0)),
        ("actualizar", "clientes",    clientes[4].id, datetime(2026, 5, 10, 9, 0)),
        ("actualizar", "productos",   pm["PRD001"].id, datetime(2026, 5, 12, 10, 0)),
        ("actualizar", "productos",   pm["PRD004"].id, datetime(2026, 6, 3,  9, 0)),
        ("crear",      "clientes",    clientes[0].id, datetime(2026, 6, 5,  8, 0)),
        ("actualizar", "productos",   pm["PRD007"].id, datetime(2026, 7, 8, 10, 0)),
        ("actualizar", "clientes",    clientes[2].id, datetime(2026, 7, 21, 16, 0)),
    ]
    for accion, tabla, reg_id, ts in audit_entries:
        db.add(AuditLog(tenant_id=tenant_id, usuario_id=admin_id,
                        accion=accion, tabla=tabla, registro_id=reg_id,
                        fuente="crud", created_at=ts))
    db.flush()
    print(f"  OK {len(audit_entries)} registros audit_log")

    # ── SUSCRIPCION ────────────────────────────────────────────────────────────
    plan_id, estado_sub = TENANT_PLAN_MAP.get(tenant_id, ("starter", "activo"))
    db.add(TenantSubscription(
        tenant_id=tenant_id, plan_id=plan_id, estado=estado_sub,
        fecha_inicio=datetime(2026, 1, 1, 0, 0, 0),
        fecha_renovacion=datetime(2026, 8, 1, 0, 0, 0),
        ciclo="mensual",
        precio_pactado=dec(PLAN_PRECIO[plan_id]),
    ))
    db.flush()
    print(f"  OK Suscripcion: plan={plan_id}, estado={estado_sub}")

    # ── ADD-ONS ────────────────────────────────────────────────────────────────
    addons = []
    if plan_id in ("professional", "empresarial"):
        addons.append(AddonSubscription(tenant_id=tenant_id, addon_code="sunat",
            activo=True, precio_mes=dec("0.00"), limite_mes=100, notas="Incluido en el plan"))
        addons.append(AddonSubscription(tenant_id=tenant_id, addon_code="google_sheets",
            activo=True, precio_mes=dec("0.00"), limite_mes=None, notas="Incluido en el plan"))
    if plan_id in ("comercial", "professional", "empresarial"):
        addons.append(AddonSubscription(tenant_id=tenant_id, addon_code="sync_exe",
            activo=True, precio_mes=dec("49.00"), limite_mes=None, notas="Agente sincronizacion Windows"))
    if addons:
        db.add_all(addons)
        db.flush()
    print(f"  OK {len(addons)} add-ons")

    # ── AI CONSUMPTION DAILY (Abril + Mayo + Junio 1-20) ──────────────────────
    ai_rows = 0
    chat_quotas = {}
    for year, month, max_day in MESES:
        mes_key = year * 100 + month
        chat_quotas[mes_key] = 0
        for day in range(1, max_day + 1):
            is_weekend = datetime(year, month, day).weekday() >= 5
            factor = 0.35 if is_weekend else 1.0
            for agente, base, var, tin_base, tout_base in AGENTES_AI:
                consultas  = max(1, int((base + (day % var) - (var // 2)) * factor))
                tokens_in  = max(100, int(tin_base  * factor * consultas // base))
                tokens_out = max(50,  int(tout_base * factor * consultas // base))
                costo      = dec(str(round(tokens_in * 0.00000025 + tokens_out * 0.00000125, 6)))
                db.add(AIConsumptionDaily(
                    tenant_id=tenant_id,
                    fecha=datetime(year, month, day, 0, 0, 0),
                    agente=agente,
                    consultas=consultas,
                    tokens_in=tokens_in,
                    tokens_out=tokens_out,
                    costo_usd=costo,
                ))
                ai_rows += 1
                chat_quotas[mes_key] += consultas
    db.flush()

    for mes_key, count in chat_quotas.items():
        db.add(ChatQuota(tenant_id=tenant_id, mes=mes_key, count=count))
    db.flush()
    print(f"  OK {ai_rows} filas ai_consumption_daily (abr+may+jun)")
    print(f"  OK {len(chat_quotas)} chat_quotas: {chat_quotas}")

    # ── REPORTES PROGRAMADOS ──────────────────────────────────────────────────
    db.add(ReporteProgramado(
        tenant_id=tenant_id, nombre="Reporte Semanal de Ventas",
        tipo="ventas", formato="excel", cron_expr="0 8 * * 1",
        emails=["admin@distribuidora.pe"], filtros={"periodo": "semana"}, activo=True,
    ))
    db.add(ReporteProgramado(
        tenant_id=tenant_id, nombre="KPIs Mensuales",
        tipo="kpis", formato="pdf", cron_expr="0 9 1 * *",
        emails=["gerencia@distribuidora.pe", "admin@distribuidora.pe"],
        filtros={"periodo": "mes"}, activo=True,
        ultimo_envio=datetime(2026, 7, 1, 9, 0, 0),
    ))
    db.flush()
    print(f"  OK 2 reportes programados")

    # ── DASHBOARD TOKENS ──────────────────────────────────────────────────────
    db.add(DashboardToken(
        tenant_id=tenant_id, token=secrets.token_urlsafe(32),
        nombre="Dashboard Gerencia (publico)",
        modules=["kpis", "ventas", "inventario"],
        expires_at=datetime(2026, 12, 31, 0, 0, 0), activo=True, created_by=admin_id,
    ))
    db.flush()
    print(f"  OK 1 dashboard token")

    db.commit()

    print(f"\n  === RESUMEN {tenant_id} ===")
    print(f"  Periodo: Abr-May-Jun-Jul 2026")
    print(f"  Entradas: {totales['entradas']}  Salidas: {totales['salidas']}")
    print(f"  Pedidos: {totales['pedidos']}  Facturas: {totales['facturas']}  Pagos: {totales['pagos']}")
    print(f"  Ventas totales: S/. {totales['ventas']:,.2f}")
    print(f"  Stock final: {sum(max(0,v) for v in stk.values())} unidades")
    print(f"  OK Commit\n")


# ─── MAIN ─────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="DistriBot -- Reset + Seed Demo")
    parser.add_argument("--tenant", help="Seed solo este tenant (omitir = todos)")
    args = parser.parse_args()

    periodo = (f"{MESES[0][0]}-{MESES[0][1]:02d}-01 -> "
               f"{MESES[-1][0]}-{MESES[-1][1]:02d}-{MESES[-1][2]:02d}")
    print(f"DistriBot -- Reset + Seed Demo  ({periodo})")
    print("Preserva: tenants, users, api_keys, auth_logs, chat_logs")
    print()

    db = get_db()
    try:
        truncate_tables(db)
        seed_subscription_plans(db)

        if args.tenant:
            tenant = db.query(Tenant).filter(Tenant.id == args.tenant).first()
            if not tenant:
                print(f"X Tenant '{args.tenant}' no existe.")
                return
            tenants = [tenant]
        else:
            tenants = db.query(Tenant).filter(Tenant.activo == True).all()
            if not tenants:
                print("X No hay tenants activos. Ejecuta seed_data.py primero.")
                return

        for t in tenants:
            seed_tenant(db, t.id, t.nombre)

        print("=" * 60)
        print(f"OK Seed completado para {len(tenants)} tenant(s).")
        print(f"   Periodo: {periodo}")
        print(f"   Tablas cubiertas: 26")

    except Exception as e:
        db.rollback()
        import traceback
        print(f"\nX Error: {e}")
        traceback.print_exc()
    finally:
        try:
            db.close()
        except Exception:
            pass


if __name__ == "__main__":
    main()
