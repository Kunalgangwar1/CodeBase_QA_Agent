"""
agents/supervisor.py
--------------------
The core LangGraph agent. This is where everything comes together.


Graph topology:
                     ┌─────────────┐
  user question ───► │  SUPERVISOR │
                     └──────┬──────┘
              ┌─────────────┼─────────────┐
              ▼             ▼             ▼
         [rag_node]   [graph_node]   [both → runs both]
              └─────────────┼─────────────┘
                            ▼
                    [synthesizer_node]
                            ▼
                       final answer


Concepts practiced:
  ✅ LangGraph StateGraph with conditional edges
  ✅ Supervisor pattern (router decides which tool)
  ✅ Tool calling (LLM decides: rag | graph | both)
  ✅ Prompt engineering (system prompts for each node)
  ✅ Persistent state via AgentState TypedDict
"""


import os
import json
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from langchain_core.messages import SystemMessage, HumanMessage
from langgraph.graph import StateGraph, END


from models.state import AgentState
from ingestion.faiss_indexer import load_faiss_index, hybrid_search
from ingestion.graph_builder import GraphBuilder


load_dotenv()


# ---------------------------------------------------------------------------
# LLM
# ---------------------------------------------------------------------------


llm = ChatOpenAI(
    model="gpt-4o-mini",
    temperature=0.2,
)


# ---------------------------------------------------------------------------
# Node 1: Supervisor — decides which tool to use
# ---------------------------------------------------------------------------


SUPERVISOR_PROMPT = """You are a routing agent for a codebase Q&A system.
Given a user question about a codebase, decide which tool(s) to use:


  "rag"   — Use when the question asks WHAT something does, HOW it works,
             or needs to understand code logic/docstrings.
             Examples: "What does authenticate_user do?", "How is payment handled?"


  "graph" — Use when the question asks about STRUCTURE or DEPENDENCIES:
             which files import X, what methods a class has, what breaks if Y changes.
             Examples: "What files import database.py?", "What methods does UserService have?"


  "both"  — Use when the question needs both semantic understanding AND structural context.
             Examples: "How does the auth flow work end to end?", "Explain the payment module"


Respond with ONLY a JSON object like: {"tool": "rag"} or {"tool": "graph"} or {"tool": "both"}
No explanation, no markdown, just the JSON.
"""




def supervisor_node(state: AgentState) -> AgentState:
    """
    Decides: should we use RAG, the Knowledge Graph, or both?
    Sets state["tool_choice"] for the conditional edge to route on.
    """
    print(f"\n[supervisor] Question: {state['question']}")


    messages = [
        SystemMessage(content=SUPERVISOR_PROMPT),
        HumanMessage(content=state["question"]),
    ]
    response = llm.invoke(messages)


    try:
        parsed = json.loads(response.content.strip())
        tool_choice = parsed.get("tool", "rag")
    except (json.JSONDecodeError, AttributeError):
        tool_choice = "rag"   # default fallback


    print(f"[supervisor] Routing to: {tool_choice}")
    return {**state, "tool_choice": tool_choice}




# ---------------------------------------------------------------------------
# Node 2: RAG Agent — hybrid search on FAISS
# ---------------------------------------------------------------------------


def rag_node(state: AgentState) -> AgentState:
    """
    Runs hybrid search (semantic + keyword + re-ranking) on the FAISS index.
    Stores retrieved chunks in state["rag_results"].
    """
    print("[rag_node] Running hybrid search...")


    index_path = os.path.join(state.get("repo_path", "."), "faiss_index")
    try:
        faiss_index, chunks, bm25 = load_faiss_index(index_path)
        results = hybrid_search(state["question"], faiss_index, chunks, bm25, top_k=5)
        rag_texts = [r["text"] for r in results]
    except Exception as e:
        print(f"[rag_node] Error: {e}")
        rag_texts = [f"RAG search failed: {e}"]


    return {**state, "rag_results": rag_texts}




# ---------------------------------------------------------------------------
# Node 3: Graph Agent — queries Neo4j
# ---------------------------------------------------------------------------


GRAPH_PROMPT = """You are a Neo4j Cypher query generator for a Python codebase graph.


Graph schema:
  Nodes: (:File {path, name}), (:Function {name, file_path, docstring}), (:Class {name, file_path})
  Edges: (:File)-[:IMPORTS]->(:File), (:File)-[:CONTAINS]->(:Function),
         (:File)-[:CONTAINS]->(:Class), (:Class)-[:HAS_METHOD]->(:Function)


Generate a Cypher query to answer the user's question.
Respond ONLY with the Cypher query, no explanation, no markdown code blocks.


Examples:
  Q: "What files import auth.py?"
  A: MATCH (src:File)-[:IMPORTS]->(dep:File) WHERE dep.name CONTAINS 'auth' RETURN src.name, dep.name


  Q: "What methods does UserService have?"
  A: MATCH (c:Class {name: 'UserService'})-[:HAS_METHOD]->(fn:Function) RETURN fn.name, fn.docstring


  Q: "What's in database.py?"
  A: MATCH (f:File)-[:CONTAINS]->(e) WHERE f.name CONTAINS 'database' RETURN f.name, labels(e)[0] as type, e.name
"""




