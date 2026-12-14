from typing import Any, Iterable


def extraer_texto(contenido: Any) -> str:
    if contenido is None:
        return ""
    if isinstance(contenido, str):
        return contenido.strip()
    if isinstance(contenido, list):
        partes = []
        for bloque in contenido:
            if isinstance(bloque, str):
                partes.append(bloque)
            elif isinstance(bloque, dict) and bloque.get("type", "text") == "text":
                texto = bloque.get("text")
                if isinstance(texto, str):
                    partes.append(texto)
        return "".join(partes).strip()
    return str(contenido).strip()


def recortar(texto: str, maximo: int = 300) -> str:
    texto = " ".join(texto.split())
    if len(texto) <= maximo:
        return texto
    return texto[: maximo - 1] + "..."


def formatear_contexto(chunks_recuperados: Iterable[Any]) -> tuple[str, list[dict]]:
    lineas, citas = [], []
    for numero, documento in enumerate(chunks_recuperados, start=1):
        fuente = (documento.metadata or {}).get("fuente", "desconocida")
        texto = documento.page_content.strip()
        lineas.append(f"[{numero}] ({fuente}) {texto}")
        citas.append(
            {"numero": numero, "fuente": fuente, "fragmento": recortar(texto)}
        )
    return "\n\n".join(lineas), citas


def fuentes_unicas(citas: Iterable[dict]) -> list[str]:
    fuentes = []
    for cita in citas:
        fuente = cita.get("fuente", "desconocida")
        if fuente not in fuentes:
            fuentes.append(fuente)
    return fuentes
