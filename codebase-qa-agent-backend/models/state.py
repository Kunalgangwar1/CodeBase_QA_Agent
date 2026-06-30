"""
models/state.py
---------------
Defines the shared state that flows through every node in the LangGraph agent.
Think of this as the "memory" passed between agents at each step.
"""


from typing import TypedDict, Annotated, List
import operator




class AgentState(TypedDict):
    """
    Shared state object passed between all LangGraph nodes.


    Fields:
        question      : The user's original question
        repo_path     : Local path to the cloned repo (set during ingestion)
        tool_choice   : Which tool the supervisor decided to use ("rag" | "graph" | "both")
        rag_results   : Raw chunks retrieved from FAISS hybrid search
        graph_results : Raw results from Neo4j Cypher query
        final_answer  : Synthesized natural language answer returned to the user
        chat_history  : Running list of (question, answer) pairs for multi-turn memory
    """
    question: str
    repo_path: str
    tool_choice: str
    rag_results: Annotated[List[str], operator.add]   # operator.add = append across nodes
    graph_results: Annotated[List[str], operator.add]
    final_answer: str
    chat_history: List[dict]



