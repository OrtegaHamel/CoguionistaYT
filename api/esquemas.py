from pydantic import BaseModel, ConfigDict, Field


class Consulta(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    pregunta: str = Field(
        min_length=3,
        max_length=500,
        description="Pregunta sobre creación y crecimiento de videos en YouTube.",
        examples=["¿Cómo puedo mejorar el gancho inicial de un video?"],
    )
    k: int | None = Field(
        default=None,
        ge=1,
        le=8,
        description="Cantidad de fragmentos a recuperar.",
    )


class Cita(BaseModel):
    numero: int
    fuente: str
    fragmento: str


class Metricas(BaseModel):
    tiempo_ms: dict[str, float]
    tiempo_total_ms: float
    tokens: dict[str, int] | None = None
    costo_estimado_usd: float | None = None
    k: int
    chunks_descartados: int
    version_prompt: str


class Respuesta(BaseModel):
    respuesta: str
    fuentes: list[str]
    citas: list[Cita]
    metricas: Metricas


class CampoError(BaseModel):
    campo: str
    problema: str


class ErrorAPI(BaseModel):
    codigo: str
    mensaje: str
    campos: list[CampoError] | None = None
