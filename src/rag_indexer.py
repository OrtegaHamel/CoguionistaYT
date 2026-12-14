import argparse
import hashlib
from pathlib import Path

from langchain_chroma import Chroma
from langchain_core.documents import Document
from langchain_text_splitters import RecursiveCharacterTextSplitter

from src import config
from src.llm import obtener_embeddings


class VectorStoreVacio(RuntimeError):
    pass


def cargar_documentos(carpeta: Path = config.CARPETA_CORPUS) -> list[Document]:
    if not carpeta.is_dir():
        raise FileNotFoundError(f"No existe la carpeta del corpus: {carpeta}")

    documentos = []
    for ruta in sorted(carpeta.glob("*.txt")):
        contenido = ruta.read_text(encoding="utf-8").strip()
        if contenido:
            documentos.append(
                Document(page_content=contenido, metadata={"fuente": ruta.name})
            )
    if not documentos:
        raise VectorStoreVacio(f"No hay archivos .txt con contenido en {carpeta}.")
    return documentos


def dividir_documentos(
    documentos: list[Document],
    chunk_size: int = config.CHUNK_SIZE,
    chunk_overlap: int = config.CHUNK_OVERLAP,
) -> list[Document]:
    if chunk_size <= 0 or chunk_overlap < 0 or chunk_overlap >= chunk_size:
        raise ValueError("chunk_size debe ser positivo y chunk_overlap menor que este.")
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size, chunk_overlap=chunk_overlap
    )
    chunks = splitter.split_documents(documentos)
    vacios = [indice for indice, chunk in enumerate(chunks) if not chunk.page_content.strip()]
    if vacios:
        raise ValueError(f"Se generaron fragmentos vacíos en las posiciones {vacios}.")
    return chunks


def generar_id(chunk: Document) -> str:
    fuente = (chunk.metadata or {}).get("fuente", "desconocida")
    contenido = f"{fuente}|{chunk.page_content}".encode("utf-8")
    return f"{hashlib.sha256(contenido).hexdigest()}"


def indexar_corpus(
    documentos: list[Document],
    persist_directory: Path = config.CARPETA_VECTORSTORE,
) -> Chroma:
    chunks = dividir_documentos(documentos)
    chunks_por_id = {generar_id(chunk): chunk for chunk in chunks}

    persist_directory.mkdir(parents=True, exist_ok=True)
    vector_store = Chroma(
        persist_directory=str(persist_directory),
        embedding_function=obtener_embeddings(),
    )
    ids_guardados = set(vector_store.get().get("ids", []))
    ids_nuevos = [chunk_id for chunk_id in chunks_por_id if chunk_id not in ids_guardados]
    if ids_nuevos:
        vector_store.add_documents(
            documents=[chunks_por_id[chunk_id] for chunk_id in ids_nuevos],
            ids=ids_nuevos,
        )
    return vector_store


def cargar_vectorstore(
    persist_directory: Path = config.CARPETA_VECTORSTORE,
) -> Chroma:
    if not persist_directory.is_dir():
        raise VectorStoreVacio(
            f"No existe el índice en {persist_directory}. "
            "Ejecuta primero: python -m src.rag_indexer"
        )
    vector_store = Chroma(
        persist_directory=str(persist_directory),
        embedding_function=obtener_embeddings(),
    )
    if not vector_store.get().get("ids"):
        raise VectorStoreVacio(
            f"El índice está vacío en {persist_directory}. "
            "Ejecuta primero: python -m src.rag_indexer"
        )
    return vector_store


def buscar_similares(
    vector_store: Chroma,
    pregunta: str,
    k: int = config.K_POR_DEFECTO,
) -> list[Document]:
    if not pregunta.strip():
        raise ValueError("La pregunta de búsqueda no puede estar vacía.")
    if not 1 <= k <= config.K_MAXIMO:
        raise ValueError(f"k debe estar entre 1 y {config.K_MAXIMO}.")

    retriever = vector_store.as_retriever(
        search_type=config.TIPO_BUSQUEDA,
        search_kwargs={"k": k},
    )
    return retriever.invoke(pregunta)


def mostrar_resultados_busqueda(resultados: list[Document]) -> None:
    if not resultados:
        print("No se encontraron fragmentos para esa búsqueda.")
        return

    print(f"-- FRAGMENTOS RECUPERADOS ({len(resultados)}) --")
    for numero, documento in enumerate(resultados, start=1):
        fuente = (documento.metadata or {}).get("fuente", "desconocida")
        print(f"\n[{numero}] Fuente: {fuente}\n{documento.page_content}")


def inspeccionar_chunks(vector_store: Chroma) -> None:
    datos = vector_store.get()
    print(f"-- FRAGMENTOS INDEXADOS ({len(datos['ids'])}) --")
    for numero, (chunk_id, texto, metadata) in enumerate(
        zip(datos["ids"], datos["documents"], datos["metadatas"]), start=1
    ):
        print(f"[{numero}] {chunk_id} | {metadata} | {' '.join(texto.split())[:120]}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Indexa e inspecciona el corpus de YouTube en Chroma."
    )
    acciones = parser.add_mutually_exclusive_group()
    acciones.add_argument("--inspeccionar", action="store_true")
    acciones.add_argument(
        "--buscar",
        metavar="PREGUNTA",
        help="Busca en el índice y muestra los fragmentos recuperados.",
    )
    parser.add_argument("--k", type=int, default=config.K_POR_DEFECTO)
    args = parser.parse_args()

    if args.inspeccionar:
        inspeccionar_chunks(cargar_vectorstore())
    elif args.buscar is not None:
        resultados = buscar_similares(cargar_vectorstore(), args.buscar, args.k)
        mostrar_resultados_busqueda(resultados)
    else:
        vector_store = indexar_corpus(cargar_documentos())
        print(f"Índice listo: {len(vector_store.get()['ids'])} fragmentos.")


if __name__ == "__main__":
    main()
