"""
backend/shared.py
Estado compartido en memoria entre módulos — evita imports circulares.
"""

import threading
import time


class _BoundedTTLCache:
    """Dict en memoria con TTL por entrada y límite de tamaño máximo.
    Evita crecimiento ilimitado cuando hay muchos tenants.
    Thread-safe usando un RLock global."""

    def __init__(self, maxsize: int, ttl: float):
        self._maxsize = maxsize
        self._ttl     = ttl
        self._data: dict[str, tuple] = {}  # key → (value, expires_at)
        self._lock = threading.RLock()

    def __setitem__(self, key: str, value) -> None:
        with self._lock:
            self._evict_expired()
            if len(self._data) >= self._maxsize and key not in self._data:
                # Eliminar la entrada más antigua
                oldest = min(self._data, key=lambda k: self._data[k][1])
                del self._data[oldest]
            self._data[key] = (value, time.monotonic() + self._ttl)

    def __getitem__(self, key: str):
        with self._lock:
            entry = self._data.get(key)
            if entry is None:
                raise KeyError(key)
            value, exp = entry
            if time.monotonic() > exp:
                del self._data[key]
                raise KeyError(key)
            return value

    def get(self, key: str, default=None):
        try:
            return self[key]
        except KeyError:
            return default

    def __contains__(self, key: str) -> bool:
        return self.get(key) is not None

    def _evict_expired(self) -> None:
        now = time.monotonic()
        stale = [k for k, (_, exp) in self._data.items() if now > exp]
        for k in stale:
            del self._data[k]


# Cache de heartbeats por tenant: {tenant_id: {"ts": datetime, "version": str, ...}}
# Escrito por routes_sync, leído por routes_admin.
# Máximo 500 tenants en memoria; TTL 10 minutos para evitar datos obsoletos.
heartbeat_cache: _BoundedTTLCache = _BoundedTTLCache(maxsize=500, ttl=600)
