"""
Week 1-4 orchestration skeleton.
Chat loop: retrieve (RAG) -> recall (long-term memory) -> build prompt -> call model -> respond.
Tool-calling (filesystem/git/MCP) is added in Week 5-6; this file only stubs the hook point.
"""
import argparse
import json
import sqlite3
import time
from pathlib import Path

import requests

try:
    import chromadb
except ImportError:
    chromadb = None


def load_config(path: str) -> dict:
    with open(path) as f:
        return json.load(f)


def init_long_term_memory(db_path: str) -> sqlite3.Connection:
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.execute(
        "CREATE TABLE IF NOT EXISTS facts (id INTEGER PRIMARY KEY, fact TEXT, created_at REAL)"
    )
    conn.commit()
    return conn


def remember_fact(conn: sqlite3.Connection, fact: str) -> None:
    conn.execute("INSERT INTO facts (fact, created_at) VALUES (?, ?)", (fact, time.time()))
    conn.commit()


def get_facts(conn: sqlite3.Connection) -> list[str]:
    rows = conn.execute("SELECT fact FROM facts ORDER BY id DESC LIMIT 50").fetchall()
    return [r[0] for r in rows]


def embed(text: str, model: str) -> list[float]:
    resp = requests.post(
        "http://localhost:11434/api/embeddings",
        json={"model": model, "prompt": text},
        timeout=30,
    )
    resp.raise_for_status()
    return resp.json()["embedding"]


def get_rag_context(config: dict, query: str) -> list[str]:
    if chromadb is None:
        return []
    rag_cfg = config["rag"]
    client = chromadb.PersistentClient(path=rag_cfg["vector_store_path"])
    try:
        collection = client.get_collection("docs")
    except Exception:
        return []  # index not built yet -> run `make index`
    query_embedding = embed(query, config["embeddings"]["model"])
    results = collection.query(query_embeddings=[query_embedding], n_results=rag_cfg["top_k"])
    return results.get("documents", [[]])[0]


def build_prompt(config: dict, history: list[dict], facts: list[str], rag_chunks: list[str], user_msg: str) -> list[dict]:
    system_parts = ["You are a local personal assistant running fully on-device."]
    if facts:
        system_parts.append("Known facts about the user:\n" + "\n".join(f"- {f}" for f in facts))
    if rag_chunks:
        system_parts.append("Relevant retrieved context:\n" + "\n\n".join(rag_chunks))

    messages = [{"role": "system", "content": "\n\n".join(system_parts)}]
    messages.extend(history[-config["memory"]["short_term"]["max_turns"] :])
    messages.append({"role": "user", "content": user_msg})
    return messages


def call_model(config: dict, messages: list[dict]) -> str:
    resp = requests.post(
        "http://localhost:11434/api/chat",
        json={
            "model": config["model"]["name"],
            "messages": messages,
            "options": {
                "temperature": config["model"]["temperature"],
                "num_ctx": config["model"]["context_window"],
            },
            "stream": False,
        },
        timeout=120,
    )
    resp.raise_for_status()
    return resp.json()["message"]["content"]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="config.json")
    args = parser.parse_args()

    config = load_config(args.config)
    ltm_conn = init_long_term_memory(config["memory"]["long_term"]["path"])
    history: list[dict] = []

    print(f"Local assistant ready. Model: {config['model']['name']}. Type 'exit' to quit.\n")

    while True:
        user_msg = input("you> ").strip()
        if not user_msg:
            continue
        if user_msg.lower() in ("exit", "quit"):
            break

        if user_msg.lower().startswith("remember:"):
            fact = user_msg.split(":", 1)[1].strip()
            remember_fact(ltm_conn, fact)
            print(f"(stored fact: {fact})\n")
            continue

        facts = get_facts(ltm_conn)
        rag_chunks = get_rag_context(config, user_msg)
        messages = build_prompt(config, history, facts, rag_chunks, user_msg)

        # Tool-calling hook point (Week 5-6): inspect model response for tool
        # calls and dispatch to filesystem/git/MCP here before finalizing reply.
        reply = call_model(config, messages)

        print(f"assistant> {reply}\n")
        history.append({"role": "user", "content": user_msg})
        history.append({"role": "assistant", "content": reply})


if __name__ == "__main__":
    main()
