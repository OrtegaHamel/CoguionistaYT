import logging

from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from src.config import ConfiguracionError
from src.prevencion_prompt_inyection import (
    ConsultaFueraDeAlcanceError,
    IntentoDeInyeccionError,
)
from src.rag_indexer import VectorStoreVacio

logger = logging.getLogger("coguionista.api")
CODIGOS_HTTP = {404: "no_encontrado", 405: "metodo_no_permitido"}


def error(estado: int, codigo: str, mensaje: str, **extra) -> JSONResponse:
    return JSONResponse(
        status_code=estado,
        content={"codigo": codigo, "mensaje": mensaje, **extra},
    )


async def error_http(request, exc: StarletteHTTPException):
    codigo = CODIGOS_HTTP.get(exc.status_code, f"http_{exc.status_code}")
    return error(exc.status_code, codigo, str(exc.detail))


async def entrada_invalida(request, exc: RequestValidationError):
    campos = []
    for detalle in exc.errors():
        partes = [parte for parte in detalle["loc"][1:] if isinstance(parte, str)]
        campos.append(
            {
                "campo": ".".join(partes) or "cuerpo",
                "problema": detalle["msg"],
            }
        )
    return error(
        422,
        "entrada_invalida",
        "La petición no cumple el formato esperado.",
        campos=campos,
    )


async def consulta_bloqueada(request, exc: IntentoDeInyeccionError):
    logger.warning("Consulta bloqueada por posible prompt injection.")
    return error(400, "consulta_bloqueada", str(exc))


async def consulta_fuera_de_alcance(request, exc: ConsultaFueraDeAlcanceError):
    logger.info("Consulta fuera de alcance bloqueada.")
    return error(400, "consulta_fuera_de_alcance", str(exc))


async def servicio_no_disponible(request, exc: Exception):
    codigo = (
        "indice_no_disponible"
        if isinstance(exc, VectorStoreVacio)
        else "configuracion_incompleta"
    )
    logger.error("Servicio no disponible: %s", exc)
    return error(503, codigo, str(exc))


async def error_interno(request, exc: Exception):
    logger.exception("Error interno en %s %s", request.method, request.url.path)
    return error(
        500,
        "error_interno",
        "Ocurrió un error inesperado. Revisa los registros del servicio.",
    )


def registrar(app) -> None:
    app.add_exception_handler(StarletteHTTPException, error_http)
    app.add_exception_handler(RequestValidationError, entrada_invalida)
    app.add_exception_handler(IntentoDeInyeccionError, consulta_bloqueada)
    app.add_exception_handler(
        ConsultaFueraDeAlcanceError, consulta_fuera_de_alcance
    )
    app.add_exception_handler(VectorStoreVacio, servicio_no_disponible)
    app.add_exception_handler(ConfiguracionError, servicio_no_disponible)
    app.add_exception_handler(Exception, error_interno)
