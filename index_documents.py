
from rag.document_loader import load_documents
from rag.chunking import split_documents
from rag.vector_store import (
    index_chunks,
    get_collection_count
)


def build_index():

    print("\n=== DataPilot AI Document Indexer ===\n")

    print("Step 1: Loading documents...")

    documents = load_documents()

    if not documents:
        print("No readable documents found.")
        return

    print("\nStep 2: Splitting documents...")

    chunks = split_documents(documents)

    print("\nStep 3: Generating embeddings...")
    print("Step 4: Storing vectors in Qdrant...")

    index_chunks(
        chunks,
        reset=True
    )

    print("\n=== Indexing Complete ===")

    print(f"Document sections: {len(documents)}")
    print(f"Chunks: {len(chunks)}")

    print(
        f"Stored vectors: "
        f"{get_collection_count()}"
    )


if __name__ == "__main__":
    build_index()
