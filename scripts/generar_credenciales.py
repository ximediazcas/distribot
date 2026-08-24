#!/usr/bin/env python
"""
Script para generar credenciales aleatorias seguras.
Uso: python scripts/generar_credenciales.py
"""

import secrets
import string
import sys

def generar_jwt_secret(longitud=64):
    """Genera JWT_SECRET seguro (64+ caracteres)."""
    # Usar caracteres URL-safe
    return secrets.token_urlsafe(longitud)

def generar_password(longitud=32):
    """Genera contraseña segura con mayúsculas, minúsculas, números, símbolos."""
    caracteres = string.ascii_letters + string.digits + "!@#$%^&*()_+-=[]{}|;:,.<>?"
    password = ''.join(secrets.choice(caracteres) for _ in range(longitud))
    return password

def generar_secret(longitud=32):
    """Genera secret aleatorio."""
    return secrets.token_hex(longitud // 2)

def main():
    print("\n" + "="*60)
    print("  GENERADOR DE CREDENCIALES SEGURAS — DistriBot")
    print("="*60 + "\n")

    jwt_secret = generar_jwt_secret(64)
    admin_password = generar_password(32)
    admin_secret = generar_secret(32)

    print("📋 NUEVAS CREDENCIALES GENERADAS:\n")

    print(f"JWT_SECRET={jwt_secret}")
    print(f"ADMIN_PASSWORD={admin_password}")
    print(f"ADMIN_SECRET={admin_secret}")

    print("\n" + "="*60)
    print("✅ Copia estos valores en tu .env")
    print("⚠️  NO compartas estos valores públicamente")
    print("="*60 + "\n")

    # Guardar a un archivo temporal para comodidad
    with open("credentials_temp.txt", "w") as f:
        f.write(f"JWT_SECRET={jwt_secret}\n")
        f.write(f"ADMIN_PASSWORD={admin_password}\n")
        f.write(f"ADMIN_SECRET={admin_secret}\n")

    print("💾 Guardado en: credentials_temp.txt (elimina después de actualizar .env)")
    print()

if __name__ == "__main__":
    main()
