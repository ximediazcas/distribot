"""
scripts/create_tenant.py
CLI para gestionar tenants, usuarios y API keys.

Uso:
    # Crear tenant nuevo (con usuario admin incluido)
    python scripts/create_tenant.py --tenant cliente_1 --create --nombre "Empresa Demo" --username admin --password MiPass123

    # Crear usuario del chatbot en un tenant existente
    python scripts/create_tenant.py --tenant cliente_1 --username admin --password MiPass123

    # Generar API key para el agente
    python scripts/create_tenant.py --tenant cliente_1 --apikey --desc "PC La Hermelinda"

    # Ver estado de un tenant
    python scripts/create_tenant.py --tenant cliente_1 --info

    # Rotar API key (desactivar vieja + generar nueva)
    python scripts/create_tenant.py --tenant cliente_1 --rotate-key 3
"""

import argparse
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import bcrypt
from backend.database.connection import get_db
from backend.database.models import Tenant, User, ApiKey, AuthLog
from backend.services.auth_service import generate_api_key, is_username_taken


def create_tenant(tenant_id: str, nombre: str, plan: str = "starter"):
    db = get_db()
    try:
        existing = db.query(Tenant).filter(Tenant.id == tenant_id).first()
        if existing:
            print(f"✗ El tenant '{tenant_id}' ya existe.")
            return False
        db.add(Tenant(id=tenant_id, nombre=nombre, activo=True, plan=plan))
        db.commit()
        print(f"✓ Tenant creado: {tenant_id} ({nombre}) — plan: {plan}")
        return True
    finally:
        db.close()


def create_user(tenant_id: str, username: str, password: str, nombre: str = ""):
    db = get_db()
    try:
        tenant = db.query(Tenant).filter(Tenant.id == tenant_id).first()
        if not tenant:
            print(f"✗ Tenant '{tenant_id}' no existe en la BD.")
            return

        password_hash = bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()

        existing = (
            db.query(User)
            .filter(User.tenant_id == tenant_id, User.username == username)
            .first()
        )
        if existing:
            # Actualizar contraseña de usuario existente
            existing.password_hash = password_hash
            existing.nombre        = nombre or username
        else:
            # Verificar que el username no esté tomado en otro tenant
            if is_username_taken(username):
                print(f"✗ El usuario '{username}' ya existe en otro tenant.")
                print(f"  Elige un nombre de usuario único (ej: admin_{tenant_id})")
                return
            db.add(User(
                tenant_id     = tenant_id,
                username      = username,
                password_hash = password_hash,
                nombre        = nombre or username,
            ))

        db.commit()
        print(f"✓ Usuario creado/actualizado: {username}@{tenant_id}")
    finally:
        db.close()


def create_api_key_cmd(tenant_id: str, descripcion: str):
    db = get_db()
    try:
        tenant = db.query(Tenant).filter(Tenant.id == tenant_id).first()
        if not tenant:
            print(f"✗ Tenant '{tenant_id}' no existe.")
            return
    finally:
        db.close()

    raw_key = generate_api_key(tenant_id, descripcion)
    print()
    print("=" * 55)
    print(f"  ✓ API Key generada para '{tenant_id}'")
    print(f"  Descripción: {descripcion}")
    print()
    print(f"  KEY: {raw_key}")
    print()
    print("  ⚠  Copia esta key ahora — no se puede recuperar.")
    print("  Pégala en config.json del agente como 'api_key'.")
    print("=" * 55)


def show_info(tenant_id: str):
    db = get_db()
    try:
        tenant = db.query(Tenant).filter(Tenant.id == tenant_id).first()
        if not tenant:
            print(f"✗ Tenant '{tenant_id}' no encontrado")
            return

        print(f"\n── Tenant: {tenant.id} ──────────────────────")
        print(f"  Nombre:  {tenant.nombre}")
        print(f"  Estado:  {'✓ activo' if tenant.activo else '✗ inactivo'}")
        print(f"  Plan:    {tenant.plan}")
        print(f"  Creado:  {tenant.created_at}")

        users = db.query(User).filter(User.tenant_id == tenant_id).all()
        print(f"\n── Usuarios ({len(users)}) ──────────────────────")
        for u in users:
            estado = "✓" if u.activo else "✗"
            print(f"  {estado} {u.username} ({u.nombre}) — último login: {u.last_login or 'nunca'}")

        keys = db.query(ApiKey).filter(ApiKey.tenant_id == tenant_id).all()
        print(f"\n── API Keys ({len(keys)}) ──────────────────────")
        for k in keys:
            estado = "✓" if k.activa else "✗"
            print(f"  {estado} [id={k.id}] {k.descripcion} — creada: {k.created_at} | último uso: {k.last_used or 'nunca'}")

        logs = (
            db.query(AuthLog)
            .filter(AuthLog.tenant_id == tenant_id)
            .order_by(AuthLog.timestamp.desc())
            .limit(10)
            .all()
        )
        print(f"\n── Últimos intentos de auth ─────────────")
        for l in logs:
            icon = "✓" if l.resultado == "ok" else "✗"
            print(f"  {icon} {l.timestamp} | {l.tipo} | {l.motivo or ''} | ip: {l.ip}")
        print()
    finally:
        db.close()


def rotate_key(tenant_id: str, key_id: int, descripcion: str = ""):
    db = get_db()
    try:
        key = (
            db.query(ApiKey)
            .filter(ApiKey.id == key_id, ApiKey.tenant_id == tenant_id)
            .first()
        )
        if key:
            key.activa = False
            db.commit()
            print(f"✓ API key #{key_id} desactivada")
        else:
            print(f"✗ API key #{key_id} no encontrada para tenant '{tenant_id}'")
            return
    finally:
        db.close()

    create_api_key_cmd(tenant_id, descripcion or f"rotada desde #{key_id}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="DistriBot — Gestión de tenants")
    parser.add_argument("--tenant",     required=True, help="ID del tenant (ej: cliente_1)")
    parser.add_argument("--create",     action="store_true", help="Crear el tenant (requiere --nombre)")
    parser.add_argument("--nombre",     help="Nombre de la empresa (al crear tenant) o nombre visible del usuario", default="")
    parser.add_argument("--plan",       help="Plan del tenant al crear (starter | comercial | professional | empresarial)", default="starter")
    parser.add_argument("--username",   help="Nombre de usuario del chatbot")
    parser.add_argument("--password",   help="Contraseña del usuario")
    parser.add_argument("--apikey",     action="store_true", help="Generar API key para el agente")
    parser.add_argument("--desc",       help="Descripción de la API key", default="")
    parser.add_argument("--info",       action="store_true", help="Ver info del tenant")
    parser.add_argument("--rotate-key", type=int, metavar="KEY_ID", help="Rotar API key por ID")
    args = parser.parse_args()

    if args.info:
        show_info(args.tenant)
    elif args.apikey:
        create_api_key_cmd(args.tenant, args.desc or "agente principal")
    elif args.rotate_key:
        rotate_key(args.tenant, args.rotate_key, args.desc)
    elif args.create:
        if not args.nombre:
            print("✗ --create requiere --nombre \"Nombre de la empresa\"")
            sys.exit(1)
        ok = create_tenant(args.tenant, args.nombre, args.plan)
        if ok and args.username and args.password:
            create_user(args.tenant, args.username, args.password, args.nombre)
    elif args.username and args.password:
        create_user(args.tenant, args.username, args.password, args.nombre)
    else:
        parser.print_help()
