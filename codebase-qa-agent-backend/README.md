AI-Powered Codebase Q&A & Documentation Agent

# 🧠 Codebase Q&A Agent


Ask natural language questions about any Python GitHub repo.  
Built with **LangGraph · FAISS · Neo4j · Hybrid Search · FastAPI · Gemini**.


---


## Architecture


```
GitHub URL
    ↓
[Ingestion Pipeline]
  ├── repo_cloner.py   → clones repo, finds .py files
  ├── code_parser.py   → AST parsing: functions, classes, imports
  ├── faiss_indexer.py → embeds chunks into FAISS vector store
  └── graph_builder.py → builds Neo4j dependency graph


    ↓ (at query time)


[LangGraph Agent]  agents/supervisor.py
  ├── supervisor_node  → decides: rag | graph | both
  ├── rag_node         → hybrid search (FAISS + BM25) + re-ranking
  ├── graph_node       → generates Cypher, queries Neo4j
  └── synthesizer_node → combines context → final answer


    ↓
[FastAPI]  api/main.py
  POST /ingest  → run ingestion pipeline
  POST /ask     → query the agent (streaming)
  GET  /repos   → list ingested repos
```


---


## Concepts Covered


| Resume Bullet | Where in Code |
|---|---|
| LangGraph StateGraph, supervisor pattern | `agents/supervisor.py` |
| Hybrid Search (semantic + keyword) | `ingestion/faiss_indexer.py` → `hybrid_search()` |
| Re-ranking | `ingestion/faiss_indexer.py` → CrossEncoder |
| Embedding pipeline (HuggingFace) | `ingestion/faiss_indexer.py` → SentenceTransformer |
| FAISS vector store | `ingestion/faiss_indexer.py` → build/load/query |
| Neo4j knowledge graph | `ingestion/graph_builder.py` |
| Tool calling (LLM decides tool) | `agents/supervisor.py` → supervisor_node |
| Prompt engineering | All system prompts in `agents/supervisor.py` |
| FastAPI streaming endpoint | `api/main.py` → StreamingResponse |
| Multi-turn memory | `AgentState.chat_history` |


---


## Setup


### 1. Clone this project
```bash
git clone <this-repo>
cd codebase-qa-agent
pip install -r requirements.txt
```


### 2. Set up environment variables
```bash
cp .env.example .env
# Edit .env — add your GOOGLE_API_KEY from https://aistudio.google.com
```


### 3. Start Neo4j (Docker required)
```bash
docker-compose up -d
# Neo4j browser available at http://localhost:7474
# Username: neo4j | Password: password123
```


### 4. Run the API server
```bash
uvicorn api.main:app --reload --port 8000
# API docs at http://localhost:8000/docs
```


---


## Usage


### Step 1: Ingest a repo
```bash
curl -X POST http://localhost:8000/ingest \
  -H "Content-Type: application/json" \
  -d '{"github_url": "https://github.com/tiangolo/fastapi"}'
```


Response:
```json
{
  "status": "success",
  "repo_name": "fastapi",
  "files_parsed": 142,
  "chunks_indexed": 891,
  "message": "Repo 'fastapi' ingested. You can now ask questions via /ask."
}
```


### Step 2: Ask questions
```bash
curl -X POST http://localhost:8000/ask \
  -H "Content-Type: application/json" \
  -d '{"repo_name": "fastapi", "question": "What does the routing module do?"}'
```


```bash
curl -X POST http://localhost:8000/ask \
  -H "Content-Type: application/json" \
  -d '{"repo_name": "fastapi", "question": "What files import routing.py?"}'
```


```bash
curl -X POST http://localhost:8000/ask \
  -H "Content-Type: application/json" \
  -d '{"repo_name": "fastapi", "question": "How is authentication implemented end to end?"}'
```


---


## Example Questions by Tool Type


| Question | Tool Used | Why |
|---|---|---|
| "What does `get_current_user` do?" | RAG | Semantic — needs code understanding |
| "What files import `security.py`?" | Graph | Structural — dependency lookup |
| "How is the auth flow implemented?" | Both | Needs code + dependency context |
| "What methods does `OAuth2` class have?" | Graph | Structural — class method query |
| "How is password hashing handled?" | RAG | Semantic — concept search |


---


## Project Structure


```
codebase-qa-agent/
├── ingestion/
│   ├── repo_cloner.py      # GitHub cloning + file discovery
│   ├── code_parser.py      # AST-based Python parsing
│   ├── faiss_indexer.py    # FAISS + BM25 hybrid search + re-ranking
│   └── graph_builder.py    # Neo4j knowledge graph
├── agents/
│   └── supervisor.py       # Full LangGraph agent
├── api/
│   └── main.py             # FastAPI endpoints
├── models/
│   └── state.py            # AgentState TypedDict
├── docker-compose.yml      # Neo4j container
├── requirements.txt
└── .env.example
```


---


## Get Your Free Gemini API Key


1. Go to https://aistudio.google.com
2. Click "Get API Key" → "Create API Key"
3. Copy it into your `.env` file as `GOOGLE_API_KEY=...`


Free tier: 15 requests/min, 1500 requests/day — plenty for a personal project.



