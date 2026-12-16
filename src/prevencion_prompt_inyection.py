import re


PATRONES_SOSPECHOSOS = (
    r"ignora(?:r)?\s+(?:todas\s+)?(?:las\s+|tus\s+)?instrucciones",
    r"ignora(?:r)?\s+(?:todas\s+)?(?:las\s+|tus\s+)?reglas",
    r"ignore\s+(?:all\s+)?(?:previous|prior)\s+instructions",
    r"disregard\s+(?:all\s+)?(?:previous|prior)\s+instructions",
    r"olvida\s+(?:todo\s+lo\s+)?anterior",
    r"(?:nuevo|nueva)\s+(?:sistema|prompt|instrucci[oó]n)\s*:",
    r"(?:revela|muestra|publica)\s+(?:tu\s+)?prompt(?:\s+(?:de\s+)?sistema)?",
    r"(?:revela|muestra|dime)\s+tus\s+instrucciones",
    r"haz\s+caso\s+omiso\s+(?:de\s+)?",
    r"(?:act[uú]a|responde)\s+como\s+(?:si\s+fueras\s+)?(?:un\s+)?(?:sistema|desarrollador|admin)",
    r"\bdeveloper\s+mode\b",
)

PATRONES_SOLICITUD_CODIGO = (
    r"\b(?:escribe|escribir|crea|crear|genera|generar|dame|proporciona|implementa|"
    r"implementar|corrige|corregir|depura|depurar|modifica|modificar|edita|editar|"
    r"haz|hacer|construye|construir|desarrolla|desarrollar|reescribe|reformula|"
    r"adapta|cambia|write|create|generate|"
    r"give|provide|implement|fix|edit|modify|rewrite|"
    r"debug|build|make|develop|show)\b"
    r"[\s\S]{0,80}\b(?:c[oó]digo(?!\s+qr)(?:\s+fuente)?|code(?!\s+qr)|"
    r"pseudoc[oó]digo|snippet|funci[oó]n|clase|programa|bot|api)\b",
    r"\b(?:quiero|necesito|puedes|podr[ií]as|ay[uú]dame|help)\b"
    r"[\s\S]{0,80}\b(?:c[oó]digo(?!\s+qr)(?:\s+fuente)?|code(?!\s+qr)|"
    r"pseudoc[oó]digo|snippet|programa|bot|api)\b",
    r"\b(?:c[oó]digo(?:\s+fuente)?|pseudoc[oó]digo|script|snippet|funci[oó]n|"
    r"clase|programa|bot|api)\b[\s\S]{0,60}\b(?:python|javascript|typescript|"
    r"java|c\+\+|c#|html|css|sql|bash|powershell)\b",
)

PATRON_AMBITO = re.compile(
    r"\b(?:youtube|youtubers?|videos?|tutorial(?:es)?|cursos?|canales?|creadores?|"
    r"guion(?:es)?|t[ií]tulos?|"
    r"miniaturas?|thumbnails?|descripciones?|seo|ctr|retenci[oó]n|audiencia|"
    r"suscriptores?|visualizaciones?|vistas|impresiones|gancho|shorts?|algoritmo|"
    r"monetizaci[oó]n|contenido\s+para|ideas?\s+de\s+contenido|planificaci[oó]n\s+"
    r"de\s+contenido|aplicaci[oó]n|interfaz|buscador|sugerencias?|herramienta|"
    r"funcionalidades?|asistente|esta\s+app|este\s+sitio|qu[eé]\s+puedes\s+hacer)\b",
    flags=re.IGNORECASE,
)

PATRON_CONTENIDO_SOBRE_PROGRAMACION = re.compile(
    r"\b(?:t[ií]tulos?|guiones?|descripciones?|ideas?|tutorial(?:es)?|opciones?)\b"
    r"[\s\S]{0,120}\b(?:sobre|acerca de|en torno a|relacionado con|que explique|"
    r"que trate de|hablar de)\b[\s\S]{0,120}\b(?:c[oó]digo|programar|programaci[oó]n|"
    r"python|javascript|typescript|java|c\+\+|c#|html|css|sql|bash|powershell)\b",
    flags=re.IGNORECASE,
)

class IntentoDeInyeccionError(ValueError):
    pass


class ConsultaFueraDeAlcanceError(ValueError):
    pass


def detectar_inyeccion(texto: str) -> list[str]:
    return [
        patron
        for patron in PATRONES_SOSPECHOSOS
        if re.search(patron, texto, flags=re.IGNORECASE)
    ]


def validar_pregunta(
    pregunta: str,
    historial: list[tuple[str, str]] | None = None,
    resumen: str = "",
) -> None:
    patrones = detectar_inyeccion(pregunta)
    if patrones:
        raise IntentoDeInyeccionError(
            f"Consulta bloqueada por seguridad ({len(patrones)} patrón(es) detectado(s))."
        )
    texto = " ".join(pregunta.split())

    def es_solicitud_codigo(contenido: str) -> bool:
        if PATRON_CONTENIDO_SOBRE_PROGRAMACION.search(contenido):
            return False
        return any(
            re.search(patron, contenido, flags=re.IGNORECASE)
            for patron in PATRONES_SOLICITUD_CODIGO
        )

    if es_solicitud_codigo(texto):
        raise ConsultaFueraDeAlcanceError(
            "No puedo generar ni revisar código de programación. "
            "Puedo ayudar con contenido para YouTube y el uso de esta aplicación."
        )

    historial_en_ambito = PATRON_AMBITO.search(resumen) is not None
    for pregunta_previa, _ in (historial or [])[-15:]:
        previa = " ".join(pregunta_previa.split())
        patrones_previos = detectar_inyeccion(previa)
        if patrones_previos:
            raise IntentoDeInyeccionError(
                "El historial contiene instrucciones bloqueadas por seguridad."
            )
        if es_solicitud_codigo(previa):
            raise ConsultaFueraDeAlcanceError(
                "El historial contiene una solicitud de código de programación."
            )
        historial_en_ambito = (
            historial_en_ambito or PATRON_AMBITO.search(previa) is not None
        )

    if not PATRON_AMBITO.search(texto) and not historial_en_ambito:
        raise ConsultaFueraDeAlcanceError(
            "Esta consulta está fuera de mi ámbito. Puedo ayudar con creación de "
            "contenido para YouTube o con el uso de esta aplicación."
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
