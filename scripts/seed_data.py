"""
scripts/seed_data.py
Inserta los datos iniciales en PostgreSQL (Supabase):
  - Tenants: demo_cliente, cliente_1, cliente_jhony
  - Usuario admin para cada tenant
  - API key del agente para cada tenant

Uso:
    python scripts/seed_data.py
    python scripts/seed_data.py --reset   # borra y re-inserta todo
"""

import sys
import os
import argparse

# Forzar UTF-8 en Windows (evita UnicodeEncodeError)
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import bcrypt
from dotenv import load_dotenv
load_dotenv()

from backend.database.connection import get_db
from backend.database.models import Tenant, User, ApiKey, ProveedorProducto
from backend.services.auth_service import generate_api_key


# Mapeo proveedor → productos por tenant (nombre_proveedor → [nombre_producto, ...])
# Se resuelve contra la BD en tiempo de ejecución para ser agnóstico a IDs.
_PROV_PROD_MAP = {
    "distribuidora_leo": {
        "Arca Continental Lindley": ["Inka Kola 1L x6", "Coca Cola 1L x6", "Agua San Luis 625ml x12"],
        "Alicorp S.A.A.":          ["Arroz Costeño 5kg", "Azúcar Norteña 1kg x10", "Aceite Primor 1L x12", "Fideos Don Vittorio 500g x20"],
        "P&G Perú S.R.L.":         ["Detergente Ariel 1kg x10", "Shampoo H&S 400ml x12", "Jabón Marsella 230g x72"],
        "Backus y Johnston":        ["Pilsen 310ml x24"],
    },
    "demo_cliente": {
        "Arca Continental Lindley": ["Inka Kola 1L x6", "Coca Cola 1L x6", "Agua San Luis 625ml x12"],
        "Alicorp S.A.A.":          ["Arroz Costeño 5kg", "Azúcar Norteña 1kg x10", "Aceite Primor 1L x12", "Fideos Don Vittorio 500g x20"],
        "P&G Perú S.R.L.":         ["Detergente Ariel 1kg x10", "Shampoo H&S 400ml x12", "Jabón Marsella 230g x72"],
        "Backus y Johnston":        ["Pilsen 310ml x24"],
    },
}


# ─── Datos iniciales ──────────────────────────────────────────────────────────

TENANTS = [
    # demo_cliente lleva los 5 usuarios de demo y necesita un plan que los admita.
    {"id": "demo_cliente",  "nombre": "Demo Cliente",      "plan": "professional"},
    {"id": "cliente_1",     "nombre": "Cliente Genérico",  "plan": "starter"},
    {"id": "cliente_jhony", "nombre": "Jhony Distribuciones", "plan": "comercial"},
]

ADMIN_PASSWORD = "Admin123!"   # cambiar después de instalar


# ─── Helpers ──────────────────────────────────────────────────────────────────

def _hash_pw(pw: str) -> str:
    return bcrypt.hashpw(pw.encode(), bcrypt.gensalt()).decode()


def seed(reset: bool = False):
    db = get_db()
    try:
        if reset:
            print("⚠  Borrando datos existentes...")
            db.query(ApiKey).delete()
            db.query(User).delete()
            db.query(Tenant).delete()
            db.commit()
            print("✓ Datos borrados")

        for t in TENANTS:
            existing = db.query(Tenant).filter(Tenant.id == t["id"]).first()
            if existing:
                print(f"  ↷ Tenant '{t['id']}' ya existe — omitido")
                continue

            db.add(Tenant(
                id     = t["id"],
                nombre = t["nombre"],
                plan   = t["plan"],
                activo = True,
            ))
            db.commit()
            print(f"  ✓ Tenant creado: {t['id']}")

            # Usuario admin
            db.add(User(
                tenant_id     = t["id"],
                username      = "admin",
                password_hash = _hash_pw(ADMIN_PASSWORD),
                nombre        = f"Admin {t['nombre']}",
                activo        = True,
            ))
            db.commit()
            print(f"    ✓ Usuario admin@{t['id']} creado (pw: {ADMIN_PASSWORD})")

        db.close()

        # Generar API keys (abre nueva sesión dentro de generate_api_key)
        print()
        print("─" * 60)
        print("Generando API keys para el agente...")
        print("─" * 60)
        for t in TENANTS:
            # Verificar si ya tiene key
            db2 = get_db()
            try:
                ya_tiene = db2.query(ApiKey).filter(ApiKey.tenant_id == t["id"]).count()
            finally:
                db2.close()

            if ya_tiene:
                print(f"  ↷ {t['id']}: ya tiene API key — omitida")
                continue

            raw_key = generate_api_key(t["id"], f"Agente PC — {t['nombre']}")
            print(f"  ✓ {t['id']}: {raw_key}")

        print()
        print("─" * 60)
        print("IMPORTANTE: Guarda las API keys arriba.")
        print("Pégalas en agent/config.json de cada instalación.")
        print("─" * 60)

        _seed_proveedores_productos()

    except Exception as e:
        db.rollback()
        print(f"✗ Error durante seed: {e}")
        raise
    finally:
        try:
            db.close()
        except Exception:
            pass


def _seed_proveedores_productos():
    from backend.database.models import Proveedor, Producto
    db = get_db()
    try:
        print()
        print("─" * 60)
        print("Vinculando proveedores con productos...")
        print("─" * 60)
        insertados = 0
        for tenant_id, prov_map in _PROV_PROD_MAP.items():
            for prov_nombre, prod_nombres in prov_map.items():
                prov = db.query(Proveedor).filter(
                    Proveedor.tenant_id == tenant_id,
                    Proveedor.nombre == prov_nombre,
                    Proveedor.activo == True,
                ).first()
                if not prov:
                    print(f"  ! Proveedor '{prov_nombre}' no encontrado en {tenant_id} — omitido")
                    continue
                for prod_nombre in prod_nombres:
                    prod = db.query(Producto).filter(
                        Producto.tenant_id == tenant_id,
                        Producto.nombre == prod_nombre,
                        Producto.activo == True,
                    ).first()
                    if not prod:
                        print(f"    ! Producto '{prod_nombre}' no encontrado — omitido")
                        continue
                    existe = db.query(ProveedorProducto).filter(
                        ProveedorProducto.tenant_id == tenant_id,
                        ProveedorProducto.proveedor_id == prov.id,
                        ProveedorProducto.producto_id == prod.id,
                    ).first()
                    if not existe:
                        db.add(ProveedorProducto(
                            tenant_id=tenant_id,
                            proveedor_id=prov.id,
                            producto_id=prod.id,
                        ))
                        insertados += 1
        db.commit()
        print(f"  OK {insertados} vinculos insertados")
    except Exception as e:
        db.rollback()
        print(f"  Error: {e}")
        raise
    finally:
        db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="DistriBot — Seed inicial de datos")
    parser.add_argument("--reset", action="store_true",
                        help="Borra todos los tenants/usuarios/keys antes de insertar")
    args = parser.parse_args()

    print("DistriBot — Seed de datos iniciales")
    print("=" * 60)
    seed(reset=args.reset)
    print()
    print("✓ Seed completado.")
