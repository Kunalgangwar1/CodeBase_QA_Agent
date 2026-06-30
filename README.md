
# 🤖 CodeBase QA Agent

> AI-powered codebase understanding and question-answering system built with **FastAPI**, **React**, **LangGraph**, **FAISS**, **Neo4j**, and **Google Gemini**.

![Python](https://img.shields.io/badge/Python-3.11+-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688)
![React](https://img.shields.io/badge/React-Frontend-61DAFB)
![LangGraph](https://img.shields.io/badge/LangGraph-Agent-purple)
![Neo4j](https://img.shields.io/badge/Neo4j-Knowledge_Graph-4581C3)
![License](https://img.shields.io/badge/License-MIT-green)

---

## 📌 Overview

CodeBase QA Agent helps developers understand large codebases by allowing them to ask natural-language questions about source code.

The application ingests a repository, parses its source files, creates semantic embeddings and a knowledge graph, then retrieves the most relevant information to generate accurate answers using a Large Language Model.

---

## ✨ Features

- 📂 Repository ingestion
- 🧠 AI-powered code understanding
- 🔎 Hybrid retrieval (Vector Search + BM25)
- 🕸️ Neo4j knowledge graph integration
- 🤖 LangGraph multi-agent workflow
- ⚡ Google Gemini powered responses
- 🌊 Streaming answers
- 🐍 AST-based Python parsing
- 📄 Semantic code chunking
- 💻 Modern React + Vite frontend
- 🚀 FastAPI REST APIs
- 🐳 Docker support for Neo4j

---

# 🏗️ System Architecture

```text
                User
                  │
                  ▼
         React + Vite Frontend
                  │
          REST / Streaming APIs
                  │
                  ▼
            FastAPI Backend
                  │
        ┌─────────┴─────────┐
        │                   │
        ▼                   ▼
 Repository Ingestion    User Question
        │                   │
 AST Parsing              LangGraph
 Chunking                 Supervisor
 Embeddings                  │
        │                    │
        ▼                    ▼
      FAISS <──Hybrid──> BM25
        │
        ▼
      Neo4j Graph
        │
        ▼
   Google Gemini LLM
        │
        ▼
      Final Answer
```

---

# 🛠 Tech Stack

## Frontend

- React
- Vite
- JavaScript
- HTML
- CSS

## Backend

- Python
- FastAPI
- Uvicorn
- Pydantic

## AI / GenAI

- LangGraph
- Google Gemini
- Sentence Transformers
- FAISS
- BM25 Retrieval

## Knowledge Graph

- Neo4j

## DevOps

- Docker
- Docker Compose

---

# 📂 Project Structure

```text
CodeBase_QA_Agent/
│
├── codebase-qa-agent-backend/
│   ├── app/
│   ├── routers/
│   ├── services/
│   ├── models/
│   ├── utils/
│   ├── requirements.txt
│   └── ...
│
├── codebase-qa-agent-frontend/
│   ├── src/
│   ├── public/
│   ├── package.json
│   └── ...
│
└── README.md
```

---

# 🚀 Installation

## 1. Clone Repository

```bash
git clone https://github.com/<your-username>/CodeBase_QA_Agent.git
cd CodeBase_QA_Agent
```

## 2. Backend

```bash
cd codebase-qa-agent-backend

python -m venv venv

source venv/bin/activate

pip install -r requirements.txt
```

Create a `.env` file and configure your credentials.

Run the backend:

```bash
uvicorn app.main:app --reload
```

Backend:

```
http://localhost:8000
```

---

## 3. Frontend

```bash
cd codebase-qa-agent-frontend

npm install

npm run dev
```

Frontend:

```
http://localhost:5173
```

---

## 🐳 Neo4j

Start Neo4j using Docker Compose:

```bash
docker compose up -d
```

---

# 🔄 Workflow

### Repository Ingestion

1. Select repository.
2. Parse source files.
3. Build AST.
4. Chunk code.
5. Generate embeddings.
6. Store vectors in FAISS.
7. Build Neo4j knowledge graph.

### Question Answering

1. User submits a question.
2. LangGraph supervisor coordinates retrieval.
3. Hybrid search retrieves relevant code.
4. Graph context is fetched.
5. Gemini generates an answer.
6. Streaming response is returned to the UI.

---

# 📡 API (High Level)

| Method | Endpoint | Purpose |
|--------|----------|---------|
| POST | `/ingest` | Index repository |
| POST | `/ask` | Ask questions |
| GET | `/repos` | List indexed repositories |
| GET | `/health` | Health check |

---

# 🔐 Environment Variables

Create a `.env` file similar to:

```env
GOOGLE_API_KEY=your_api_key
NEO4J_URI=bolt://localhost:7687
NEO4J_USERNAME=neo4j
NEO4J_PASSWORD=your_password
```

---

# 🌟 Future Improvements

- GitHub repository integration
- Multi-language support
- Authentication
- Conversation history
- Incremental indexing
- Deployment on cloud
- CI/CD pipeline

---

# 👨‍💻 Author

**Kunal Gangwar**

If you found this project useful, consider giving it a ⭐ on GitHub.

---

# 📄 License

This project is licensed under the MIT License.
