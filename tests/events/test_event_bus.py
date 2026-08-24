"""Tests para EventBus: publish, suscripción múltiple, aislamiento de tipos y tolerancia a fallos."""

from backend.events.base_event import BaseEvent
from backend.events.event_bus import EventBus


def _make_event(event_type: str = "stock.bajo") -> BaseEvent:
    return BaseEvent(
        tenant_id="tenant_test",
        user_id=1,
        event_type=event_type,
        payload={"producto_id": 99},
    )


def test_publish_llama_handler() -> None:
    """Un handler registrado se invoca al publicar el evento correspondiente."""
    bus = EventBus()
    llamadas: list[BaseEvent] = []

    bus.subscribe("stock.bajo", llamadas.append)
    bus.publish(_make_event("stock.bajo"))

    assert len(llamadas) == 1
    assert llamadas[0].event_type == "stock.bajo"


def test_publish_multiples_handlers() -> None:
    """Todos los handlers suscritos al mismo tipo reciben el evento."""
    bus = EventBus()
    contador = {"a": 0, "b": 0}

    bus.subscribe("pedido.creado", lambda e: contador.__setitem__("a", contador["a"] + 1))
    bus.subscribe("pedido.creado", lambda e: contador.__setitem__("b", contador["b"] + 1))
    bus.publish(_make_event("pedido.creado"))

    assert contador["a"] == 1
    assert contador["b"] == 1


def test_handler_falla_no_propaga() -> None:
    """Si un handler lanza excepción, el siguiente igual se ejecuta."""
    bus = EventBus()
    ejecutado: list[bool] = []

    def handler_malo(event: BaseEvent) -> None:
        raise RuntimeError("error intencional")

    def handler_bueno(event: BaseEvent) -> None:
        ejecutado.append(True)

    bus.subscribe("orden.aprobada", handler_malo)
    bus.subscribe("orden.aprobada", handler_bueno)
    bus.publish(_make_event("orden.aprobada"))

    assert ejecutado == [True]


def test_sin_handlers_no_error() -> None:
    """Publicar un evento sin handlers suscritos no lanza excepción."""
    bus = EventBus()
    bus.publish(_make_event("evento.sin.handler"))


def test_event_type_isolation() -> None:
    """Un handler de tipo A no se invoca cuando se publica un evento de tipo B."""
    bus = EventBus()
    llamadas: list[str] = []

    bus.subscribe("tipo.a", lambda e: llamadas.append("tipo.a"))
    bus.publish(_make_event("tipo.b"))

    assert llamadas == []
