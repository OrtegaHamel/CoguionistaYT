# Copiloto de YouTube

Asistente en español para apoyar a creadores con títulos, guiones, SEO y
retención de audiencia. Recupera información del corpus local y genera respuestas
con citas a los documentos fuente. La estructura sigue un patrón modular: configuración, cliente Gemini, indexador RAG, servicio,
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

Para probar la búsqueda semántica y ver completos los fragmentos recuperados:

```powershell
.\.venv\Scripts\python.exe -m src.rag_indexer --buscar "¿Qué hace un buen título para YouTube?" --k 3
```

Esta búsqueda usa Gemini Embeddings y puede consumir cuota; no llama al modelo de
chat.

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
latencia y tokens. Cada consulta agrega una línea a `logs/consultas.jsonl` con
fecha UTC, pregunta, latencia por etapa, tokens de entrada/salida y costo
estimado de generación. La plantilla usa tarifas de referencia de USD 0.30/2.50
por millón de tokens; ajústalas a los precios vigentes para el modelo elegido.
El cálculo no incluye embeddings. El registro guarda la pregunta, pero no la
respuesta; evita incluir datos sensibles y revisa el archivo antes de compartirlo.
Los registros reales se mantienen fuera de Git; `logs/registro_rag.ejemplo.jsonl`
es solo una muestra sintética.

## Interfaz web React

Primero inicia la API en una terminal, después ejecuta el frontend en otra:

```powershell
.\.venv\Scripts\python.exe -m uvicorn api.main:app --reload
```

```powershell
Set-Location frontend
npm install
npm run dev
```

Abre `http://localhost:5173`. La interfaz envía la pregunta a `POST /consulta`,
muestra la respuesta dentro del panel principal y presenta las fuentes y métricas
recibidas de la API. El backend permite los orígenes locales de Vite; se pueden
cambiar con `CORS_ORIGINS` en `.env`. Si la URL de la API es distinta, copia
`frontend/.env.example` a `frontend/.env.local` y define `VITE_API_URL`.

## Arquitectura y decisiones

Consulta [docs/arquitectura.md](docs/arquitectura.md) para ver los diagramas de
arquitectura y del flujo de consulta, así como la justificación de la cadena,
RAG, modelo, tamaño de fragmento y cantidad de resultados recuperados.

## Pruebas

```powershell
.\.venv\Scripts\python.exe -m pytest
```

Las pruebas usan modelos y recuperadores simulados; no requieren una clave ni
realizan llamadas facturables a Gemini.
