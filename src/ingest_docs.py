import os
import hashlib
from pathlib import Path
from dotenv import load_dotenv
import requests
from bs4 import BeautifulSoup
from pypdf import PdfReader
from docx import Document as DocxDocument
import chromadb
from chromadb.utils import embedding_functions

load_dotenv()

def _chunk_text(text: str, chunk_size: int = 900, overlap: int = 150) -> list[str]:
    cleaned = " ".join(text.split())
    if not cleaned:
        return []
    chunks, start = [], 0
    while start < len(cleaned):
        end = start + chunk_size
        chunks.append(cleaned[start:end])
        start += chunk_size - overlap
    return chunks

def _extract_pdf(path: Path) -> str:
    reader = PdfReader(str(path))
    return "\n".join(page.extract_text() or "" for page in reader.pages)

def _extract_docx(path: Path) -> str:
    doc = DocxDocument(str(path))
    parts = [p.text for p in doc.paragraphs if p.text.strip()]
    for table in doc.tables:
        for row in table.rows:
            parts.append(" | ".join(cell.text.strip() for cell in row.cells if cell.text.strip()))
    return "\n".join(parts)

def _extract_url(url: str) -> str:
    resp = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=10)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")
    for tag in soup(["script", "style", "nav", "footer", "header"]):
        tag.decompose()
    return soup.get_text(separator=" ", strip=True)

def ingest_sops(docs_dir: str = "docs", persist_dir: str | None = None) -> int:
    persist_dir = persist_dir or os.getenv("CHROMA_PERSIST_DIR", "./chroma_db")
    collection_name = os.getenv("CHROMA_COLLECTION_NAME", "it_support_sops")

    client = chromadb.PersistentClient(path=persist_dir)
    embed_fn = embedding_functions.SentenceTransformerEmbeddingFunction(model_name="all-MiniLM-L6-v2")

    try:
        client.delete_collection(name=collection_name)
    except Exception:
        pass

    collection = client.create_collection(
        name=collection_name,
        embedding_function=embed_fn,
        metadata={"hnsw:space": "cosine"},
    )

    docs_path = Path(docs_dir)
    ids, documents, metadatas = [], [], []

    def _add_record(source: str, source_type: str, chunks: list[str]):
        digest = hashlib.md5(source.encode("utf-8")).hexdigest()[:8]
        for idx, chunk in enumerate(chunks):
            ids.append(f"{source_type}_{digest}_{idx}")
            documents.append(chunk)
            metadatas.append({"source": source, "source_type": source_type, "chunk": idx})

    for md_file in sorted(docs_path.glob("*.md")):
        content = md_file.read_text(encoding="utf-8").strip()
        sections = [s.strip() for s in content.split("\n## ") if s.strip()]
        chunks = [s if s.startswith("#") else f"## {s}" for s in sections]
        _add_record(md_file.name, "md", chunks)

    for pdf_file in sorted(docs_path.glob("*.pdf")):
        _add_record(pdf_file.name, "pdf", _chunk_text(_extract_pdf(pdf_file)))

    for docx_file in sorted(docs_path.glob("*.docx")):
        _add_record(docx_file.name, "docx", _chunk_text(_extract_docx(docx_file)))

    urls_file = docs_path / "urls.txt"
    if urls_file.exists():
        for line in urls_file.read_text(encoding="utf-8").splitlines():
            url = line.strip()
            if url and not url.startswith("#"):
                try:
                    _add_record(url, "url", _chunk_text(_extract_url(url)))
                except Exception as exc:
                    print(f"[WARN] Failed to ingest URL {url}: {exc}")

    if documents:
        collection.add(ids=ids, documents=documents, metadatas=metadatas)

    print(f"[INGEST] Indexed {len(documents)} total chunks (.md, .pdf, .docx, urls) into '{collection_name}'.")
    return len(documents)

if __name__ == "__main__":
    ingest_sops()
