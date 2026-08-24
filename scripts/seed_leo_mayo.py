"""
scripts/seed_leo_mayo.py
Siembra datos para distribuidora_leo del 01/05/2026 al 31/05/2026.
NO trunca otras tablas. Solo limpia y re-inserta datos del tenant indicado.

Uso:
    python scripts/seed_leo_mayo.py
"""
import sys
import os
import secrets
from decimal import Decimal
from datetime import datetime

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv
load_dotenv()

from sqlalchemy import text
from backend.database.connection import get_db
from backend.database.models import (
    Tenant, User, Sede, Producto, Proveedor, Cliente, Stock,
    Entrada, Salida, Transferencia, Lote, OrdenCompra, PedidoVenta,
    Factura, Pago, AuditLog, FacturaItem, OrdenCompraItem, Categoria, TipoDocumento,
    ProveedorProducto, SubscriptionPlan, TenantSubscription, AddonSubscription,
    AIConsumptionDaily, ChatQuota, ReporteProgramado, DashboardToken,
)

TENANT_ID = "distribuidora_leo"

# ─── HELPERS ──────────────────────────────────────────────────────────────────

def dt(day: int, hour: int = 8, minute: int = 0) -> datetime:
    return datetime(2026, 5, min(day, 31), hour, minute, 0)

def dec(v) -> Decimal:
    return Decimal(str(v))

# ─── CATÁLOGOS ────────────────────────────────────────────────────────────────

