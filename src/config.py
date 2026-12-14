import os
from pathlib import Path

from dotenv import load_dotenv


class ConfiguracionError(RuntimeError):
    """Se lanza cuando falta una variable necesaria para conectar con Gemini."""


RAIZ_PROYECTO = Path(__file__).resolve().parent.parent
load_dotenv(RAIZ_PROYECTO / ".env")

CARPETA_CORPUS = Path(os.getenv("CARPETA_CORPUS", RAIZ_PROYECTO / "docs" / "corpus"))
CARPETA_VECTORSTORE = Path(
    os.getenv("CARPETA_VECTORSTORE", RAIZ_PROYECTO / "data" / "vectorstore_youtube")
)
CARPETA_LOGS = Path(os.getenv("CARPETA_LOGS", RAIZ_PROYECTO / "logs"))

MODELO_CHAT = os.getenv("RAG_CHAT_MODEL", "gemini-2.5-flash")
MODELO_EMBEDDINGS = os.getenv(
    "GEMINI_EMBEDDING_MODEL", "models/gemini-embedding-001"
)
CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", "700"))
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "100"))
K_POR_DEFECTO = int(os.getenv("K_POR_DEFECTO", "4"))
K_MAXIMO = 8
TIPO_BUSQUEDA = os.getenv("TIPO_BUSQUEDA", "similarity")
CORS_ORIGINS = os.getenv(
    "CORS_ORIGINS",
    "http://localhost:5173,http://127.0.0.1:5173",
)
ORIGENES_FRONTEND = [
    origen.strip() for origen in CORS_ORIGINS.split(",") if origen.strip()
]

TARIFA_ENTRADA_X1M = float(os.getenv("GEMINI_INPUT_USD_PER_1M") or "0.30")
TARIFA_SALIDA_X1M = float(os.getenv("GEMINI_OUTPUT_USD_PER_1M") or "2.50")


def verificar_api_key() -> None:
    if not (os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY")):
        raise ConfiguracionError(
            "Configura GOOGLE_API_KEY o GEMINI_API_KEY en el archivo .env."
        )
