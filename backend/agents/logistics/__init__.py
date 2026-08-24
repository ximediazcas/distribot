"""
backend/agents/logistics/
Submódulos de ejecución del AgenteLogístico. Implementación de Strategy Pattern
con ActionRegistry que registra todos los handlers de acciones.
"""

# Importar todos los módulos para registrar los handlers con @ActionRegistry.register()
from backend.agents.logistics import orders  # noqa
from backend.agents.logistics import stock_ops  # noqa
from backend.agents.logistics import transfers  # noqa
from backend.agents.logistics import products  # noqa
from backend.agents.logistics import categories  # noqa
