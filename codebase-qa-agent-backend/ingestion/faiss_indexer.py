"""
ingestion/faiss_indexer.py
--------------------------
Builds and queries a FAISS vector store from code chunks.


Features implemented (maps directly to your resume bullets):
  ✅ Embedding pipeline       — HuggingFace sentence-transformers (local, free)
  ✅ Semantic search          — FAISS cosine similarity
  ✅ Keyword search (BM25)    — rank_bm25 for exact term matching
  ✅ Hybrid search            — combine & deduplicate semantic + keyword results
  ✅ Re-ranking               — cross-encoder scores to reorder final results


WHY hybrid search?
  Semantic alone misses exact function/variable names.
  Keyword alone misses conceptual questions.
  Hybrid catches both — exactly how production RAG systems work.


WHY re-ranking?
  First-pass retrieval casts a wide net (top-20 results).
  Re-ranker is a slower but smarter model that re-scores them,
  so only the truly relevant top-5 reach the LLM.
"""


import os
os.environ["CUDA_VISIBLE_DEVICES"] = ""
import pickle
import numpy as np
import faiss
from sentence_transformers import SentenceTransformer, CrossEncoder
from rank_bm25 import BM25Okapi




# ---------------------------------------------------------------------------
# Models — loaded once at module level (expensive to reload)
# ---------------------------------------------------------------------------


print("[faiss_indexer] Loading embedding model...")
EMBED_MODEL = SentenceTransformer("all-MiniLM-L6-v2")   # 80MB, fast, free


print("[faiss_indexer] Loading re-ranker model...")
RERANKER = CrossEncoder("cross-encoder/ms-marco-MiniLM-L-6-v2")  # re-ranking




# ---------------------------------------------------------------------------
# Index builder
# ---------------------------------------------------------------------------


def build_faiss_index(chunks: list[dict], index_save_path: str = "./faiss_index"):
    """
    Embeds all code chunks and saves a FAISS index to disk.


    Args:
        chunks          : List of {"text": ..., "metadata": ...} dicts from code_parser
        index_save_path : Directory where faiss index + metadata are saved


    What gets saved:
        faiss_index.bin   — the FAISS index (vector data)
        metadata.pkl      — list of {"text", "metadata"} so we can retrieve originals
        bm25.pkl          — serialized BM25 index for keyword search
    """
    os.makedirs(index_save_path, exist_ok=True)


    texts = [c["text"] for c in chunks]
    print(f"[faiss_indexer] Embedding {len(texts)} chunks...")


    # Embed all chunks — returns numpy array of shape (N, 384)
    embeddings = EMBED_MODEL.encode(texts, show_progress_bar=True, batch_size=32)
    embeddings = embeddings.astype("float32")


    # Normalize for cosine similarity (FAISS IndexFlatIP = inner product = cosine when normalized)
    faiss.normalize_L2(embeddings)


    # Build FAISS index
    dim = embeddings.shape[1]
    index = faiss.IndexFlatIP(dim)   # IP = Inner Product (cosine similarity)
    index.add(embeddings)


    # Build BM25 index (tokenize by whitespace — good enough for code)
    tokenized = [text.lower().split() for text in texts]
    bm25 = BM25Okapi(tokenized)


    # Save everything
    faiss.write_index(index, os.path.join(index_save_path, "faiss_index.bin"))
    with open(os.path.join(index_save_path, "metadata.pkl"), "wb") as f:
        pickle.dump(chunks, f)
    with open(os.path.join(index_save_path, "bm25.pkl"), "wb") as f:
        pickle.dump(bm25, f)


    print(f"[faiss_indexer] Index saved to {index_save_path}. Total chunks: {len(chunks)}")




