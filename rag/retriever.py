from rag.vector_store import get_vector_store, get_collection_count, COLLECTION_NAME, QDRANT_LOCK
from rag.hybrid_search import rank_candidates

MAX_HYBRID_CHUNKS = 3000

def retrieve_documents(question, k=4, score_threshold=0.30, collection_name=COLLECTION_NAME, mode="hybrid"):
    if mode not in {"hybrid", "dense"}:
        raise ValueError("mode must be hybrid or dense")
    if k <= 0 or not question.strip():
        return []
    with QDRANT_LOCK:
        count = get_collection_count(collection_name)
        if not count:
            return []
        store = get_vector_store(collection_name)
        if mode == "dense":
            results = store.similarity_search_with_score(query=question, k=min(k,count),
                                                         score_threshold=score_threshold)
        else:
            # The local app limits uploaded collections to 3,000 chunks. Retrieve the full
            # bounded corpus and its cosine scores in ONE embedding search for local BM25.
            results = store.similarity_search_with_score(query=question, k=min(count,MAX_HYBRID_CHUNKS))
    rows = [{"content": doc.page_content, "source": doc.metadata.get("source", "Unknown"),
             "page": doc.metadata.get("page", 1), "file_type": doc.metadata.get("file_type", "unknown"),
             "chunk_id": doc.metadata.get("chunk_id"), "score": float(score)}
            for doc, score in results]
    if mode == "dense":
        return [{**row, "score":round(row["score"],4), "retrieval_method":"dense"} for row in rows]
    ranked = rank_candidates(question, rows, k=k, score_threshold=score_threshold, candidate_k=max(12,k))
    for row in ranked:
        row["score"] = round(row["score"],4)
    return ranked

if __name__ == "__main__":
    for row in retrieve_documents("How long does it take to receive a refund?"):
        print(row)
