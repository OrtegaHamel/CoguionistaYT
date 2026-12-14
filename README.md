# Copiloto de YouTube

Asistente en español para apoyar a creadores con títulos, guiones, SEO y
retención de audiencia. Recupera información del corpus local y genera respuestas
con citas a los documentos fuente. La estructura sigue el patrón modular del
proyecto `brujula-viajes`: configuración, cliente Gemini, indexador RAG, servicio,
utilidades y API FastAPI.

## Requisitos

- Python 3.10 o superior.
- Una clave de Gemini para indexar el corpus y generar respuestas.

## Instalación en Windows

Desde la raíz del proyecto:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Edita `.env` y reemplaza `GEMINI_API_KEY` por tu clave. No compartas ni subas
ese archivo; `.env` está excluido de Git.

## Indexar el corpus

El corpus está en `docs/corpus/`. Crea el índice local de Chroma con:

```powershell
.\.venv\Scripts\python.exe -m src.rag_indexer
```

La indexación llama al servicio de embeddings de Gemini y guarda el índice en
`data/vectorstore_youtube/`, que no se versiona. Para inspeccionarlo:

```powershell
.\.venv\Scripts\python.exe -m src.rag_indexer --inspeccionar
```

## Iniciar la API

```powershell
.\.venv\Scripts\python.exe -m uvicorn api.main:app --reload
```

La documentación interactiva queda disponible en `http://127.0.0.1:8000/docs`.
`GET /salud` muestra el estado y los modelos configurados. `POST /consulta`
acepta:

```json
{
  "pregunta": "¿Cómo puedo mejorar el gancho inicial de mi video?",
  "k": 4
}
```

La respuesta contiene el texto generado, las fuentes, las citas y métricas de
latencia y tokens. El costo estimado se incluye solo si se configuran las tarifas
opcionales en `.env`. Las métricas se guardan en `logs/registro_rag.jsonl` sin
almacenar el texto de las preguntas ni las respuestas.

## Pruebas

```powershell
.\.venv\Scripts\python.exe -m pytest
```

Las pruebas usan modelos y recuperadores simulados; no requieren una clave ni
realizan llamadas facturables a Gemini.
