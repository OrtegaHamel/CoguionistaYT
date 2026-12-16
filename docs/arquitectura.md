# Arquitectura y decisiones técnicas

## Alcance

El Coguionista responde preguntas sobre creación de contenido para YouTube a
partir del corpus versionado en `docs/corpus/`. La respuesta se genera con Gemini,
se apoya en fragmentos recuperados de Chroma e incluye citas a sus archivos fuente.

## Patrones implementados para R3

El proyecto implementa **dos de los tres patrones** del requisito:

- **Cadena paso a paso:** `ServicioRAG.consultar` orquesta explícitamente
  validación, recuperación, construcción del prompt, generación y formato de la
  respuesta. No usa el operador LCEL `|`; las etapas se llaman directamente para
  poder validar y medir cada una.
- **RAG:** `rag_indexer.py` convierte documentos del corpus en fragmentos y los
  persiste en Chroma. Durante una consulta, el retriever recupera los fragmentos
  relevantes y estos se incorporan al prompt como contexto citado.
- **Agente:** no se implementa. La tarea actual no requiere que un modelo elija
  entre herramientas ni ejecute acciones autónomas; una cadena controlada reduce
  la variabilidad y facilita probar cada etapa.

## Diagrama de arquitectura

```mermaid
flowchart LR
    U[Cliente] --> FE[Interfaz React<br/>frontend/src]
    FE --> API[FastAPI<br/>api/main.py]
    API --> S[ServicioRAG<br/>src/rag_cadena.py]
    S --> SEC[Validación de pregunta<br/>prevención de inyección]
    SEC --> RET[Retriever de Chroma]
    RET --> FIL[Filtro de documentos<br/>sospechosos]
    FIL --> P[ChatPromptTemplate<br/>system + human]
    P --> LLM[ChatGoogleGenerativeAI]
    LLM --> OUT[Respuesta + citas + métricas]
    OUT --> API

    CORPUS[docs/corpus/*.txt] --> IDX[Indexador<br/>src/rag_indexer.py]
    IDX --> EMB[Gemini Embeddings]
    EMB --> CHROMA[(Chroma persistente<br/>data/vectorstore_youtube)]
    CHROMA --> RET
```

## Flujo de una consulta

```mermaid
flowchart TD
    A[POST /consulta + resumen e historial opcionales] --> B[Validar entrada y limitar historial]
    B --> C[Detectar patrones de prompt injection]
    C -->|Sospechosa| X[Responder 400 sin buscar ni llamar al LLM]
    C -->|Aceptada| D[Validar código y detectar contexto previo de YouTube]
    D -->|Código o sin ámbito ni contexto previo| Y[Responder 400 sin buscar ni llamar al LLM]
    D -->|Dentro del ámbito o con contexto previo| E[Recuperar k fragmentos con resumen y preguntas previas]
    E --> F[Descartar fragmentos sospechosos]
    F --> G{¿Quedan fragmentos confiables?}
    G -->|No| H[Responder sin información suficiente]
    G -->|Sí| I[Formatear contexto, resumen, historial y citas]
    I --> J[Construir mensajes system y human]
    J --> K[Invocar Gemini]
    K --> L[Devolver respuesta, fuentes, citas y métricas]
    H --> L
```

## Decisiones principales

### Recuperación aumentada (RAG)

Las recomendaciones sobre títulos, guiones y retención deben poder rastrearse
hasta el material del proyecto. Por eso se recuperan fragmentos antes de llamar
al modelo y se devuelven sus fuentes. Si no queda contexto confiable, el servicio
responde sin invocar Gemini en lugar de presentar una respuesta como respaldada
por el corpus.

### Cadena explícita en lugar de un agente

El flujo tiene un orden conocido y no necesita que el modelo seleccione
herramientas. La orquestación explícita en `ServicioRAG.consultar` mantiene los
controles de seguridad antes de la llamada, permite omitir la generación cuando
no hay contexto y mide por separado búsqueda, armado del prompt y generación.

### Gemini y LangChain

`src/llm.py` centraliza el modelo de chat y los embeddings. Se usa
`ChatGoogleGenerativeAI` para generar la respuesta y `GoogleGenerativeAIEmbeddings`
para la búsqueda semántica. `ChatPromptTemplate` separa las instrucciones estables
del sistema de la pregunta y el contexto variables del mensaje humano. Los modelos
se pueden cambiar mediante las variables de entorno documentadas en
`.env.example`.

### Tamaño de fragmento y cantidad recuperada

Los valores iniciales son `CHUNK_SIZE=700` caracteres y
`CHUNK_OVERLAP=100` caracteres. El solapamiento conserva contexto entre
fragmentos consecutivos; el tamaño limita cuánto contenido se incorpora por
fragmento. Son valores de partida configurables, no una afirmación de que sean
óptimos para cualquier corpus.

