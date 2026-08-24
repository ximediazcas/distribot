"""
scripts/generate_demo_data.py
Genera datos simulados para un tenant.
Por defecto genera data para cliente_1 (La Hermelinda, Trujillo).

Uso:
    python scripts/generate_demo_data.py
    python scripts/generate_demo_data.py --tenant cliente_1 --dias 90
"""

import os
import csv
import random
import argparse
from datetime import datetime, timedelta

# ─── Productos de La Hermelinda (distribuidora de bebidas/abarrotes) ──────────

PRODUCTOS = [
    # (codigo, nombre, categoria, unidad, precio_compra, precio_venta, stock_min)
    ("BEB001", "Inca Kola 600ml",           "Bebidas",    "UND", 1.80, 2.50, 50),
    ("BEB002", "Inca Kola 1.5L",            "Bebidas",    "UND", 3.20, 4.50, 30),
    ("BEB003", "Coca Cola 600ml",           "Bebidas",    "UND", 1.80, 2.50, 50),
    ("BEB004", "Coca Cola 1.5L",            "Bebidas",    "UND", 3.20, 4.50, 30),
    ("BEB005", "Pepsi 600ml",               "Bebidas",    "UND", 1.60, 2.30, 40),
    ("BEB006", "Sprite 600ml",              "Bebidas",    "UND", 1.60, 2.30, 40),
    ("BEB007", "Agua San Luis 625ml",       "Bebidas",    "UND", 0.80, 1.20, 100),
    ("BEB008", "Agua San Luis 2.5L",        "Bebidas",    "UND", 2.00, 2.80, 50),
    ("BEB009", "Cielo 625ml",               "Bebidas",    "UND", 0.70, 1.10, 80),
    ("BEB010", "Fanta Naranja 600ml",       "Bebidas",    "UND", 1.60, 2.30, 30),
    ("BEB011", "Powerade Azul 500ml",       "Bebidas",    "UND", 2.50, 3.50, 20),
    ("BEB012", "Gatorade Naranja 500ml",    "Bebidas",    "UND", 2.80, 4.00, 20),
    ("CER001", "Pilsen Callao 620ml",       "Cervezas",   "UND", 3.50, 5.00, 48),
    ("CER002", "Cristal 620ml",             "Cervezas",   "UND", 3.50, 5.00, 48),
    ("CER003", "Cusqueña Dorada 620ml",     "Cervezas",   "UND", 4.00, 6.00, 24),
    ("CER004", "Cusqueña Negra 620ml",      "Cervezas",   "UND", 4.50, 6.50, 12),
    ("CER005", "Corona 355ml",              "Cervezas",   "UND", 5.00, 7.50, 12),
    ("LIC001", "Ron Cartavio 750ml",        "Licores",    "BOT", 28.00, 38.00, 6),
    ("LIC002", "Pisco Queirolo 750ml",      "Licores",    "BOT", 25.00, 35.00, 6),
    ("LIC003", "Whisky Old Times 750ml",    "Licores",    "BOT", 35.00, 50.00, 4),
    ("SNK001", "Papitas Lays 42g",          "Snacks",     "UND", 1.20, 2.00, 30),
    ("SNK002", "Chizitos 55g",              "Snacks",     "UND", 1.00, 1.80, 30),
    ("SNK003", "Galleta Oreo 36g",          "Snacks",     "UND", 1.20, 2.00, 24),
    ("SNK004", "Galleta Soda 154g",         "Snacks",     "UND", 2.50, 3.50, 20),
    ("SNK005", "Sublime 32g",               "Snacks",     "UND", 1.00, 1.80, 30),
    ("ALI001", "Arroz Costeño 5kg",         "Abarrotes",  "SAC", 18.00, 24.00, 10),
    ("ALI002", "Aceite Primor 1L",          "Abarrotes",  "UND", 8.00, 11.00, 12),
    ("ALI003", "Azúcar Rubia 1kg",          "Abarrotes",  "UND", 3.00, 4.50, 20),
    ("ALI004", "Fideos Don Vittorio 500g",  "Abarrotes",  "UND", 2.50, 3.80, 24),
    ("ALI005", "Leche Gloria 400g",         "Abarrotes",  "UND", 4.50, 6.50, 12),
    ("ALI006", "Atún Florida 170g",         "Abarrotes",  "UND", 3.80, 5.50, 12),
    ("ALI007", "Sal Marina 1kg",            "Abarrotes",  "UND", 1.00, 1.80, 20),
    ("HIG001", "Papel Higiénico Elite x4",  "Higiene",    "PAQ", 5.50, 8.00, 10),
    ("HIG002", "Jabón Bolivar 230g",        "Higiene",    "UND", 2.00, 3.20, 12),
    ("HIG003", "Detergente Ariel 500g",     "Higiene",    "UND", 7.50, 11.00, 8),
    ("HIG004", "Shampoo Pantene 400ml",     "Higiene",    "UND", 14.00, 20.00, 6),
    ("CON001", "Nescafé Classic 50g",       "Conservas",  "UND", 6.00, 9.00, 10),
    ("CON002", "Milo 400g",                 "Conservas",  "UND", 12.00, 17.00, 8),
    ("CON003", "Maggi Caldo Gallina x12",   "Conservas",  "CAJ", 4.50, 7.00, 12),
    ("CON004", "Tomate La Cocinera 400g",   "Conservas",  "UND", 2.80, 4.20, 12),
    ("CON005", "Mayonesa Alacena 500g",     "Conservas",  "UND", 7.00, 10.00, 8),
    ("CON006", "Mermelada Fanny 300g",      "Conservas",  "UND", 5.50, 8.00, 6),
    ("DES001", "Yogurt Gloria 1kg",         "Lácteos",    "UND", 8.00, 12.00, 6),
    ("DES002", "Mantequilla Gloria 200g",   "Lácteos",    "UND", 6.50, 9.50, 6),
    ("DES003", "Queso Edam 250g",           "Lácteos",    "UND", 9.00, 13.00, 4),
    ("TAB001", "Cigarros Hamilton x20",     "Tabaco",     "CAJ", 9.00, 13.00, 10),
    ("TAB002", "Cigarros Marlboro x20",     "Tabaco",     "CAJ", 14.00, 20.00, 6),
    ("MIS001", "Pila Duracell AA x2",       "Varios",     "PAQ", 4.50, 7.00, 8),
    ("MIS002", "Encendedor BIC",            "Varios",     "UND", 1.50, 3.00, 10),
    ("MIS003", "Bolsa Plástica x100",       "Varios",     "PAQ", 3.00, 5.00, 5),
]

