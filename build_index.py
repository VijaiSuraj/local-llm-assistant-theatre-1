"""
Week 3-4: builds/updates the local vector store from the corpora listed in config.json.
Run via `make index`. Safe to re-run - it re-embeds everything (fine at Phase 1 scale;
Phase 2's "local indexing at scale" should replace this with incremental updates).
"""
import argparse
import json
from pathlib import Path

import chromadb
import requests

TEXT_EXTENSIONS = {".md", ".txt", ".py", ".js", ".ts", ".json", ".yaml", ".yml"}


def load_config(path: str) -> dict:
    with open(path) as f:
        return json.load(f)


def chunk_text(text: str, chunk_size: int, overlap: int) -> list[str]:
    chunks = []
    start = 0
    while start < len(text):
        end = start + chunk_size
        chunks.append(text[start:end])
        start = end - overlap
    return [c for c in chunks if c.strip()]


def embed(text: str, model: str) -> list[float]:
    resp = requests.post(
        "http://localhost:11434/api/embeddings",
        json={"model": model, "prompt": text},
        timeout=30,
    )
    resp.raise_for_status()
    return resp.json()["embedding"]


def iter_files(corpora: list[str]):
    for root in corpora:
        root_path = Path(root)
        if not root_path.exists():
            print(f"skip missing corpus path: {root}")
            continue
        for path in root_path.rglob("*"):
            if path.is_file() and path.suffix in TEXT_EXTENSIONS and ".git" not in path.parts:
                yield path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="config.json")
    args = parser.parse_args()

    config = load_config(args.config)
    rag_cfg = config["rag"]
    embed_model = config["embeddings"]["model"]

    client = chromadb.PersistentClient(path=rag_cfg["vector_store_path"])
    client.delete_collection("docs") if "docs" in [c.name for c in client.list_collections()] else None
    collection = client.create_collection("docs")

    doc_id = 0
    file_count = 0
    for path in iter_files(rag_cfg["corpora"]):
        try:
            text = path.read_text(errors="ignore")
        except Exception as e:
            print(f"skip {path}: {e}")
            continue

        chunks = chunk_text(text, rag_cfg["chunk_size"], rag_cfg["chunk_overlap"])
        for chunk in chunks:
            embedding = embed(chunk, embed_model)
            collection.add(
                ids=[str(doc_id)],
                embeddings=[embedding],
                documents=[chunk],
                metadatas=[{"source": str(path)}],
            )
            doc_id += 1
        file_count += 1
        print(f"indexed {path} ({len(chunks)} chunks)")

    print(f"\ndone. {file_count} files, {doc_id} chunks indexed into {rag_cfg['vector_store_path']}")


if __name__ == "__main__":
    main()
