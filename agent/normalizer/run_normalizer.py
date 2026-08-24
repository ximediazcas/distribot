"""
run_normalizer.py — CLI para ejecutar normalizers de clientes DistriBot.

Uso:
    python run_normalizer.py --normalizer farmacia \\
        --source "C:/Farmawin/export.xlsx" --staging staging/

    python run_normalizer.py --normalizer farmacia \\
        --source "C:/Farmawin/export.xlsx" --staging staging/ --watch

Argumentos:
    --normalizer   Nombre del normalizer (busca en normalizer/examples/<nombre>_normalizer.py)
    --source       Ruta al archivo Excel/CSV crudo del cliente
    --staging      Directorio donde se guardan los CSV limpios (default: staging/)
    --watch        Monitorea cambios en --source y re-normaliza automáticamente
    --interval     Segundos entre checks en modo --watch (default: 30)
    --config       Ruta opcional al JSON de config del normalizer
    --log-level    Nivel de logging: DEBUG, INFO, WARNING (default: INFO)
"""

import argparse
import importlib
import logging
import sys
import time
from pathlib import Path


def setup_logging(level: str) -> None:
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s  %(levelname)-8s  %(name)s — %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


def load_normalizer_class(name: str):
    """
    Carga dinámicamente la clase <Nombre>Normalizer desde
    normalizer/examples/<name>_normalizer.py.

    Ejemplo: "farmacia" → FarmaciaNormalizer desde examples/farmacia_normalizer.py
    """
    # Asegurar que el directorio del script esté en sys.path
    script_dir = Path(__file__).parent.parent  # agent/
    if str(script_dir) not in sys.path:
        sys.path.insert(0, str(script_dir))

    module_path = f"normalizer.examples.{name}_normalizer"
    class_name = f"{name.capitalize()}Normalizer"

    try:
        module = importlib.import_module(module_path)
    except ModuleNotFoundError:
        candidates = list(Path(__file__).parent.glob("examples/*_normalizer.py"))
        names = [p.stem.replace("_normalizer", "") for p in candidates]
        raise SystemExit(
            f"Error: no se encontró el normalizer '{name}'.\n"
            f"Normalizers disponibles: {names}\n"
            f"Ruta buscada: {module_path}"
        )

    if not hasattr(module, class_name):
        raise SystemExit(
            f"Error: el módulo '{module_path}' no contiene la clase '{class_name}'."
        )

    return getattr(module, class_name)


def run_once(normalizer, source: str, staging: str, logger: logging.Logger) -> bool:
    """Ejecuta el normalizer una vez. Retorna True si tuvo éxito."""
    try:
        results = normalizer.run(source, staging)
        totals = " | ".join(f"{t}: {n}" for t, n in results.items())
        logger.info("Normalización completada. Registros — %s", totals)
        return True
    except Exception as exc:
        logger.error("Error durante la normalización: %s", exc)
        return False


def watch_loop(normalizer, source: str, staging: str, interval: int, logger: logging.Logger) -> None:
    """
    Monitorea el archivo fuente y re-normaliza cuando cambia su mtime.
    Sale con Ctrl+C.
    """
    source_path = Path(source)
    last_mtime: float = 0.0

    logger.info("Modo --watch activo. Monitoreando '%s' cada %ds. Ctrl+C para salir.", source, interval)

    while True:
        try:
            current_mtime = source_path.stat().st_mtime if source_path.exists() else 0.0
        except OSError:
            current_mtime = 0.0

        if current_mtime != last_mtime:
            if current_mtime == 0.0:
                logger.warning("Archivo fuente no encontrado: %s", source)
            else:
                if last_mtime != 0.0:
                    logger.info("Cambio detectado en '%s' — re-normalizando...", source)
                run_once(normalizer, source, staging, logger)
                last_mtime = current_mtime

        try:
            time.sleep(interval)
        except KeyboardInterrupt:
            logger.info("Modo --watch detenido por el usuario.")
            break


def main() -> None:
    parser = argparse.ArgumentParser(
        description="DistriBot Normalizer — limpia datos sucios antes de enviarlos al agente.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument(
        "--normalizer", required=True,
        help="Nombre del normalizer (ej: farmacia, ferreteria, distribuidora)"
    )
    parser.add_argument(
        "--source", required=True,
        help="Ruta al archivo Excel/CSV crudo del cliente"
    )
    parser.add_argument(
        "--staging", default="staging/",
        help="Directorio de salida para los CSV limpios (default: staging/)"
    )
    parser.add_argument(
        "--watch", action="store_true",
        help="Monitorear cambios en --source y re-normalizar automáticamente"
    )
    parser.add_argument(
        "--interval", type=int, default=30,
        help="Segundos entre checks en modo --watch (default: 30)"
    )
    parser.add_argument(
        "--config", default=None,
        help="Ruta opcional al JSON de configuración del normalizer"
    )
    parser.add_argument(
        "--log-level", default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="Nivel de logging (default: INFO)"
    )

    args = parser.parse_args()
    setup_logging(args.log_level)
    logger = logging.getLogger("run_normalizer")

    logger.info("Cargando normalizer '%s'...", args.normalizer)
    NormalizerClass = load_normalizer_class(args.normalizer)
    normalizer = NormalizerClass(config_path=args.config)
    logger.info("Normalizer '%s' listo.", NormalizerClass.__name__)

    if args.watch:
        watch_loop(normalizer, args.source, args.staging, args.interval, logger)
    else:
        success = run_once(normalizer, args.source, args.staging, logger)
        sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
