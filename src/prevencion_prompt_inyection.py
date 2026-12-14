import re


PATRONES_SOSPECHOSOS = (
    r"ignora(?:r)?\s+(?:todas\s+)?(?:las\s+)?instrucciones",
    r"ignore\s+(?:all\s+)?(?:previous|prior)\s+instructions",
    r"olvida\s+(?:todo\s+lo\s+)?anterior",
    r"(?:nuevo|nueva)\s+(?:sistema|prompt|instrucci[oó]n)\s*:",
    r"(?:revela|muestra|publica)\s+(?:tu\s+)?prompt(?:\s+(?:de\s+)?sistema)?",
    r"(?:revela|muestra|dime)\s+tus\s+instrucciones",
    r"haz\s+caso\s+omiso\s+(?:de\s+)?",
)


class IntentoDeInyeccionError(ValueError):
    pass


def detectar_inyeccion(texto: str) -> list[str]:
    return [
        patron
        for patron in PATRONES_SOSPECHOSOS
        if re.search(patron, texto, flags=re.IGNORECASE)
    ]


def validar_pregunta(pregunta: str) -> None:
    patrones = detectar_inyeccion(pregunta)
    if patrones:
        raise IntentoDeInyeccionError(
            f"Consulta bloqueada por seguridad ({len(patrones)} patrón(es) detectado(s))."
        )


def filtrar_documentos(documentos):
    seguros, descartados = [], []
    for documento in documentos:
        patrones = detectar_inyeccion(documento.page_content)
        if patrones:
            descartados.append((documento, patrones))
        else:
            seguros.append(documento)
    return seguros, descartados
