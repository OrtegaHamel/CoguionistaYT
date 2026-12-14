import logging
from typing import Annotated

from fastapi import Depends, FastAPI

from api.errores import registrar
from api.esquemas import Consulta, Respuesta
from src import config
from src.rag_cadena import ServicioRAG, obtener_servicio_rag

logging.basicConfig(level=logging.INFO)

app = FastAPI(
    title="Copiloto de YouTube",
    version="1.0.0",
    description="Asistente RAG para planificar guiones, títulos, SEO y retención.",
)
registrar(app)


@app.get("/", tags=["sistema"], summary="Bienvenida")
def bienvenida():
    return {
        "respuesta": "Bienvenido al Copiloto de YouTube. Consulta /docs para ver la API."
    }


@app.get("/salud", tags=["sistema"], summary="Verifica que la API responda")
def salud():
    return {
        "estado": "OK",
        "modelo_chat": config.MODELO_CHAT,
        "modelo_embedding": config.MODELO_EMBEDDINGS,
    }


def obtener_rag() -> ServicioRAG:
    return obtener_servicio_rag()


@app.post(
    "/consulta",
    tags=["copiloto"],
    summary="Consulta el conocimiento del Copiloto de YouTube",
    response_model=Respuesta,
)
def consulta(
    datos: Consulta,
    rag: Annotated[ServicioRAG, Depends(obtener_rag)],
):
    return rag.consultar(datos.pregunta, k=datos.k)
