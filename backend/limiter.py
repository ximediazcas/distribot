"""
backend/limiter.py
Instancia global del rate limiter (SlowAPI).
Separada de main.py para evitar imports circulares desde los routers.
"""

from slowapi import Limiter
from slowapi.util import get_remote_address

limiter = Limiter(key_func=get_remote_address, default_limits=["120/minute"])