PROVEEDORES = [
    "Backus & Johnston",
    "Lindley (Arca Continental)",
    "Gloria S.A.",
    "Alicorp",
    "Molitalia",
    "Nestlé Perú",
    "P&G Perú",
    "Unilever Perú",
    "Distribuidora Norte",
    "Mayorista Trujillo",
]

CLIENTES = [
    "Bodega El Sol",
    "Minimarket Los Andes",
    "Restaurante La Granja",
    "Bodega Santa Rosa",
    "Cevichería El Puerto",
    "Bodega Flores",
    "Minimarket Express",
    "Hotel El Centro",
    "Pollería La Brasa",
    "Bodega San Martín",
    "Tienda Familiar",
    "Mercado Modelo",
    "Bodega La Esquina",
    "Jugería Tropical",
    "Snack Bar Nuevo",
]


def fecha_str(date: datetime) -> str:
    return date.strftime("%Y-%m-%d")


def generar_datos(tenant_id: str, dias: int, output_dir: str):
    os.makedirs(output_dir, exist_ok=True)
    hoy = datetime.now()

    # ── Stock inicial ──────────────────────────────────────────────────────────
    stock_inicial = {}
    for p in PRODUCTOS:
        stock_inicial[p[0]] = random.randint(p[6] * 2, p[6] * 10)

    # ── Simular entradas y salidas ────────────────────────────────────────────
    entradas = []
    salidas  = []
    stock    = dict(stock_inicial)

    for dia in range(dias, 0, -1):
        fecha = hoy - timedelta(days=dia)

        # Entradas: 2-4 veces por semana
        if random.random() < 0.45:
            n_entradas = random.randint(3, 8)
            productos_entrada = random.sample(PRODUCTOS, n_entradas)
            for p in productos_entrada:
                cantidad = random.randint(20, 100)
                stock[p[0]] = stock.get(p[0], 0) + cantidad
                entradas.append({
                    "fecha":       fecha_str(fecha),
                    "codigo":      p[0],
                    "nombre":      p[1],
                    "categoria":   p[3],
                    "cantidad":    cantidad,
                    "proveedor":   random.choice(PROVEEDORES),
                    "precio_unit": round(p[4], 2),
                    "referencia":  f"FAC-{random.randint(1000,9999)}",
                })

        # Salidas: todos los días
        n_salidas = random.randint(5, 15)
        productos_venta = random.choices(PRODUCTOS, k=n_salidas)
        for p in productos_venta:
            cantidad = random.randint(1, 20)
            if stock.get(p[0], 0) >= cantidad:
                stock[p[0]] -= cantidad
                salidas.append({
                    "fecha":       fecha_str(fecha),
                    "codigo":      p[0],
                    "nombre":      p[1],
                    "categoria":   p[3],
                    "cantidad":    cantidad,
                    "cliente":     random.choice(CLIENTES),
                    "precio_unit": round(p[5], 2),
                    "referencia":  f"PED-{random.randint(1000,9999)}",
                })

    # ── Escribir productos.csv ─────────────────────────────────────────────────
    with open(f"{output_dir}/productos.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=[
            "codigo", "nombre", "categoria", "unidad",
            "precio_compra", "precio_venta", "stock_min"
        ])
        writer.writeheader()
        for p in PRODUCTOS:
            writer.writerow({
                "codigo": p[0], "nombre": p[1], "categoria": p[2],
                "unidad": p[3], "precio_compra": p[4],
                "precio_venta": p[5], "stock_min": p[6],
            })
    print(f"  ✓ productos.csv — {len(PRODUCTOS)} productos")

    # ── Escribir stock.csv ────────────────────────────────────────────────────
    with open(f"{output_dir}/stock.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["codigo", "nombre", "categoria", "cantidad"])
        writer.writeheader()
        for p in PRODUCTOS:
            writer.writerow({
                "codigo":    p[0],
                "nombre":    p[1],
                "categoria": p[2],
                "cantidad":  stock.get(p[0], 0),
            })
    print(f"  ✓ stock.csv — {len(PRODUCTOS)} productos con stock actual")

    # ── Escribir entradas.csv ─────────────────────────────────────────────────
    with open(f"{output_dir}/entradas.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=[
            "fecha", "codigo", "nombre", "categoria",
            "cantidad", "proveedor", "precio_unit", "referencia"
        ])
        writer.writeheader()
        writer.writerows(entradas)
    print(f"  ✓ entradas.csv — {len(entradas)} registros")

    # ── Escribir salidas.csv ──────────────────────────────────────────────────
    with open(f"{output_dir}/salidas.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=[
            "fecha", "codigo", "nombre", "categoria",
            "cantidad", "cliente", "precio_unit", "referencia"
        ])
        writer.writeheader()
        writer.writerows(salidas)
    print(f"  ✓ salidas.csv — {len(salidas)} registros")

    print(f"\n✅ Data generada en: {output_dir}/")
    print(f"   Período: {fecha_str(hoy - timedelta(days=dias))} → {fecha_str(hoy)}")
    stock_total = sum(stock.values())
    print(f"   Stock total actual: {stock_total:,} unidades")