`K_POR_DEFECTO=4` limita la cantidad de fragmentos enviados al prompt. La API
permite ajustar `k` entre 1 y 8: un valor mayor puede aportar más contexto, pero
también aumenta el tamaño del prompt y el costo de generación.

### Persistencia e idempotencia del índice

El índice se guarda en `data/vectorstore_youtube/`, fuera del control de versiones.
Cada fragmento recibe un ID SHA-256 determinista basado en su fuente y contenido;
al volver a indexar, solo se agregan los IDs que todavía no existen. Esto evita
duplicar fragmentos sin borrar entradas persistidas.

Para probar la recuperación sin generar una respuesta de chat y mostrar los
fragmentos completos, ejecuta desde la raíz:

```powershell
python -m src.rag_indexer --buscar "¿Qué hace un buen título para YouTube?" --k 3
```

El comando calcula el embedding de la pregunta con Gemini y consulta Chroma; por
eso puede consumir cuota de embeddings, aunque no invoca el modelo de chat.

La interfaz React envía preguntas a `POST /consulta`. El backend acepta los
orígenes locales `http://localhost:5173` y `http://127.0.0.1:5173` mediante CORS;
la lista se configura con `CORS_ORIGINS`.

### Ejecución con Docker Compose

```mermaid
flowchart LR
    B[Navegador] -->|:8080| N[Nginx<br/>contenedor frontend]
    N -->|/api/*| API[FastAPI<br/>contenedor api :8000]
    API --> CHROMA[(data/vectorstore_youtube<br/>montado desde el host)]
    API --> LOGS[(logs/<br/>montado desde el host)]
    API --> GEMINI[Gemini API]
```

Compose construye imágenes separadas para FastAPI y React. Nginx sirve los
archivos estáticos y reenvía `/api/` al servicio `api` dentro de la red privada
de Compose; así el navegador usa el mismo origen y no necesita conocer la
dirección interna del contenedor. `VITE_API_URL=/api` se define solo durante la
compilación de la imagen frontend. La clave de Gemini se inyecta desde `.env`
únicamente en el contenedor API. El índice Chroma y `logs/` se montan desde el
equipo anfitrión para conservar los datos entre reinicios.

## Observabilidad

Cada consulta procesada agrega una línea JSON en `logs/consultas.jsonl` con
timestamp UTC, pregunta, latencia por etapa, tokens de entrada y salida, costo
estimado de generación, fuentes y versión del prompt. No se guarda el texto de la
respuesta. La pregunta sí queda en el registro local, así que no debe contener
secretos ni datos sensibles. Los archivos reales de log están excluidos de Git.

Las tarifas base de referencia son USD 0.30 por millón de tokens de entrada y
USD 2.50 por millón de salida; se pueden configurar según el modelo y los precios
vigentes. La estimación no incluye el costo de embeddings.

## Seguridad y pruebas

La pregunta se valida antes de la búsqueda: primero se buscan patrones conocidos
de prompt injection, luego se rechazan solicitudes explícitas para generar código
y consultas que no mencionan el dominio de YouTube ni el uso de la aplicación.
Se consideran formatos de contenido los videos, tutoriales, cursos y guiones,
incluso cuando su tema sea programación.
Los documentos recuperados se vuelven a filtrar antes de construir el prompt.
Además, el prompt mantiene separados los roles `system` y `human`, delimita el
contexto y refuerza el ámbito permitido. Estas comprobaciones son heurísticas:
pueden no detectar formulaciones nuevas ni determinar perfectamente la intención.
Una petición de contenido para un video sobre programación sigue estando dentro
del ámbito; generar código fuente no. La interfaz conserva hasta quince intercambios recientes. Al alcanzar ese límite,
el backend resume los seis más antiguos y devuelve el resumen actualizado junto
con la respuesta; la interfaz conserva ese resumen y los diez intercambios más
recientes. Esto permite instrucciones abiertas como «reescribe en otro tono» sin
enumerar cada verbo u objeto editorial. Si el historial o resumen contiene una
pregunta previa dentro del dominio, la solicitud pasa al modelo con el contexto
completo; las instrucciones explícitas de código se bloquean antes de ese punto.
El prompt ordena rechazar cambios explícitos a temas ajenos. El resumen y el historial se limitan,
escapan antes de insertarse en el prompt y se tratan como datos no confiables; no
se persisten ni se incluyen en el registro JSONL. La llamada de resumen usa tokens
adicionales, sumados a las métricas y al costo estimado de la consulta.

Las pruebas de `tests/test_rag.py` usan recuperadores y modelos simulados, por lo
que no consumen la API de Gemini. La integración real se puede validar con el
índice creado y la API local; la llamada real a Gemini puede generar costos.
