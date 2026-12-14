import logging
from functools import lru_cache

from src import config
from src.llm import obtener_modelo_chat
from src.metricas import medir, registrar_consulta, resumir_uso
from src.prevencion_prompt_inyection import (
    filtrar_documentos,
    validar_pregunta,
)
from src.prompts import PROMPT_RAG, SIN_INFORMACION, VERSION_PROMPT_RAG
from src.rag_indexer import cargar_vectorstore
from src.utilidades import extraer_texto, formatear_contexto, fuentes_unicas

logger = logging.getLogger(__name__)


class ServicioRAG:
    def __init__(
        self,
        vector_store,
        modelo,
        k: int = config.K_POR_DEFECTO,
        tipo_busqueda: str = config.TIPO_BUSQUEDA,
        registrar: bool = True,
    ) -> None:
        self.vector_store = vector_store
        self.modelo = modelo
        self.k = k
        self.tipo_busqueda = tipo_busqueda
        self.registrar = registrar

    def consultar(self, pregunta: str, k: int | None = None) -> dict:
        cantidad = self.k if k is None else k
        if not 1 <= cantidad <= config.K_MAXIMO:
            raise ValueError(f"k debe estar entre 1 y {config.K_MAXIMO}.")

        tiempos: dict[str, float] = {}
        with medir(tiempos, "seguridad"):
            validar_pregunta(pregunta)

        with medir(tiempos, "busqueda"):
            retriever = self.vector_store.as_retriever(
                search_type=self.tipo_busqueda,
                search_kwargs={"k": cantidad},
            )
            recuperados = retriever.invoke(pregunta)

        with medir(tiempos, "armado_prompt"):
            documentos, descartados = filtrar_documentos(recuperados)
            contexto, citas = formatear_contexto(documentos)
            mensajes = (
                PROMPT_RAG.invoke({"contexto": contexto, "pregunta": pregunta})
                if documentos
                else None
            )

        respuesta_modelo = None
        with medir(tiempos, "generacion"):
            if mensajes is not None:
                respuesta_modelo = self.modelo.invoke(mensajes)

        respuesta = (
            extraer_texto(respuesta_modelo.content)
            if respuesta_modelo is not None
            else SIN_INFORMACION
        )
        if respuesta_modelo is None:
            tokens, costo = {"entrada": 0, "salida": 0, "total": 0}, 0.0
        else:
            tokens, costo = resumir_uso(
                getattr(respuesta_modelo, "usage_metadata", None)
            )
        resultado = {
            "respuesta": respuesta,
            "fuentes": fuentes_unicas(citas),
            "citas": citas,
            "metricas": {
                "tiempo_ms": {etapa: round(segundos * 1000, 2) for etapa, segundos in tiempos.items()},
                "tiempo_total_ms": round(sum(tiempos.values()) * 1000, 2),
                "tokens": tokens,
                "costo_estimado_usd": costo,
                "k": cantidad,
                "chunks_descartados": len(descartados),
                "version_prompt": VERSION_PROMPT_RAG,
            },
        }
        if self.registrar:
            registrar_consulta(pregunta, resultado)
        return resultado

    def invoke(self, pregunta: str) -> tuple[str, list[str]]:
        resultado = self.consultar(pregunta)
        return resultado["respuesta"], resultado["fuentes"]


@lru_cache(maxsize=1)
def obtener_servicio_rag() -> ServicioRAG:
    return ServicioRAG(
        vector_store=cargar_vectorstore(),
        modelo=obtener_modelo_chat(),
    )
