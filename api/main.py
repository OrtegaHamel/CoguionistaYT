import logging
from typing import Annotated

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.errores import registrar
from api.esquemas import Consulta, Respuesta
from src import config
from src.rag_cadena import ServicioRAG, obtener_servicio_rag

logging.basicConfig(level=logging.INFO)

app = FastAPI(
    title="Coguionista de YouTube",
    version="1.0.0",
    description="Asistente RAG para planificar guiones, títulos, SEO y retención.",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=config.ORIGENES_FRONTEND,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)
registrar(app)


@app.get("/", tags=["sistema"], summary="Bienvenida")
def bienvenida():
    return {
        "respuesta": "Bienvenido al Coguionista de YouTube. Consulta /docs para ver la API."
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
    tags=["coguionista"],
    summary="Consulta el conocimiento del Coguionista de YouTube",
    response_model=Respuesta,
)
def consulta(
    datos: Consulta,
    rag: Annotated[ServicioRAG, Depends(obtener_rag)],
):
    historial = [
        (turno.pregunta, turno.respuesta) for turno in datos.historial
    ]
    return rag.consultar(
        datos.pregunta,
        k=datos.k,
        historial=historial,
        resumen=datos.resumen,
    )