def graph_node(state: AgentState) -> AgentState:
    """
    Asks the LLM to generate a Cypher query, runs it on Neo4j,
    stores results in state["graph_results"].
    """
    print("[graph_node] Generating Cypher query...")


    messages = [
        SystemMessage(content=GRAPH_PROMPT),
        HumanMessage(content=state["question"]),
    ]
    response = llm.invoke(messages)
    cypher = response.content.strip().replace("```", "").replace("cypher", "").strip()
    print(f"[graph_node] Cypher: {cypher}")


    try:
        with GraphBuilder() as gb:
            results = gb.general_cypher_query(cypher)
        graph_texts = [str(r) for r in results[:20]]   # cap at 20 rows
    except Exception as e:
        print(f"[graph_node] Error: {e}")
        graph_texts = [f"Graph query failed: {e}"]


    return {**state, "graph_results": graph_texts}




# ---------------------------------------------------------------------------
# Node 4: Synthesizer — generates the final answer
# ---------------------------------------------------------------------------


SYNTHESIZER_PROMPT = """You are a helpful senior software engineer explaining a codebase.
Use the retrieved context below to answer the user's question.
Be clear, specific, and reference actual code/file names when possible.
If context is insufficient, say so honestly — don't make things up.


Keep answers concise but complete (3-8 sentences typically).
"""




def synthesizer_node(state: AgentState) -> AgentState:
    """
    Combines RAG results + Graph results into a final grounded answer.
    """
    print("[synthesizer] Generating final answer...")


    # Build context block from whatever was retrieved
    context_parts = []
    if state.get("rag_results"):
        context_parts.append("=== Code Search Results ===\n" + "\n---\n".join(state["rag_results"]))
    if state.get("graph_results"):
        context_parts.append("=== Knowledge Graph Results ===\n" + "\n".join(state["graph_results"]))


    context = "\n\n".join(context_parts) if context_parts else "No context retrieved."


    # Build chat history string for multi-turn memory
    history_str = ""
    for turn in state.get("chat_history", [])[-3:]:   # last 3 turns
        history_str += f"Q: {turn['question']}\nA: {turn['answer']}\n\n"


    messages = [
        SystemMessage(content=SYNTHESIZER_PROMPT),
        HumanMessage(content=(
            f"{history_str}"
            f"Context:\n{context}\n\n"
            f"Question: {state['question']}"
        )),
    ]
    response = llm.invoke(messages)
    answer = response.content


    # Append this turn to chat history
    new_history = state.get("chat_history", []) + [
        {"question": state["question"], "answer": answer}
    ]


    return {**state, "final_answer": answer, "chat_history": new_history}




# ---------------------------------------------------------------------------
# Conditional edge logic — supervisor's routing decision
# ---------------------------------------------------------------------------


def route_after_supervisor(state: AgentState) -> str:
    """
    LangGraph conditional edge function.
    Returns the name of the next node based on tool_choice.
    """
    choice = state.get("tool_choice", "rag")
    if choice == "graph":
        return "graph_node"
    elif choice == "both":
        return "rag_node"   # rag_node runs first; graph_node runs after via sequential edge
    else:
        return "rag_node"   # default




def route_after_rag(state: AgentState) -> str:
    """After RAG, if tool_choice was 'both', also run graph_node."""
    if state.get("tool_choice") == "both":
        return "graph_node"
    return "synthesizer"




# ---------------------------------------------------------------------------
# Build the LangGraph StateGraph
# ---------------------------------------------------------------------------


def build_agent() -> any:
    """
    Assembles and compiles the LangGraph agent.
    Returns a compiled runnable graph.
    """
    workflow = StateGraph(AgentState)


    # Add nodes
    workflow.add_node("supervisor",   supervisor_node)
    workflow.add_node("rag_node",     rag_node)
    workflow.add_node("graph_node",   graph_node)
    workflow.add_node("synthesizer",  synthesizer_node)


    # Entry point
    workflow.set_entry_point("supervisor")


    # Conditional routing from supervisor
    workflow.add_conditional_edges(
        "supervisor",
        route_after_supervisor,
        {
            "rag_node":   "rag_node",
            "graph_node": "graph_node",
        }
    )


    # After RAG: either also run graph (if 'both') or go straight to synthesizer
    workflow.add_conditional_edges(
        "rag_node",
        route_after_rag,
        {
            "graph_node": "graph_node",
            "synthesizer": "synthesizer",
        }
    )


    # Graph node always flows to synthesizer
    workflow.add_edge("graph_node", "synthesizer")


    # Synthesizer → END
    workflow.add_edge("synthesizer", END)


    return workflow.compile()




# Singleton — compiled once, reused across requests
AGENT = build_agent()




def run_agent(question: str, repo_path: str, chat_history: list = None) -> str:
    """
    Convenience wrapper — runs the agent and returns the final answer string.


    Args:
        question     : User's question about the codebase
        repo_path    : Path to the cloned repo (where faiss_index/ lives)
        chat_history : Previous turns for multi-turn memory


    Returns:
        Answer string
    """
    initial_state: AgentState = {
        "question":     question,
        "repo_path":    repo_path,
        "tool_choice":  "",
        "rag_results":  [],
        "graph_results": [],
        "final_answer": "",
        "chat_history": chat_history or [],
    }
    final_state = AGENT.invoke(initial_state)
    return final_state["final_answer"]




if __name__ == "__main__":
    answer = run_agent(
        question="What does authenticate_user do?",
        repo_path="./cloned_repos/fastapi"
    )
    print("\n=== ANSWER ===")
    print(answer)



