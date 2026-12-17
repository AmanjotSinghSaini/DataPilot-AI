"""Small-corpus BM25 + reciprocal-rank fusion + query-term coverage reranking."""
from collections import Counter
from math import log
import re

STOP = set("a an the is are was were be been being and or of to in on for with by from as it its this that what which how when who why do does did can could should would our your their me tell show about please".split())

def tokens(text):
    return [w for w in re.findall(r"[^\W_]+", text.casefold()) if w not in STOP and len(w) > 1]

def bm25_scores(query, texts, k1=1.5, b=0.75):
    query_terms = set(tokens(query))
    counts = [Counter(tokens(text)) for text in texts]
    lengths = [sum(c.values()) for c in counts]
    n = len(counts)
    avg = sum(lengths) / n if n else 0
    if not avg or not query_terms:
        return [0.0] * n, [0.0] * n
    df = {term: sum(term in c for c in counts) for term in query_terms}
    scores, coverage = [], []
    for c, length in zip(counts, lengths):
        score = 0.0
        for term, freq in df.items():
            tf = c[term]
            if tf:
                idf = log(1 + (n-freq+0.5)/(freq+0.5))
                score += idf * tf * (k1+1) / (tf+k1*(1-b+b*length/avg))
        scores.append(score)
        coverage.append(sum(term in c for term in query_terms) / len(query_terms))
    return scores, coverage

def rank_candidates(question, rows, k=4, score_threshold=0.30, candidate_k=12):
    """rows must contain content and raw cosine score. Return copies, never mutate input."""
    if not rows or k <= 0:
        return []
    bm, coverage = bm25_scores(question, [r["content"] for r in rows])
    dense = sorted((i for i,r in enumerate(rows) if r["score"] >= score_threshold),
                   key=lambda i: (-rows[i]["score"], i))[:candidate_k]
    lexical = sorted((i for i,b in enumerate(bm) if b > 0),
                     key=lambda i: (-bm[i], i))[:candidate_k]
    dr = {i:r for r,i in enumerate(dense, 1)}
    lr = {i:r for r,i in enumerate(lexical, 1)}
    candidates = []
    for i in sorted(set(dr) | set(lr)):
        # RRF combines ranks, not incompatible raw score scales.
        fusion = (1/(60+dr[i]) if i in dr else 0) + (1/(60+lr[i]) if i in lr else 0)
        # Lightweight second-stage lexical coverage adjustment, no additional model.
        rerank = fusion * (1 + 0.2 * coverage[i])
        candidates.append({**rows[i], "bm25_score": round(bm[i],6),
                           "fusion_score": round(fusion,8),
                           "rerank_score": round(rerank,8),
                           "keyword_coverage": round(coverage[i],4),
                           "retrieval_method": "hybrid" if i in dr and i in lr else "dense" if i in dr else "bm25"})
    candidates.sort(key=lambda r: (-r["rerank_score"], -r["score"], r["source"], str(r["chunk_id"])))
    output, seen = [], set()
    for row in candidates:
        identity = (row["source"], row["page"], row["content"])
        if identity not in seen:
            seen.add(identity)
            output.append(row)
        if len(output) == k:
            break
    return output
