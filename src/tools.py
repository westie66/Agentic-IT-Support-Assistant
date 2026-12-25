import os
import json
import requests
from dotenv import load_dotenv
import chromadb
from chromadb.utils import embedding_functions
from crewai.tools import tool
from src.db_interface import execute_safe_select

load_dotenv()

def query_internal_sop_kb(query: str, top_k: int | None = None, threshold: float | None = None) -> str:
    persist_dir = os.getenv("CHROMA_PERSIST_DIR", "./chroma_db")
    collection_name = os.getenv("CHROMA_COLLECTION_NAME", "it_support_sops")
    top_k = top_k or int(os.getenv("RAG_TOP_K", "3"))
    threshold = threshold if threshold is not None else float(os.getenv("RAG_DISTANCE_THRESHOLD", "0.45"))

    if not os.path.exists(persist_dir):
        from src.ingest_docs import ingest_sops
        ingest_sops(persist_dir=persist_dir)

    client = chromadb.PersistentClient(path=persist_dir)
    embed_fn = embedding_functions.SentenceTransformerEmbeddingFunction(model_name="all-MiniLM-L6-v2")
    collection = client.get_or_create_collection(
        name=collection_name,
        embedding_function=embed_fn,
        metadata={"hnsw:space": "cosine"},
    )

    results = collection.query(query_texts=[query], n_results=top_k)
    docs = results.get("documents", [[]])[0]
    metas = results.get("metadatas", [[]])[0]
    dists = results.get("distances", [[]])[0]

    matched_chunks = []
    for doc, meta, dist in zip(docs, metas, dists):
        if dist <= threshold:
            matched_chunks.append(
                f"[Source: {meta.get('source', 'SOP')} ({meta.get('source_type', 'doc')}) | Cosine Distance: {dist:.3f}]\n{doc}"
            )

    if not matched_chunks:
        best_dist = f"{min(dists):.3f}" if dists else "N/A"
        return (
            f"NO_INTERNAL_MATCH: No matching internal SOP met the similarity threshold "
            f"(cosine distance <= {threshold}, best={best_dist})."
        )

    return "\n\n---\n\n".join(matched_chunks)

def search_external_web(query: str, max_results: int = 4) -> str:
    serper_key = os.getenv("SERPER_API_KEY", "").strip()
    if serper_key:
        try:
            resp = requests.post(
                "https://google.serper.dev/search",
                headers={"X-API-KEY": serper_key, "Content-Type": "application/json"},
                json={"q": query, "num": max_results},
                timeout=8,
            )
            resp.raise_for_status()
            organic = resp.json().get("organic", [])
            if organic:
                return "\n".join(
                    f"- {item.get('title')}: {item.get('snippet')} ({item.get('link')})"
                    for item in organic[:max_results]
                )
        except Exception:
            pass

    try:
        try:
            from ddgs import DDGS
        except ImportError:
            from duckduckgo_search import DDGS

        with DDGS() as ddgs:
            results = list(ddgs.text(query, max_results=max_results))
        if results:
            return "\n".join(
                f"- {r.get('title')}: {r.get('body')} ({r.get('href')})"
                for r in results
            )
    except Exception as exc:
        return f"[Web Search Offline/Unavailable: {exc}]"

    return "No external web results found."

@tool("Search Internal IT SOP Knowledge Base")
def rag_search_tool(query: str) -> str:
    """Search internal IT SOPs (.md, .pdf, .docx, and indexed URLs) in ChromaDB."""
    return query_internal_sop_kb(query)

@tool("Search External Technical Web Documentation")
def web_search_tool(query: str) -> str:
    """Search public vendor documentation and technical forums via keyless DuckDuckGo."""
    return search_external_web(query)

@tool("Query IT Support MySQL Database (Read-Only)")
def mysql_readonly_tool(sql_query: str) -> str:
    """Execute a read-only SELECT query against users, assets, or tickets tables."""
    try:
        rows = execute_safe_select(sql_query)
        return json.dumps(rows, default=str, indent=2)
    except Exception as exc:
        return f"SQL_GUARDRAIL_ERROR: {exc}"