# ─── Carga en BD ──────────────────────────────────────────────────────────────

def cargar_en_bd(tenant_id: str, data_dir: str):
    """Carga los CSVs generados directamente en SQLite."""
    import sys
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

    from backend.database.connection import get_db

    conn = get_db()
    cursor = conn.cursor()

    print(f"\n── Cargando en BD (tenant: {tenant_id}) ──")

    # Productos
    with open(f"{data_dir}/productos.csv", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            cursor.execute("""
                INSERT INTO productos (tenant_id, codigo, nombre, categoria, unidad,
                                       precio_compra, precio_venta, stock_min)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(tenant_id, codigo) DO UPDATE SET
                    nombre=excluded.nombre, precio_venta=excluded.precio_venta
            """, (tenant_id, row["codigo"], row["nombre"], row["categoria"],
                  row["unidad"], float(row["precio_compra"]),
                  float(row["precio_venta"]), int(row["stock_min"])))

    # Stock
    with open(f"{data_dir}/stock.csv", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            prod = cursor.execute(
                "SELECT id FROM productos WHERE tenant_id=? AND codigo=?",
                (tenant_id, row["codigo"])
            ).fetchone()
            if prod:
                cursor.execute("""
                    INSERT INTO stock (tenant_id, producto_id, cantidad)
                    VALUES (?, ?, ?)
                    ON CONFLICT(tenant_id, producto_id) DO UPDATE SET
                        cantidad=excluded.cantidad
                """, (tenant_id, prod[0], int(row["cantidad"])))

    # Entradas
    with open(f"{data_dir}/entradas.csv", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            prod = cursor.execute(
                "SELECT id FROM productos WHERE tenant_id=? AND codigo=?",
                (tenant_id, row["codigo"])
            ).fetchone()
            if prod:
                cursor.execute("""
                    INSERT INTO entradas (tenant_id, producto_id, cantidad, proveedor,
                                          precio_unit, fecha, referencia)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (tenant_id, prod[0], int(row["cantidad"]), row["proveedor"],
                      float(row["precio_unit"]), row["fecha"], row["referencia"]))

    # Salidas
    with open(f"{data_dir}/salidas.csv", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            prod = cursor.execute(
                "SELECT id FROM productos WHERE tenant_id=? AND codigo=?",
                (tenant_id, row["codigo"])
            ).fetchone()
            if prod:
                cursor.execute("""
                    INSERT INTO salidas (tenant_id, producto_id, cantidad, cliente,
                                         precio_unit, fecha, referencia)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (tenant_id, prod[0], int(row["cantidad"]), row["cliente"],
                      float(row["precio_unit"]), row["fecha"], row["referencia"]))

    conn.commit()
    conn.close()

    # Resumen
    conn2 = get_db()
    p = conn2.execute("SELECT COUNT(*) FROM productos WHERE tenant_id=?", (tenant_id,)).fetchone()[0]
    s = conn2.execute("SELECT COUNT(*) FROM stock WHERE tenant_id=?", (tenant_id,)).fetchone()[0]
    e = conn2.execute("SELECT COUNT(*) FROM entradas WHERE tenant_id=?", (tenant_id,)).fetchone()[0]
    sa = conn2.execute("SELECT COUNT(*) FROM salidas WHERE tenant_id=?", (tenant_id,)).fetchone()[0]
    conn2.close()

    print(f"  ✓ productos: {p}")
    print(f"  ✓ stock:     {s}")
    print(f"  ✓ entradas:  {e}")
    print(f"  ✓ salidas:   {sa}")
    print(f"\n✅ BD cargada para tenant '{tenant_id}'")


# ─── Main ─────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Generar datos simulados para un tenant")
    parser.add_argument("--tenant", default="cliente_1", help="ID del tenant")
    parser.add_argument("--dias",   type=int, default=90, help="Días de historial")
    parser.add_argument("--solo-csv", action="store_true", help="Solo generar CSVs, no cargar en BD")
    args = parser.parse_args()

    output_dir = f"data/{args.tenant}"

    print(f"\n━━ Generando datos para '{args.tenant}' ({args.dias} días) ━━\n")
    generar_datos(args.tenant, args.dias, output_dir)

    if not args.solo_csv:
        cargar_en_bd(args.tenant, output_dir)