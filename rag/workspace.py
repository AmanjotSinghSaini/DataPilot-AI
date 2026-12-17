from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

from rag.document_loader import load_document
from rag.chunking import split_documents
from rag.vector_store import index_chunks, delete_collection

def index_uploads(uploads):
    """Create a new immutable Qdrant collection for the selected PDF/TXT files."""
    uploads = list(uploads)
    if not 1 <= len(uploads) <= 8:
        raise ValueError("Select 1–8 PDF or TXT documents.")
    if sum(len(content) for _, content in uploads) > 40 * 1024 * 1024:
        raise ValueError("Combined document upload size cannot exceed 40 MB.")
    docs, metadata, used = [], [], set()
    with TemporaryDirectory() as directory:
        for i, (name, content) in enumerate(uploads):
            name = Path(name.replace("\\", "/")).name
            if Path(name).suffix.lower() not in {".pdf", ".txt"}:
                raise ValueError("Only PDF and TXT documents are supported.")
            if name.lower() in used:
                raise ValueError(f"Duplicate document filename: {name}")
            used.add(name.lower())
            if len(content) > 10 * 1024 * 1024:
                raise ValueError(f"{name}: maximum file size is 10 MB.")
            # Save with an internal name, but preserve original user-facing citation title.
            path = Path(directory) / f"document_{i}{Path(name).suffix.lower()}"
            path.write_bytes(content)
            sections = load_document(path)
            if not sections:
                raise ValueError(f"{name}: no extractable text. Scanned PDFs need OCR.")
            if len(sections) > 150:
                raise ValueError(f"{name}: maximum 150 readable pages.")
            for doc in sections:
                doc.metadata["source"] = name
            docs.extend(sections)
            metadata.append({"file": name, "sections": len(sections)})
    chunks = split_documents(docs)
    if len(chunks) > 3000:
        raise ValueError("Too many chunks. Upload smaller documents (maximum 3,000 chunks).")
    collection = "workspace_" + uuid4().hex
    try:
        index_chunks(chunks, collection_name=collection)
    except Exception:
        try:
            delete_collection(collection)
        except Exception:
            pass
        raise
    return collection, metadata, len(chunks)
