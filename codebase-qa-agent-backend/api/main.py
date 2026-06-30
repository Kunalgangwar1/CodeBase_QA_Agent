"""
api/main.py
-----------
FastAPI server with background ingestion + polling endpoints.


  POST /ingest              → starts ingestion in background, returns immediately
  GET  /ingest/status/{name}→ poll this to check if ingestion is done
  POST /ask                 → ask a question (streaming)
  GET  /repos               → list ingested repos
  GET  /health              → health check
"""


import os
import asyncio
from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from dotenv import load_dotenv


from ingestion.repo_cloner import clone_repo, get_python_files
from ingestion.code_parser import parse_repo, parsed_file_to_chunks
from ingestion.faiss_indexer import build_faiss_index
from ingestion.graph_builder import GraphBuilder
from agents.supervisor import run_agent


load_dotenv()


app = FastAPI(
    title="Codebase Q&A Agent",
    description="Ask questions about any Python GitHub repo using RAG + Knowledge Graph + LangGraph",
    version="1.0.0",
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:3001"],
    allow_methods=["*"],
    allow_headers=["*"],
)


# In-memory stores
ingested_repos: dict[str, str] = {}       # repo_name → local_path
chat_histories: dict[str, list] = {}      # repo_name → chat history
ingestion_status: dict[str, str] = {}     # repo_name → "pending" | "done" | "error: ..."




# ---------------------------------------------------------------------------
# Pydantic schemas
# ---------------------------------------------------------------------------


class IngestRequest(BaseModel):
    github_url: str
    force_reclone: bool = False


class AskRequest(BaseModel):
    repo_name: str
    question: str




# ---------------------------------------------------------------------------
# Background ingestion
# ---------------------------------------------------------------------------


def _ingest_sync(github_url: str, force_reclone: bool = False):
    """Runs the full ingestion pipeline synchronously (called in thread pool)."""
    local_path = clone_repo(github_url, force_reclone=force_reclone)
    repo_name = os.path.basename(local_path)


    python_files = get_python_files(local_path)
    if not python_files:
        raise ValueError("No Python files found in repo.")


    parsed_files = parse_repo(python_files)


    all_chunks = []
    for pf in parsed_files:
        all_chunks.extend(parsed_file_to_chunks(pf))


    index_path = os.path.join(local_path, "faiss_index")
    build_faiss_index(all_chunks, index_path)


    with GraphBuilder() as gb:
        gb.build_graph(parsed_files)


    ingested_repos[repo_name] = local_path
    chat_histories[repo_name] = []




async def run_ingestion_background(github_url: str, repo_name: str, force_reclone: bool):
    """Async wrapper that runs ingestion in a thread pool."""
    try:
        loop = asyncio.get_event_loop()
        await loop.run_in_executor(
            None,
            lambda: _ingest_sync(github_url, force_reclone)
        )
        ingestion_status[repo_name] = "done"
        print(f"[main] Ingestion complete: {repo_name}")
    except Exception as e:
        ingestion_status[repo_name] = f"error: {str(e)}"
        print(f"[main] Ingestion failed: {repo_name} — {e}")




# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------


@app.post("/ingest")
async def ingest_repo(req: IngestRequest, background_tasks: BackgroundTasks):
    """
    Starts ingestion in the background and returns immediately.
    Poll GET /ingest/status/{repo_name} to check progress.
    """
    repo_name = req.github_url.rstrip("/").split("/")[-1].replace(".git", "")
    ingestion_status[repo_name] = "pending"
    background_tasks.add_task(
        run_ingestion_background,
        req.github_url,
        repo_name,
        req.force_reclone
    )
    return {
        "status": "pending",
        "repo_name": repo_name,
        "message": f"Ingestion started for '{repo_name}'. Poll /ingest/status/{repo_name} to check progress."
    }




@app.get("/ingest/status/{repo_name}")
async def ingest_status(repo_name: str):
    """Poll this endpoint to check if ingestion is complete."""
    status = ingestion_status.get(repo_name, "not_found")
    return {"repo_name": repo_name, "status": status}




@app.post("/ask")
async def ask_question(req: AskRequest):
    """Ask a question about an ingested repo. Returns a streaming response."""
    if req.repo_name not in ingested_repos:
        raise HTTPException(
            status_code=404,
            detail=f"Repo '{req.repo_name}' not found. Please ingest it first."
        )


    repo_path = ingested_repos[req.repo_name]
    history = chat_histories.get(req.repo_name, [])


    async def token_stream():
        loop = asyncio.get_event_loop()
        answer = await loop.run_in_executor(
            None,
            lambda: run_agent(req.question, repo_path, history)
        )
        chat_histories[req.repo_name] = history + [
            {"question": req.question, "answer": answer}
        ]
        for word in answer.split(" "):
            yield word + " "
            await asyncio.sleep(0.02)


    return StreamingResponse(token_stream(), media_type="text/plain")




@app.get("/repos")
async def list_repos():
    return {"ingested_repos": list(ingested_repos.keys())}




@app.get("/health")
async def health():
    return {"status": "ok"}




if __name__ == "__main__":
    import uvicorn
    uvicorn.run("api.main:app", host="0.0.0.0", port=8000, reload=True)