PRODUCTOS_DEF = [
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

AGENTES_AI = [
    ("orchestrator", 20, 8,  18000, 5000),
    ("commercial",   10, 5,   9000, 3000),
    ("logistics",    12, 6,  10500, 3200),
    ("analytics",     6, 3,   7000, 2500),
    ("financial",     4, 2,   5500, 1800),
]


# ─── CATÁLOGO GLOBAL: PLANES DE SUSCRIPCIÓN ───────────────────────────────────

PLANES_DEF = [
    # (id,             nombre,           precio,   usuarios, sedes, agentes, consultas, sunat,  api,    sheets, orden)
    ("starter",      "Starter",          149.00,   2,        1,     1,       200,       False,  False,  False,  1),
    ("comercial",    "Comercial",        369.00,   5,        2,     2,       600,       False,  False,  False,  2),
    ("professional", "Professional",     699.00,   12,       5,     4,       2000,      True,   False,  True,   3),
    ("empresarial",  "Empresarial",      1299.00,  None,     None,  5,       None,      True,   True,   True,   4),
]

def seed_subscription_plans(db):
    """Inserta planes globales solo si no existen (tabla sin tenant_id)."""
    insertados = 0
    for pid, nombre, precio, usuarios, sedes, agentes, consultas, sunat, api, sheets, orden in PLANES_DEF:
        existe = db.query(SubscriptionPlan).filter(SubscriptionPlan.id == pid).first()
        if not existe:
            db.add(SubscriptionPlan(
                id=pid, nombre=nombre, precio_mes=dec(precio),
                max_usuarios=usuarios, max_sedes=sedes, max_agentes=agentes,
                max_consultas_ia=consultas,
                incluye_sunat=sunat, incluye_api=api, incluye_sheets=sheets,
                activo=True, orden=orden,
            ))
            insertados += 1
    db.flush()
    if insertados:
        print(f"  OK {insertados} planes de suscripcion insertados (globales)")
    else:
        print(f"  -- Planes de suscripcion ya existian (sin cambios)")


# ─── LIMPIAR DATOS PREVIOS DEL TENANT ─────────────────────────────────────────

TABLAS_TENANT = [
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
    "clientes", "proveedores", "sedes", "productos", "categorias",
]

def limpiar_tenant(db):
    print(f"Limpiando datos de '{TENANT_ID}'...")
    for tabla in TABLAS_TENANT:
        try:
            db.execute(text(f"DELETE FROM {tabla} WHERE tenant_id = :tid"), {"tid": TENANT_ID})
        except Exception:
            db.rollback()
    db.commit()
    print("  OK datos limpios\n")


# ─── SEED ─────────────────────────────────────────────────────────────────────

def seed():
    db = get_db()
    try:
        seed_subscription_plans(db)
        limpiar_tenant(db)

        tenant = db.query(Tenant).filter(Tenant.id == TENANT_ID).first()
        if not tenant:
            print(f"X Tenant '{TENANT_ID}' no existe. Ejecuta seed_data.py primero.")
            return

        admin    = db.query(User).filter(User.tenant_id == TENANT_ID, User.rol == "admin").first()
        vendedor = db.query(User).filter(User.tenant_id == TENANT_ID, User.rol == "ventas").first() or admin
        admin_id    = admin.id    if admin    else None
        vendedor_id = vendedor.id if vendedor else None

        print(f"Tenant: {TENANT_ID}  -  {tenant.nombre}")
        print("=" * 60)

        # ── SEDES ──────────────────────────────────────────────────
        sede_p = Sede(tenant_id=TENANT_ID, nombre="Principal",
                      direccion="Av. Argentina 1200, Brena, Lima", activo=True)
        sede_n = Sede(tenant_id=TENANT_ID, nombre="Almacen Norte",
                      direccion="Av. Universitaria 2800, Los Olivos, Lima", activo=True)
        db.add_all([sede_p, sede_n])
        db.flush()
        sp, sn = sede_p.id, sede_n.id
        print(f"  OK Sedes: Principal (id={sp}), Almacen Norte (id={sn})")

        # ── CATEGORIAS ─────────────────────────────────────────────
        categorias = {}
        for cat_nom in ("Bebidas", "Cervezas", "Abarrotes", "Limpieza", "Snacks", "Higiene"):
            cat = Categoria(tenant_id=TENANT_ID, nombre=cat_nom, activo=True)
            db.add(cat)
            categorias[cat_nom] = cat
        db.flush()

        # ── PRODUCTOS ──────────────────────────────────────────────
        productos = []
        for cod, nom, cat, und, pc, pv, sm in PRODUCTOS_DEF:
            p = Producto(tenant_id=TENANT_ID, codigo=cod, nombre=nom,
                         categoria_id=categorias[cat].id,
                         unidad=und, precio_compra=pc, precio_venta=pv, stock_min=sm)
            db.add(p)
            productos.append(p)
        db.flush()
        pm = {p.codigo: p for p in productos}
        print(f"  OK {len(productos)} productos")

        # ── TIPO DOCUMENTO ─────────────────────────────────────────
        tipo_ruc = db.query(TipoDocumento).filter(TipoDocumento.nombre == "RUC").first()
        if not tipo_ruc:
            tipo_ruc = TipoDocumento(nombre="RUC", activo=True)
            db.add(tipo_ruc)
            db.flush()

        # ── PROVEEDORES ────────────────────────────────────────────
        provs = []
        for nom, ruc, cont, tel, email, te, rat in PROVEEDORES_DEF:
            pr = Proveedor(tenant_id=TENANT_ID, nombre=nom, numero_documento=ruc,
                           tipo_documento_id=tipo_ruc.id, contacto=cont,
                           telefono=tel, email=email, tiempo_entrega_dias=te,
                           rating=dec(rat), activo=True)
            db.add(pr)
            provs.append(pr)
        db.flush()
        prov_map = {p.nombre: p for p in provs}
        p_arca, p_alic, p_pg, p_back = provs
        print(f"  OK {len(provs)} proveedores")

        # ── PROVEEDOR <-> PRODUCTO ──────────────────────────────────
        pp_count = 0
        for prov_nombre, codigos in PROV_PROD_MAP.items():
            pobj = prov_map.get(prov_nombre)
            if not pobj:
                continue
            for cod in codigos:
                prod_obj = pm.get(cod)
                if prod_obj:
                    db.add(ProveedorProducto(tenant_id=TENANT_ID,
                                             proveedor_id=pobj.id, producto_id=prod_obj.id))
                    pp_count += 1
        db.flush()
        print(f"  OK {pp_count} vinculos proveedor-producto")

        # ── CLIENTES ───────────────────────────────────────────────
        clientes = []
        for nom, ruc, tel, email, dir_ in CLIENTES_DEF:
            c = Cliente(tenant_id=TENANT_ID, nombre=nom, numero_documento=ruc,
                        tipo_documento_id=tipo_ruc.id, telefono=tel,
                        email=email, direccion=dir_, activo=True)
            db.add(c)
            clientes.append(c)
        db.flush()
        cl_bode, cl_mini, cl_rest, cl_dist, cl_supe, cl_tien = clientes
        print(f"  OK {len(clientes)} clientes")

        # ── STOCK TRACKER ──────────────────────────────────────────
        stk = {}
        def add_stk(pid, sid, q): stk[(pid, sid)] = stk.get((pid, sid), 0) + q
        def sub_stk(pid, sid, q): stk[(pid, sid)] = max(0, stk.get((pid, sid), 0) - q)

        # ── ORDENES DE COMPRA ──────────────────────────────────────
        def make_oc(prov, items_def, dia, estado="recibida"):
            oc = OrdenCompra(
                tenant_id=TENANT_ID, proveedor_id=prov.id,
                total=dec(0), estado=estado,
                fecha_creacion=dt(dia),
                fecha_entrega=dt(min(dia + 2, 31)) if estado in ("recibida", "aprobada") else dt(min(dia + 5, 31)),
            )
            db.add(oc)
            db.flush()
            total = dec(0)
            for pobj, qty, pu in items_def:
                sub = dec(qty) * dec(pu)
                total += sub
                db.add(OrdenCompraItem(tenant_id=TENANT_ID, orden_compra_id=oc.id,
                                       producto_id=pobj.id, nombre=pobj.nombre,
                                       cantidad=qty, precio_unit=pu, subtotal=float(sub)))
            oc.total = total
            return oc

        # Semana 1
        make_oc(p_arca, [(pm["PRD001"], 80, 24), (pm["PRD002"], 70, 22), (pm["PRD003"], 100, 12)], 1)
        make_oc(p_alic, [(pm["PRD005"], 50, 22.5), (pm["PRD006"], 40, 35), (pm["PRD008"], 45, 52)], 1)
        make_oc(p_back, [(pm["PRD004"], 60, 48)], 2)
        make_oc(p_pg,   [(pm["PRD009"], 25, 78), (pm["PRD010"], 40, 42),
                         (pm["PRD011"], 30, 56), (pm["PRD014"], 20, 95), (pm["PRD015"], 40, 38)], 2)
        # Semana 2
        make_oc(p_alic, [(pm["PRD007"], 30, 65), (pm["PRD012"], 50, 48), (pm["PRD013"], 35, 62)], 5)
        make_oc(p_arca, [(pm["PRD001"], 40, 24), (pm["PRD002"], 35, 22), (pm["PRD003"], 50, 12)], 8)
        # Semana 3
        make_oc(p_pg,   [(pm["PRD009"], 20, 78), (pm["PRD010"], 30, 42)], 12, estado="aprobada")
        make_oc(p_alic, [(pm["PRD005"], 30, 22.5), (pm["PRD006"], 25, 35)], 15)
        make_oc(p_back, [(pm["PRD004"], 40, 48)], 16)
        # Semana 4
        make_oc(p_arca, [(pm["PRD001"], 50, 24), (pm["PRD002"], 40, 22), (pm["PRD003"], 60, 12)], 21)
        make_oc(p_alic, [(pm["PRD005"], 40, 22.5), (pm["PRD007"], 25, 65), (pm["PRD008"], 35, 52)], 21)
        make_oc(p_pg,   [(pm["PRD009"], 20, 78), (pm["PRD011"], 25, 56), (pm["PRD015"], 30, 38)], 22)
        make_oc(p_back, [(pm["PRD004"], 50, 48)], 26)
        make_oc(p_alic, [(pm["PRD006"], 30, 35), (pm["PRD012"], 40, 48), (pm["PRD013"], 30, 62)], 28)
        make_oc(p_arca, [(pm["PRD001"], 30, 24), (pm["PRD003"], 40, 12)], 30, estado="pendiente")
        db.flush()
        print(f"  OK 15 ordenes de compra + items")

        # ── ENTRADAS ───────────────────────────────────────────────
        def make_entrada(pobj, sid, qty, pu, prov, dia, hora=9, ref=""):
            e = Entrada(
                tenant_id=TENANT_ID, sede_id=sid, producto_id=pobj.id,
                cantidad=qty, proveedor_id=prov.id,
                precio_unit=pu, fecha=dt(dia, hora),
                observacion=f"Recepcion de {prov.nombre}",
                referencia=ref or f"OC-{dia:02d}05",
            )
            db.add(e)
            db.flush()
            add_stk(pobj.id, sid, qty)
            db.add(Lote(tenant_id=TENANT_ID, sede_id=sid, producto_id=pobj.id,
                        entrada_id=e.id, lote_codigo=f"L{dia:02d}05-{pobj.codigo}",
                        cantidad=qty, activo=True))
            return e

        # --- Semanas 1-3 (igual que seed_demo) ---
        make_entrada(pm["PRD001"], sp, 80, 24,    p_arca, 1,  9,  "OC-0105-ARCA")
        make_entrada(pm["PRD002"], sp, 70, 22,    p_arca, 1,  9,  "OC-0105-ARCA")
        make_entrada(pm["PRD003"], sp, 100, 12,   p_arca, 1,  10, "OC-0105-ARCA")
        make_entrada(pm["PRD005"], sp, 50, 22.5,  p_alic, 2,  9,  "OC-0105-ALIC")
        make_entrada(pm["PRD006"], sp, 40, 35,    p_alic, 2,  9,  "OC-0105-ALIC")
        make_entrada(pm["PRD008"], sp, 45, 52,    p_alic, 2,  10, "OC-0105-ALIC")
        make_entrada(pm["PRD004"], sp, 60, 48,    p_back, 2,  11, "OC-0205-BACK")
        make_entrada(pm["PRD009"], sp, 25, 78,    p_pg,   2,  11, "OC-0205-PG")
        make_entrada(pm["PRD010"], sp, 40, 42,    p_pg,   2,  12, "OC-0205-PG")
        make_entrada(pm["PRD011"], sp, 30, 56,    p_pg,   2,  12, "OC-0205-PG")
        make_entrada(pm["PRD014"], sp, 20, 95,    p_pg,   2,  13, "OC-0205-PG")
        make_entrada(pm["PRD015"], sp, 40, 38,    p_pg,   2,  13, "OC-0205-PG")
        make_entrada(pm["PRD007"], sp, 30, 65,    p_alic, 5,  9,  "OC-0505-ALIC")
        make_entrada(pm["PRD012"], sp, 50, 48,    p_alic, 5,  9,  "OC-0505-ALIC")
        make_entrada(pm["PRD013"], sp, 35, 62,    p_alic, 5,  10, "OC-0505-ALIC")
        make_entrada(pm["PRD001"], sp, 40, 24,    p_arca, 8,  9,  "OC-0805-ARCA")
        make_entrada(pm["PRD002"], sp, 35, 22,    p_arca, 8,  9,  "OC-0805-ARCA")
        make_entrada(pm["PRD003"], sp, 50, 12,    p_arca, 8,  10, "OC-0805-ARCA")
        make_entrada(pm["PRD001"], sn, 30, 24,    p_arca, 9,  9,  "OC-0805-ARCA-N")
        make_entrada(pm["PRD002"], sn, 25, 22,    p_arca, 9,  9,  "OC-0805-ARCA-N")
        make_entrada(pm["PRD003"], sn, 40, 12,    p_arca, 9,  10, "OC-0805-ARCA-N")
        make_entrada(pm["PRD009"], sn, 15, 78,    p_pg,   11, 10, "OC-1205-PG-N")
        make_entrada(pm["PRD010"], sn, 18, 42,    p_pg,   11, 10, "OC-1205-PG-N")
        make_entrada(pm["PRD005"], sp, 40, 22.5,  p_alic, 14, 9,  "OC-1505-ALIC")
        make_entrada(pm["PRD006"], sp, 30, 35,    p_alic, 14, 9,  "OC-1505-ALIC")
        make_entrada(pm["PRD007"], sp, 20, 65,    p_alic, 14, 10, "OC-1505-ALIC")
        make_entrada(pm["PRD004"], sp, 50, 48,    p_back, 15, 9,  "OC-1605-BACK")
        # --- Semana 4 (21-31 mayo) ---
        make_entrada(pm["PRD001"], sp, 50, 24,    p_arca, 21, 9,  "OC-2105-ARCA")
        make_entrada(pm["PRD002"], sp, 40, 22,    p_arca, 21, 9,  "OC-2105-ARCA")
        make_entrada(pm["PRD003"], sp, 60, 12,    p_arca, 21, 10, "OC-2105-ARCA")
        make_entrada(pm["PRD005"], sp, 40, 22.5,  p_alic, 21, 11, "OC-2105-ALIC")
        make_entrada(pm["PRD007"], sp, 25, 65,    p_alic, 21, 11, "OC-2105-ALIC")
        make_entrada(pm["PRD008"], sp, 35, 52,    p_alic, 21, 12, "OC-2105-ALIC")
        make_entrada(pm["PRD009"], sp, 20, 78,    p_pg,   22, 10, "OC-2205-PG")
        make_entrada(pm["PRD011"], sp, 25, 56,    p_pg,   22, 10, "OC-2205-PG")
        make_entrada(pm["PRD015"], sp, 30, 38,    p_pg,   22, 11, "OC-2205-PG")
        make_entrada(pm["PRD004"], sp, 50, 48,    p_back, 26, 9,  "OC-2605-BACK")
        make_entrada(pm["PRD006"], sp, 30, 35,    p_alic, 28, 9,  "OC-2805-ALIC")
        make_entrada(pm["PRD012"], sp, 40, 48,    p_alic, 28, 9,  "OC-2805-ALIC")
        make_entrada(pm["PRD013"], sp, 30, 62,    p_alic, 28, 10, "OC-2805-ALIC")
        # Almacen Norte semana 4
        make_entrada(pm["PRD001"], sn, 20, 24,    p_arca, 23, 9,  "OC-2105-ARCA-N")
        make_entrada(pm["PRD004"], sn, 15, 48,    p_back, 26, 10, "OC-2605-BACK-N")
        db.flush()
        print(f"  OK 43 entradas + lotes (mayo 1-31)")

        # ── TRANSFERENCIAS ─────────────────────────────────────────
        def make_transf(pobj, orig, dest, qty, dia, hora=14, obs=""):
            t = Transferencia(
                tenant_id=TENANT_ID, sede_origen_id=orig, sede_destino_id=dest,
                producto_id=pobj.id, cantidad=qty, fecha=dt(dia, hora),
                estado="completada", observacion=obs or f"Reabastecimiento {pobj.nombre}",
            )
            db.add(t)
            sub_stk(pobj.id, orig, qty)
            add_stk(pobj.id, dest, qty)

        make_transf(pm["PRD001"], sp, sn, 12, 5,  14)
        make_transf(pm["PRD005"], sp, sn,  8, 7,  14)
        make_transf(pm["PRD008"], sp, sn,  6, 9,  15)
        make_transf(pm["PRD004"], sp, sn, 10, 12, 14)
        make_transf(pm["PRD012"], sp, sn,  8, 15, 14)
        make_transf(pm["PRD001"], sp, sn,  8, 18, 14)
        make_transf(pm["PRD002"], sp, sn,  6, 22, 14)
        make_transf(pm["PRD003"], sp, sn, 10, 25, 14)
        make_transf(pm["PRD004"], sp, sn,  8, 28, 14)
        db.flush()
        print(f"  OK 9 transferencias")

        # ── SALIDAS ────────────────────────────────────────────────
        def make_salida(pobj, sid, qty, pu, cobj, dia, hora=10):
            s = Salida(
                tenant_id=TENANT_ID, sede_id=sid, producto_id=pobj.id,
                cantidad=qty, cliente_id=cobj.id,
                precio_unit=pu, fecha=dt(dia, hora),
                observacion=f"Venta a {cobj.nombre}",
            )
            db.add(s)
            sub_stk(pobj.id, sid, qty)
            return s

        # --- Semanas 1-3 (01-20 mayo) ---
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
        # Almacen Norte sem 1-3
        make_salida(pm["PRD001"], sn,  5, 32,  cl_bode, 10, 10)
        make_salida(pm["PRD003"], sn,  8, 18,  cl_mini, 10, 11)
        make_salida(pm["PRD002"], sn,  6, 30,  cl_tien, 11, 10)
        make_salida(pm["PRD001"], sn,  6, 32,  cl_supe, 13,  9)
        make_salida(pm["PRD003"], sn,  7, 18,  cl_dist, 13, 10)
        make_salida(pm["PRD004"], sn,  5, 62,  cl_rest, 14, 10)
        make_salida(pm["PRD009"], sn,  4, 98,  cl_bode, 15,  9)
        make_salida(pm["PRD001"], sn,  5, 32,  cl_mini, 18,  9)
        make_salida(pm["PRD002"], sn,  4, 30,  cl_supe, 20,  9)
        # --- Semana 4 (21-31 mayo) ---
        make_salida(pm["PRD001"], sp, 10, 32,  cl_bode, 21,  9)
        make_salida(pm["PRD002"], sp,  8, 30,  cl_mini, 21,  9)
        make_salida(pm["PRD003"], sp, 12, 18,  cl_rest, 21, 10)
        make_salida(pm["PRD005"], sp,  6, 28,  cl_dist, 22,  9)
        make_salida(pm["PRD007"], sp,  4, 85,  cl_supe, 22,  9)
        make_salida(pm["PRD001"], sp,  8, 32,  cl_tien, 22, 10)
        make_salida(pm["PRD004"], sp, 10, 62,  cl_bode, 23,  9)
        make_salida(pm["PRD006"], sp,  5, 45,  cl_mini, 23,  9)
        make_salida(pm["PRD008"], sp,  6, 68,  cl_rest, 23, 10)
        make_salida(pm["PRD009"], sp,  4, 98,  cl_dist, 24,  9)
        make_salida(pm["PRD010"], sp,  6, 56,  cl_supe, 24,  9)
        make_salida(pm["PRD001"], sp, 12, 32,  cl_tien, 24, 11)
        make_salida(pm["PRD002"], sp,  8, 30,  cl_bode, 26,  9)
        make_salida(pm["PRD003"], sp, 10, 18,  cl_mini, 26, 10)
        make_salida(pm["PRD005"], sp,  5, 28,  cl_rest, 26, 11)
        make_salida(pm["PRD001"], sp, 10, 32,  cl_dist, 27,  9)
        make_salida(pm["PRD004"], sp,  8, 62,  cl_supe, 27,  9)
        make_salida(pm["PRD011"], sp,  4, 72,  cl_tien, 27, 10)
        make_salida(pm["PRD012"], sp,  8, 64,  cl_bode, 28,  9)
        make_salida(pm["PRD013"], sp,  6, 80,  cl_mini, 28, 10)
        make_salida(pm["PRD007"], sp,  5, 85,  cl_rest, 28, 11)
        make_salida(pm["PRD001"], sp,  8, 32,  cl_dist, 29,  9)
        make_salida(pm["PRD002"], sp,  6, 30,  cl_supe, 29,  9)
        make_salida(pm["PRD006"], sp,  4, 45,  cl_tien, 29, 10)
        make_salida(pm["PRD003"], sp, 12, 18,  cl_bode, 30,  9)
        make_salida(pm["PRD005"], sp,  6, 28,  cl_mini, 30,  9)
        make_salida(pm["PRD004"], sp, 10, 62,  cl_rest, 30, 10)
        make_salida(pm["PRD001"], sp, 10, 32,  cl_dist, 31,  9)
        make_salida(pm["PRD008"], sp,  6, 68,  cl_supe, 31,  9)
        make_salida(pm["PRD014"], sp,  3, 125, cl_tien, 31, 10)
        # Almacen Norte sem 4
        make_salida(pm["PRD001"], sn,  6, 32,  cl_bode, 22,  9)
        make_salida(pm["PRD004"], sn,  4, 62,  cl_mini, 25, 10)
        make_salida(pm["PRD001"], sn,  5, 32,  cl_rest, 27,  9)
        make_salida(pm["PRD003"], sn,  6, 18,  cl_dist, 29, 10)
        make_salida(pm["PRD002"], sn,  4, 30,  cl_supe, 31,  9)
        db.flush()
        print(f"  OK 90 salidas (mayo 1-31)")

        # ── STOCK FINAL ────────────────────────────────────────────
        for (pid, sid), qty in stk.items():
            db.add(Stock(tenant_id=TENANT_ID, producto_id=pid, sede_id=sid,
                         cantidad=max(0, qty), fecha_actualizacion=dt(31)))
        db.flush()
        print(f"  OK Stock calculado: {len(stk)} filas")

        # ── PEDIDOS DE VENTA ───────────────────────────────────────
        def make_pedido(cobj, items_def, dia, hora=10, estado="entregado"):
            items, total = [], dec(0)
            for pobj, qty, pu in items_def:
                sub = dec(qty) * dec(pu)
                items.append({"producto_id": pobj.id, "nombre": pobj.nombre,
                              "cantidad": qty, "precio_unit": float(pu), "subtotal": float(sub)})
                total += sub
            pv = PedidoVenta(tenant_id=TENANT_ID, cliente_id=cobj.id, items=items,
                             total=total, estado=estado, fecha=dt(dia, hora),
                             vendedor_id=vendedor_id)
            db.add(pv)
            return pv, total, cobj

        pedidos = [
            # Semana 1
            make_pedido(cl_bode, [(pm["PRD001"], 8, 32), (pm["PRD003"], 12, 18)],                       1,  9),
            make_pedido(cl_mini, [(pm["PRD001"], 10, 32), (pm["PRD002"], 8, 30)],                        2,  9),
            make_pedido(cl_rest, [(pm["PRD005"], 5, 28), (pm["PRD006"], 4, 45)],                         2, 10),
            make_pedido(cl_dist, [(pm["PRD008"], 6, 68), (pm["PRD001"], 12, 32)],                        3,  9),
            make_pedido(cl_supe, [(pm["PRD003"], 15, 18), (pm["PRD004"], 8, 62), (pm["PRD009"], 4, 98)], 3, 14),
            make_pedido(cl_tien, [(pm["PRD010"], 5, 56), (pm["PRD011"], 4, 72)],                         4, 11),
            make_pedido(cl_bode, [(pm["PRD012"], 6, 64)],                                                5, 10),
            make_pedido(cl_mini, [(pm["PRD013"], 4, 80)],                                                5, 11),
            # Semana 2
            make_pedido(cl_dist, [(pm["PRD002"], 10, 30), (pm["PRD007"], 5, 85)],                        6,  9),
            make_pedido(cl_supe, [(pm["PRD005"], 8, 28), (pm["PRD014"], 3, 125), (pm["PRD015"], 5, 52)], 6, 10),
            make_pedido(cl_bode, [(pm["PRD001"], 10, 32)],                                               7, 11),
            make_pedido(cl_rest, [(pm["PRD004"], 10, 62), (pm["PRD006"], 6, 45)],                        8, 10),
            make_pedido(cl_tien, [(pm["PRD009"], 5, 98), (pm["PRD010"], 8, 56)],                         9,  9),
            # Semana 3
            make_pedido(cl_mini, [(pm["PRD012"], 8, 64), (pm["PRD013"], 6, 80)],                        11,  9),
            make_pedido(cl_supe, [(pm["PRD003"], 10, 18)],                                              11, 11),
            make_pedido(cl_tien, [(pm["PRD007"], 4, 85), (pm["PRD008"], 8, 68)],                        12,  9),
            make_pedido(cl_dist, [(pm["PRD001"], 8, 32), (pm["PRD002"], 6, 30)],                        13,  9),
            make_pedido(cl_bode, [(pm["PRD005"], 5, 28), (pm["PRD006"], 4, 45)],                        14, 10),
            make_pedido(cl_mini, [(pm["PRD004"], 8, 62)],                                               15,  9),
            make_pedido(cl_rest, [(pm["PRD001"], 12, 32), (pm["PRD003"], 15, 18)],                      18, 10),
            make_pedido(cl_dist, [(pm["PRD007"], 5, 85), (pm["PRD008"], 6, 68)],                        19,  9),
            make_pedido(cl_supe, [(pm["PRD001"], 8, 32), (pm["PRD014"], 4, 125)],                       20,  9),
            # Semana 4 (21-31 mayo)
            make_pedido(cl_bode, [(pm["PRD001"], 10, 32), (pm["PRD002"], 8, 30)],                       21,  9),
            make_pedido(cl_mini, [(pm["PRD003"], 12, 18), (pm["PRD005"], 6, 28)],                       21, 10),
            make_pedido(cl_rest, [(pm["PRD004"], 10, 62), (pm["PRD007"], 4, 85)],                       22,  9),
            make_pedido(cl_dist, [(pm["PRD001"], 8, 32), (pm["PRD008"], 6, 68)],                        23,  9),
            make_pedido(cl_supe, [(pm["PRD009"], 5, 98), (pm["PRD010"], 6, 56)],                        24,  9),
            make_pedido(cl_tien, [(pm["PRD006"], 5, 45), (pm["PRD011"], 4, 72)],                        24, 10),
            make_pedido(cl_bode, [(pm["PRD012"], 8, 64), (pm["PRD013"], 6, 80)],                        26,  9),
            make_pedido(cl_mini, [(pm["PRD001"], 10, 32), (pm["PRD004"], 8, 62)],                       27,  9),
            make_pedido(cl_rest, [(pm["PRD005"], 6, 28), (pm["PRD006"], 5, 45)],                        28, 10),
            make_pedido(cl_dist, [(pm["PRD002"], 8, 30), (pm["PRD007"], 5, 85)],                        29,  9),
            make_pedido(cl_supe, [(pm["PRD001"], 12, 32), (pm["PRD003"], 15, 18)],                      30,  9),
            make_pedido(cl_tien, [(pm["PRD014"], 3, 125), (pm["PRD015"], 6, 52)],                       31, 10),
            make_pedido(cl_bode, [(pm["PRD004"], 8, 62), (pm["PRD008"], 6, 68)],                        31, 11, estado="confirmado"),
            make_pedido(cl_mini, [(pm["PRD001"], 6, 32)],                                               31, 14, estado="pendiente"),
        ]
        db.flush()
        print(f"  OK {len(pedidos)} pedidos de venta (mayo 1-31)")

        # ── FACTURAS ───────────────────────────────────────────────
        _corr_f = [0]
        facturas = []

        def make_factura(cobj, pv_obj, total_venta, dia_f, estado="pagada"):
            _corr_f[0] += 1
            sub  = (total_venta / dec("1.18")).quantize(dec("0.01"))
            igv_ = (total_venta - sub).quantize(dec("0.01"))
            f = Factura(
                tenant_id=TENANT_ID, cliente_id=cobj.id,
                numero=f"F001-{_corr_f[0]:04d}",
                subtotal=sub, igv=igv_, total=total_venta,
                estado=estado, fecha=dt(dia_f, 12),
            )
            db.add(f)
            db.flush()
            for item in (pv_obj.items or []):
                db.add(FacturaItem(
                    tenant_id=TENANT_ID, factura_id=f.id,
                    producto=item.get("nombre", ""),
                    cantidad=item.get("cantidad"),
                    precio_unit=item.get("precio_unit"),
                    subtotal=item.get("subtotal"),
                ))
            facturas.append((f, estado, total_venta, dia_f))
            return f

        for i, (pv_obj, total_pv, cobj_p) in enumerate(pedidos):
            dia_f    = min(pv_obj.fecha.day + 1, 31)
            estado_f = "pendiente" if i >= 34 else "pagada"
            make_factura(cobj_p, pv_obj, total_pv, dia_f, estado=estado_f)

        db.flush()
        print(f"  OK {len(facturas)} facturas + items")

        # ── PAGOS ──────────────────────────────────────────────────
        pagos_count = 0
        for idx, (f_obj, estado_f, total_f, dia_f) in enumerate(facturas):
            if estado_f == "pagada":
                metodo = METODOS_PAGO[idx % len(METODOS_PAGO)]
                ref    = f"TRF-{f_obj.numero}" if metodo == "transferencia" else ""
                db.add(Pago(
                    tenant_id=TENANT_ID, factura_id=f_obj.id,
                    monto=total_f, metodo=metodo,
                    fecha=dt(min(dia_f + 1, 31), 10),
                    referencia=ref,
                ))
                pagos_count += 1
        db.flush()
        print(f"  OK {pagos_count} pagos")

        # ── AUDIT LOG ──────────────────────────────────────────────
        audit_entries = [
            ("crear",      "clientes",    cl_bode.id,      dt(1,  8)),
            ("crear",      "clientes",    cl_mini.id,      dt(1,  8)),
            ("crear",      "proveedores", p_arca.id,       dt(1,  8)),
            ("actualizar", "clientes",    cl_bode.id,      dt(5,  11)),
            ("anular",     "facturas",    None,             dt(8,  14)),
            ("actualizar", "productos",   pm["PRD001"].id, dt(12, 10)),
            ("crear",      "clientes",    cl_dist.id,      dt(21, 9)),
            ("actualizar", "clientes",    cl_supe.id,      dt(25, 10)),
        ]
        for accion, tabla, reg_id, ts in audit_entries:
            db.add(AuditLog(tenant_id=TENANT_ID, usuario_id=admin_id,
                            accion=accion, tabla=tabla, registro_id=reg_id,
                            fuente="crud", created_at=ts))
        db.flush()
        print(f"  OK {len(audit_entries)} registros audit_log")

        # ── SUSCRIPCION ────────────────────────────────────────────
        db.add(TenantSubscription(
            tenant_id=TENANT_ID, plan_id="starter", estado="activo",
            fecha_inicio=datetime(2026, 1, 1),
            fecha_renovacion=datetime(2026, 6, 1),
            ciclo="mensual", precio_pactado=dec("149.00"),
        ))
        db.flush()
        print(f"  OK Suscripcion: starter, activo")

        # ── AI CONSUMPTION DAILY (mayo 1-31) ──────────────────────
        ai_rows = 0
        for day in range(1, 32):
            is_weekend = datetime(2026, 5, day).weekday() >= 5
            factor = 0.35 if is_weekend else 1.0
            for agente, base, var, tin_base, tout_base in AGENTES_AI:
                consultas  = max(1, int((base + (day % var) - (var // 2)) * factor))
                tokens_in  = max(100, int(tin_base  * factor * consultas // base))
                tokens_out = max(50,  int(tout_base * factor * consultas // base))
                costo      = dec(str(round(tokens_in * 0.00000025 + tokens_out * 0.00000125, 6)))
                db.add(AIConsumptionDaily(
                    tenant_id=TENANT_ID,
                    fecha=datetime(2026, 5, day, 0, 0, 0),
                    agente=agente,
                    consultas=consultas,
                    tokens_in=tokens_in,
                    tokens_out=tokens_out,
                    costo_usd=costo,
                ))
                ai_rows += 1
        db.flush()
        print(f"  OK {ai_rows} filas ai_consumption_daily (mayo 1-31)")

        # ── CHAT QUOTAS ────────────────────────────────────────────
        total_consultas = sum(
            max(1, int((base + (d % var) - (var // 2)) * (0.35 if datetime(2026, 5, d).weekday() >= 5 else 1.0)))
            for d in range(1, 32)
            for _, base, var, _, _ in AGENTES_AI
        )
        db.add(ChatQuota(tenant_id=TENANT_ID, mes=202605, count=total_consultas))
        db.flush()
        print(f"  OK ChatQuota mayo 2026: {total_consultas} consultas")

        # ── REPORTES PROGRAMADOS ───────────────────────────────────
        db.add(ReporteProgramado(tenant_id=TENANT_ID, nombre="Reporte Semanal de Ventas",
               tipo="ventas", formato="excel", cron_expr="0 8 * * 1",
               emails=["admin@distribuidora.pe"], filtros={"periodo": "semana"}, activo=True))
        db.add(ReporteProgramado(tenant_id=TENANT_ID, nombre="KPIs Mensuales",
               tipo="kpis", formato="pdf", cron_expr="0 9 1 * *",
               emails=["gerencia@distribuidora.pe"], filtros={"periodo": "mes"}, activo=True,
               ultimo_envio=datetime(2026, 5, 1, 9, 0, 0)))
        db.flush()
        print(f"  OK 2 reportes programados")

        # ── DASHBOARD TOKEN ────────────────────────────────────────
        db.add(DashboardToken(tenant_id=TENANT_ID, token=secrets.token_urlsafe(32),
               nombre="Dashboard Gerencia (publico)", modules=["kpis", "ventas", "inventario"],
               expires_at=datetime(2026, 8, 1), activo=True, created_by=admin_id))
        db.flush()
        print(f"  OK 1 dashboard token")

        db.commit()

        # ── RESUMEN ────────────────────────────────────────────────
        total_ventas = sum(t for _, t, _ in pedidos)
        print(f"\n  Ventas mayo 2026 (1-31): S/. {total_ventas:,.2f}")
        print(f"  Facturas pagadas: {pagos_count} / {len(facturas)}")
        print(f"  Unidades en stock: {sum(stk.values())}")
        print(f"  Pedidos: {len(pedidos)}")
        print(f"\n  OK Seed distribuidora_leo completado (mayo 1-31)\n")

    except Exception as e:
        db.rollback()
        print(f"\nX Error: {e}")
        import traceback
        traceback.print_exc()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    print("DistriBot -- Seed distribuidora_leo  (01/05/2026 -> 31/05/2026)")
    print()
    seed()