def load_faiss_index(index_save_path: str = "./faiss_index") -> tuple:
    """
    Loads the FAISS index, metadata, and BM25 from disk.
    Returns (faiss_index, chunks_list, bm25_index)
    """
    index = faiss.read_index(os.path.join(index_save_path, "faiss_index.bin"))
    with open(os.path.join(index_save_path, "metadata.pkl"), "rb") as f:
        chunks = pickle.load(f)
    with open(os.path.join(index_save_path, "bm25.pkl"), "rb") as f:
        bm25 = pickle.load(f)
    print(f"[faiss_indexer] Loaded index with {len(chunks)} chunks.")
    return index, chunks, bm25




# ---------------------------------------------------------------------------
# Hybrid search + re-ranking
# ---------------------------------------------------------------------------


def hybrid_search(
    query: str,
    faiss_index,
    chunks: list[dict],
    bm25,
    top_k: int = 5,
    fetch_k: int = 20,
) -> list[dict]:
    """
    Runs hybrid search: semantic (FAISS) + keyword (BM25), then re-ranks.


    Step 1 — Semantic search: embed query, search FAISS → top fetch_k results
    Step 2 — Keyword search:  BM25 scores for query → top fetch_k results
    Step 3 — Merge & deduplicate both result sets by chunk index
    Step 4 — Re-rank merged set using CrossEncoder → return top_k


    Args:
        query       : User's natural language question
        faiss_index : Loaded FAISS index
        chunks      : Original chunk list (for text retrieval)
        bm25        : Loaded BM25 index
        top_k       : Final number of chunks to return after re-ranking
        fetch_k     : How many to fetch from each searcher before merging


    Returns:
        List of top_k chunk dicts, ordered by re-ranker score (best first)
    """
    # ── Step 1: Semantic search ──────────────────────────────────────────
    query_embedding = EMBED_MODEL.encode([query]).astype("float32")
    faiss.normalize_L2(query_embedding)
    _, semantic_indices = faiss_index.search(query_embedding, fetch_k)
    semantic_set = set(semantic_indices[0].tolist())


    # ── Step 2: BM25 keyword search ──────────────────────────────────────
    tokenized_query = query.lower().split()
    bm25_scores = bm25.get_scores(tokenized_query)
    # Get top fetch_k indices by BM25 score
    keyword_indices = np.argsort(bm25_scores)[::-1][:fetch_k].tolist()
    keyword_set = set(keyword_indices)


    # ── Step 3: Merge & deduplicate ──────────────────────────────────────
    # Union of both sets — semantic catches meaning, keyword catches exact names
    merged_indices = list(semantic_set | keyword_set)
    candidate_chunks = [chunks[i] for i in merged_indices if i < len(chunks)]


    # ── Step 4: Re-rank with CrossEncoder ───────────────────────────────
    # CrossEncoder takes (query, passage) pairs and scores relevance directly
    pairs = [(query, c["text"]) for c in candidate_chunks]
    rerank_scores = RERANKER.predict(pairs)


    # Sort by score descending, return top_k
    ranked = sorted(
        zip(rerank_scores, candidate_chunks),
        key=lambda x: x[0],
        reverse=True
    )
    top_chunks = [chunk for _, chunk in ranked[:top_k]]


    print(f"[faiss_indexer] Hybrid search: {len(candidate_chunks)} candidates → top {len(top_chunks)} after re-ranking")
    return top_chunks




if __name__ == "__main__":
    # Quick smoke test
    sample_chunks = [
        {"text": "Function: authenticate_user\nChecks username and password against DB", "metadata": {"type": "function", "name": "authenticate_user", "file": "auth.py"}},
        {"text": "Function: get_user_by_id\nFetches a user record by their ID", "metadata": {"type": "function", "name": "get_user_by_id", "file": "users.py"}},
        {"text": "Class: DatabaseConnection\nManages PostgreSQL connection pooling", "metadata": {"type": "class", "name": "DatabaseConnection", "file": "db.py"}},
    ]
    build_faiss_index(sample_chunks, "./test_index")
    idx, chunks, bm25 = load_faiss_index("./test_index")
    results = hybrid_search("how does authentication work", idx, chunks, bm25)
    for r in results:
        print(r["text"][:100])



