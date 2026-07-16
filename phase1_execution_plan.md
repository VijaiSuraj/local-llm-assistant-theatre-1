# Phase 1 execution plan — personal local LLM assistant

**Goal:** on a single RTX 5060 laptop, get a working local assistant with an orchestration layer, RAG, memory, and VS Code/Git integration, running a 7–8B model via Ollama or llama.cpp.

**Definition of done:** you can ask the assistant a question in a chat UI, it recalls facts from past sessions, retrieves relevant docs/code via RAG, and can read/edit files and run git commands in your project — all on-device.

---

## Week 0 — environment & scoping (2–3 days)

| Task | Detail |
|---|---|
| Confirm hardware baseline | RTX 5060 VRAM (likely 8GB) — benchmark it before committing to a model size |
| Install runtime | Ollama first (easiest); keep llama.cpp as a fallback for finer control over quantization |
| Pick the model | Start with a 7–8B instruct model, Q4_K_M quant (e.g. Llama 3.1 8B, Qwen2.5 7B, Mistral 7B) — pick based on your primary use case (coding vs. general) |
| Set up repo | Create the project repo now; commit small, from day one, so Git integration later has real history to work with |
| Dev environment | Python 3.11+, venv, VS Code with Python + Ollama extensions |

**Exit check:** you can run `ollama run <model>` and get a coherent response locally, and know your tokens/sec baseline.

---

## Week 1 — orchestration skeleton

Build the thinnest possible version of Layer 2 (Orchestration) so everything else has somewhere to plug in.

- **Request router**: a single FastAPI (or plain Python) entrypoint that accepts a user message
- **Prompt manager**: a simple template system (system prompt + conversation history + injected context)
- **Context manager**: sliding-window token counter so you don't silently overflow context
- Skip the full async event bus for now — a synchronous call chain is fine at this scale; you can introduce a queue in Phase 2 once you have multiple agents

**Exit check:** a CLI script that sends a message through router → prompt manager → model → response, with a maintained conversation history.

---

## Week 2 — memory (short-term + long-term)

- **Short-term**: keep last N turns in memory (in-process, or a local SQLite table if you want it to survive restarts)
- **Long-term**: a simple structured store (SQLite or a JSON file to start) for facts the user explicitly wants remembered — no need for a full memory-extraction pipeline yet, just a `remember: <fact>` command
- **Memory manager**: decides what gets pulled into the prompt each turn — start with "always include long-term facts + last N turns," refine later

**Exit check:** close the CLI, reopen it, ask "what do you know about me" — it recalls prior facts.

---

## Week 3–4 — RAG pipeline

- **Chunking + embeddings**: pick a local embedding model (e.g. `nomic-embed-text` via Ollama, or `bge-small` via sentence-transformers) — don't use a cloud embedding API if the goal is fully local
- **Vector store**: Chroma or LanceDB — both are file-based, no server to run, ideal for a single laptop
- **Indexing**: start with your own project's code + docs as the first corpus (dogfood it)
- **Retrieval**: top-k similarity search, inject retrieved chunks into the prompt via the context manager

**Exit check:** ask a question that can only be answered from your indexed docs/code, and the assistant answers it correctly with retrieved context.

---

## Week 5 — VS Code & Git integration

- **File system tool**: read/write/list files in the current project directory (with an explicit allowlist — don't let the model touch arbitrary paths yet)
- **Git tool**: status, diff, log, commit — wrap the `git` CLI directly rather than a library, it's simpler to debug
- **VS Code hookup**: start with a lightweight extension that just pipes selected code + a prompt to your local API — full inline-editing UX can wait for Phase 2/3

**Exit check:** ask the assistant to summarize your latest diff, or make a small edit and commit it, and verify it actually touched the right files.

---

## Week 6 — tool-calling layer (build this MCP-native)

Since you're adding MCP to the architecture, build the tool-calling layer as an MCP client from the start rather than retrofitting later:

- Stand up 2–3 MCP servers to start: filesystem, git, and one search/fetch tool
- Build a minimal MCP client in your orchestration layer's tool router
- Model calls tools through this uniform interface rather than bespoke function definitions per tool

**Exit check:** the model can call at least one MCP tool (e.g. filesystem read) via a real MCP round-trip, not a hardcoded function call.

---

## Week 7 — integration pass & hardening

- Wire memory + RAG + tools together into one coherent request flow: retrieve → recall → build prompt → call model → execute tool calls → respond
- Add basic logging (what was retrieved, what was recalled, what tools were called) — you'll need this to debug weird answers later
- Add a config file for model name, context window size, and tool allowlist — don't hardcode these

**Exit check:** a single end-to-end conversation that uses memory, RAG, and at least one tool call in the same session, with logs you can inspect afterward.

---

## Week 8 — buffer & polish

Reserve this week — Phase 1 plans like this typically slip by about a week once quantization tuning, context-window tuning, or embedding-model swaps eat time. Use slack for:

- Re-benchmarking model choice if tokens/sec or quality is disappointing
- Cleaning up the CLI/chat UI into something usable day-to-day
- Writing down what didn't work, so Phase 2 (local indexing at scale, multi-agent workflows) starts from a documented base rather than tribal knowledge

---

## Suggested build order (dependency view)

1. Runtime + model running → 2. Orchestration skeleton → 3. Memory → 4. RAG → 5. File/Git tools → 6. MCP tool layer → 7. Integration pass

Each step only depends on the one before it — you can demo working software at the end of every week rather than only at the very end of Phase 1.

## Key risks to watch

- **VRAM ceiling**: an 8B model at Q4 plus a long RAG-injected context can push close to 8GB VRAM — watch for silent CPU offload tanking your tokens/sec
- **Scope creep into Phase 2**: local indexing "at scale" and multi-agent workflows belong in Phase 2 — resist starting them early, Phase 1's job is a working single-agent loop
- **Memory without curation**: unfiltered long-term memory grows noisy fast — even a basic "only store what's explicitly flagged" rule keeps this from becoming a Phase 2 cleanup problem
