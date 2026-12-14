import json
import logging
import time
from collections.abc import Generator
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from src import config

logger = logging.getLogger(__name__)


@contextmanager
def medir(tiempos: dict[str, float], etapa: str) -> Generator[None, None, None]:
    inicio = time.perf_counter()
    try:
        yield
    finally:
        tiempos[etapa] = time.perf_counter() - inicio


def resumir_uso(usage_metadata: dict | None) -> tuple[dict | None, float | None]:
    if not usage_metadata:
        return None, None

    tokens = {
        "entrada": int(usage_metadata.get("input_tokens", 0)),
        "salida": int(usage_metadata.get("output_tokens", 0)),
        "total": int(usage_metadata.get("total_tokens", 0)),
    }
    costo = (
        tokens["entrada"] * float(config.TARIFA_ENTRADA_X1M)
        + tokens["salida"] * float(config.TARIFA_SALIDA_X1M)
    ) / 1_000_000
    return tokens, round(costo, 8)


def guardar_jsonl(registro: dict, nombre_archivo: str = "consultas.jsonl") -> Path:
    config.CARPETA_LOGS.mkdir(parents=True, exist_ok=True)
    ruta = config.CARPETA_LOGS / nombre_archivo
    with ruta.open("a", encoding="utf-8") as archivo:
        archivo.write(json.dumps(registro, ensure_ascii=False, default=str) + "\n")
    return ruta


def registrar_consulta(
    pregunta: str, resultado: dict
) -> None:
    metricas = resultado["metricas"]
    tokens = metricas.get("tokens") or {}
    registro = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "pregunta": pregunta,
        "fuentes": resultado["fuentes"],
        "tiempo_ms": metricas["tiempo_ms"],
        "tiempo_total_ms": metricas["tiempo_total_ms"],
        "tokens_entrada": tokens.get("entrada"),
        "tokens_salida": tokens.get("salida"),
        "costo_estimado_usd": metricas["costo_estimado_usd"],
        "k": metricas["k"],
        "chunks_descartados": metricas["chunks_descartados"],
        "version_prompt": metricas["version_prompt"],
    }
    try:
        guardar_jsonl(registro)
    except OSError:
        logger.exception("No se pudo guardar el registro de la consulta RAG.")
