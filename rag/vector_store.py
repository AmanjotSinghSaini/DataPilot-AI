"""Single-process Qdrant local access for terminal tools and Streamlit."""
from pathlib import Path
from threading import RLock
from uuid import uuid4
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams
from langchain_qdrant import QdrantVectorStore
from rag.embeddings import get_embeddings

BASE_DIR = Path(__file__).resolve().parents[1]
QDRANT_PATH = BASE_DIR / "data" / "qdrant_storage"
COLLECTION_NAME = "business_documents"
VECTOR_SIZE = 384
QDRANT_LOCK = RLock()
_client = None
_stores = {}

def get_qdrant_client():
    global _client
    with QDRANT_LOCK:
        if _client is None:
            QDRANT_PATH.mkdir(parents=True, exist_ok=True)
            # Streamlit reruns on different script threads; serialize local access below.
            _client = QdrantClient(path=str(QDRANT_PATH), force_disable_check_same_thread=True)
        return _client

def get_vector_store(collection_name=COLLECTION_NAME):
    if not collection_name:
        raise ValueError("No document collection selected.")
    with QDRANT_LOCK:
        client = get_qdrant_client()
        if not client.collection_exists(collection_name):
            client.create_collection(collection_name=collection_name,
                                     vectors_config=VectorParams(size=VECTOR_SIZE, distance=Distance.COSINE))
        if collection_name not in _stores:
            _stores[collection_name] = QdrantVectorStore(
                client=client, collection_name=collection_name, embedding=get_embeddings()
            )
        return _stores[collection_name]

def index_chunks(chunks, collection_name=COLLECTION_NAME, reset=False):
    if not chunks:
        raise ValueError("No readable document chunks to index.")
    with QDRANT_LOCK:
        client = get_qdrant_client()
        if reset and client.collection_exists(collection_name):
            client.delete_collection(collection_name)
            _stores.pop(collection_name, None)
        store = get_vector_store(collection_name)
        store.add_documents(documents=chunks, ids=[str(uuid4()) for _ in chunks])
    print(f"Indexed {len(chunks)} chunks into '{collection_name}'.")
    return store

def get_collection_count(collection_name=COLLECTION_NAME):
    if not collection_name:
        return 0
    with QDRANT_LOCK:
        client = get_qdrant_client()
        return (client.count(collection_name=collection_name, exact=True).count
                if client.collection_exists(collection_name) else 0)

def delete_collection(collection_name):
    # Never delete the shared demonstration collection from the upload UI.
    if not collection_name.startswith("workspace_"):
        raise ValueError("Only private workspace collections can be deleted here.")
    with QDRANT_LOCK:
        client = get_qdrant_client()
        if client.collection_exists(collection_name):
            client.delete_collection(collection_name)
        _stores.pop(collection_name, None)
