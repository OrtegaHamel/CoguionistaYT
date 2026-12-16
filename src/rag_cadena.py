import html
import json
import logging
from functools import lru_cache

from src import config
from src.llm import obtener_modelo_chat
from src.metricas import medir, registrar_consulta, resumir_uso
from src.prevencion_prompt_inyection import (
    filtrar_documentos,
    validar_pregunta,
)
from src.prompts import (
    PROMPT_RAG,
    PROMPT_RESUMEN_CONVERSACION,
    SIN_INFORMACION,
    VERSION_PROMPT_RAG,
)
from src.rag_indexer import cargar_vectorstore
from src.utilidades import extraer_texto, formatear_contexto, fuentes_unicas

logger = logging.getLogger(__name__)

MAX_TURNOS_ANTES_DE_RESUMIR = 15
TURNOS_RECIENTES_TRAS_RESUMEN = 9
MAX_CARACTERES_RESUMEN = 1200


def combinar_uso_modelos(
    *usos: tuple[dict | None, float | None],
) -> tuple[dict | None, float | None]:
    tokens_disponibles = [tokens for tokens, _ in usos if tokens is not None]
    costos_disponibles = [costo for _, costo in usos if costo is not None]
    if not tokens_disponibles and not costos_disponibles:
        return None, None

    tokens = None
    if tokens_disponibles:
        tokens = {
            nombre: sum(uso.get(nombre, 0) for uso in tokens_disponibles)
            for nombre in ("entrada", "salida", "total")
        }
    costo = round(sum(costos_disponibles), 8) if costos_disponibles else None
    return tokens, costo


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

    def consultar(
        self,
        pregunta: str,
        k: int | None = None,
        historial: list[tuple[str, str]] | None = None,
        resumen: str = "",
    ) -> dict:
        cantidad = self.k if k is None else k
        if not 1 <= cantidad <= config.K_MAXIMO:
            raise ValueError(f"k debe estar entre 1 y {config.K_MAXIMO}.")

        turnos_recibidos = (historial or [])[-MAX_TURNOS_ANTES_DE_RESUMIR:]
        tiempos: dict[str, float] = {}
        with medir(tiempos, "seguridad"):
            validar_pregunta(pregunta, turnos_recibidos, resumen)

        resumen_actual = resumen
        resumen_conversacion = None
        uso_resumen = (None, None)
        if len(turnos_recibidos) >= MAX_TURNOS_ANTES_DE_RESUMIR:
            turnos_antiguos = turnos_recibidos[:-TURNOS_RECIENTES_TRAS_RESUMEN]
            turnos = turnos_recibidos[-TURNOS_RECIENTES_TRAS_RESUMEN:]
            turnos_serializados = html.escape(
                json.dumps(
                    [
                        {"pregunta": pregunta_previa, "respuesta": respuesta_previa}
                        for pregunta_previa, respuesta_previa in turnos_antiguos
                    ],
                    ensure_ascii=False,
                )
            )
            with medir(tiempos, "resumen"):
                respuesta_resumen = self.modelo.invoke(
                    PROMPT_RESUMEN_CONVERSACION.invoke(
                        {
                            "resumen_previo": html.escape(resumen_actual),
                            "turnos": turnos_serializados,
                        }
                    )
                )
                resumen_actual = extraer_texto(respuesta_resumen.content).strip()
                if not resumen_actual:
                    raise ValueError("El modelo devolvió un resumen vacío.")
                if len(resumen_actual) > MAX_CARACTERES_RESUMEN:
                    raise ValueError(
                        "El resumen de conversación superó el límite de caracteres."
                    )
                uso_resumen = resumir_uso(
                    getattr(respuesta_resumen, "usage_metadata", None)
                )
            resumen_conversacion = resumen_actual
        else:
            turnos = turnos_recibidos

        with medir(tiempos, "busqueda"):
            retriever = self.vector_store.as_retriever(
                search_type=self.tipo_busqueda,
                search_kwargs={"k": cantidad},
            )
            consulta_busqueda = "\n".join(
                texto
                for texto in (
                    [resumen_actual]
                    + [pregunta_previa for pregunta_previa, _ in turnos]
                    + [pregunta]
                )
                if texto
            )
            recuperados = retriever.invoke(consulta_busqueda)

        with medir(tiempos, "armado_prompt"):
            documentos, descartados = filtrar_documentos(recuperados)
            contexto, citas = formatear_contexto(documentos)
            resumen_prompt = html.escape(resumen_actual)
            historial_prompt = html.escape(
                json.dumps(
                    [
                        {"pregunta": pregunta_previa, "respuesta": respuesta_previa}
                        for pregunta_previa, respuesta_previa in turnos
                    ],
                    ensure_ascii=False,
                )
            )
            mensajes = (
                PROMPT_RAG.invoke(
                    {
                        "resumen": resumen_prompt,
                        "historial": historial_prompt,
                        "contexto": contexto,
                        "pregunta": pregunta,
                    }
                )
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
            uso_respuesta = ({"entrada": 0, "salida": 0, "total": 0}, 0.0)
        else:
            uso_respuesta = resumir_uso(
                getattr(respuesta_modelo, "usage_metadata", None)
            )
        tokens, costo = combinar_uso_modelos(uso_resumen, uso_respuesta)
        resultado = {
            "respuesta": respuesta,
            "fuentes": fuentes_unicas(citas),
            "citas": citas,
            "resumen_conversacion": resumen_conversacion,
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
